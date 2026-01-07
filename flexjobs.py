"""
Scraper for FlexJobs.com
Uses Playwright for authenticated scraping.
"""

from playwright.sync_api import sync_playwright
from datetime import datetime
import time
import sys
import random
import re

# Import configuration
try:
    from config import FLEXJOBS_EMAIL, FLEXJOBS_PASSWORD, HEADLESS_BROWSER
except ImportError:
    print("[!] config.py not found or missing credentials.")
    FLEXJOBS_EMAIL = None
    FLEXJOBS_PASSWORD = None
    HEADLESS_BROWSER = False

from chatgpt import analyze_job_fit, generate_cover_letter, detect_role_type
from gsheet_api import get_existing_job_links, initialize_sheet, append_rows, dropdown_menu, get_values
from ranking_utils import parse_salary, calculate_ranking, extract_key_requirements
from browser_session import get_authenticated_browser_context, login_flexjobs, FLEXJOBS_COOKIES, save_cookies

today = datetime.now().strftime('%Y-%m-%d')


def flexjobs(search_queries=None, max_jobs=30):
    """
    Scrape job listings from FlexJobs.com using authenticated Playwright session.
    
    Args:
        search_queries: List of search terms
        max_jobs: Maximum jobs to collect per query
    """
    
    # Check credentials
    if not FLEXJOBS_EMAIL or not FLEXJOBS_PASSWORD:
        print("[!] FLEXJOBS_EMAIL or FLEXJOBS_PASSWORD not set in config.py")
        print("[!] Please add your credentials to config.py to scrape FlexJobs.")
        return

    # Initialize the sheet if needed
    initialize_sheet()
    
    # Get existing job links to avoid duplicates
    existing_links = get_existing_job_links()
    
    if search_queries is None:
        search_queries = ['executive assistant', 'customer success']

    information = []
    
    print(f"[+] Starting browser for FlexJobs (browser will be visible)...")
    
    with sync_playwright() as p:
        # Get authenticated context
        try:
            browser, context = get_authenticated_browser_context(
                p, 
                FLEXJOBS_EMAIL, 
                FLEXJOBS_PASSWORD, 
                FLEXJOBS_COOKIES, 
                login_flexjobs,
                headless=HEADLESS_BROWSER,
                test_url="https://www.flexjobs.com/members"
            )
        except Exception as e:
            print(f"[!] Failed to initialize browser/login: {e}")
            return

        page = context.new_page()
        
        for query in search_queries:
            jobs_collected = 0
            
            # FlexJobs search URL
            search_url = f"https://www.flexjobs.com/search?search={query.replace(' ', '+')}"
            print(f"\n[+] Searching FlexJobs for: '{query}'")
            print(f"[+] Navigating to: {search_url}")
            
            try:
                page.goto(search_url, timeout=60000)
                time.sleep(3) # Wait for results
                
                # Check for "No results found"
                if page.locator('text=No jobs found').count() > 0:
                    print(f"[!] No jobs found for '{query}'")
                    continue
                
                # Try multiple selectors for job list items
                # Subagent found that jobs are best identified by their title link ID
                job_selectors = [
                    'div:has(a[id^="job-name-"])',
                    'li:has(a[id^="job-name-"])',
                    'div[id].sc-111946d-0'
                ]
                
                job_links_elements = []
                for selector in job_selectors:
                    elements = page.locator(selector).all()
                    if elements:
                        print(f"[+] Found {len(elements)} jobs using selector: {selector}")
                        job_links_elements = elements
                        break
                
                # If no jobs found with container selectors, try finding links directly
                if not job_links_elements:
                    print("[!] converting to link search...")
                    job_links_elements = page.locator('a[id^="job-name-"]').all()

                print(f"[+] Found {len(job_links_elements)} potential job listings")
                
                # Process jobs
                processed_urls = set()
                
                for job_item in job_links_elements:
                    if jobs_collected >= max_jobs:
                        break
                        
                    try:
                        # Find link
                        # If we have the link element directly
                        if job_item.evaluate("el => el.tagName === 'A'"):
                             link_elem = job_item
                        else:
                             link_elem = job_item.locator('a[id^="job-name-"]').first
                        
                        if link_elem.count() == 0:
                            continue
                            
                        job_url = link_elem.get_attribute('href')
                        if not job_url:
                            continue
                            
                        # Make absolute URL
                        if not job_url.startswith('http'):
                            job_url = f"https://www.flexjobs.com{job_url}"
                            
                        # Skip processed and existing
                        if job_url in processed_urls or job_url in existing_links:
                            continue
                            
                        processed_urls.add(job_url)
                        
                        print(f"[+] Processing job {jobs_collected+1}/{max_jobs}: {job_url}")
                        
                        # Navigate to job page - Use a fresh page to avoid messing up the search list
                        new_page = context.new_page()
                        try:
                            new_page.goto(job_url, timeout=45000)
                            time.sleep(1) # Wait for render
                            
                            # Extract Title
                            title = ""
                            title_selectors = ['h1', 'a[id^="job-name-"]', '.job-title']
                            for sel in title_selectors:
                                if new_page.locator(sel).count() > 0:
                                    title = new_page.locator(sel).first.inner_text().strip()
                                    if title:
                                        title = title.replace("Title:", "").strip()
                                        break
                            if not title:
                                title = new_page.title().split('|')[0].strip()

                            # Extract Company 
                            # Subagent couldn't find a clean selector, so we use heuristics
                            company = ""
                            # Often in the detail header or sidebar
                            company_selectors = ['a[id^="company-link-"]', '.company-name', 'h2']
                            for sel in company_selectors:
                                if new_page.locator(sel).count() > 0:
                                    text = new_page.locator(sel).first.inner_text().strip()
                                    if text and "Job Description" not in text and len(text) < 50:
                                        company = text
                                        break
                            
                            # Extract Location
                            location = "Remote"
                            loc_selectors = ['#job-location', '.job-location']
                            for sel in loc_selectors:
                                if new_page.locator(sel).count() > 0:
                                    location = new_page.locator(sel).first.inner_text().strip().replace("Location:", "").strip()
                                    break

                            # Extract Description - CLEAN VERSION
                            job_description = ""
                            # Subagent hints at large text block or specific ID
                            desc_selectors = [
                                '#job-description', 
                                '.job-description', 
                                '[class*="JobDescription"]',
                                'div.content'
                            ]
                            
                            found_desc_elem = None
                            for sel in desc_selectors:
                                if new_page.locator(sel).count() > 0:
                                    found_desc_elem = new_page.locator(sel).first
                                    job_description = found_desc_elem.inner_text().strip()
                                    if len(job_description) > 50:
                                        break
                            
                            # Fallback: Find "Job Description" header
                            if not job_description:
                                try:
                                    job_description = new_page.evaluate("""() => {
                                        const headers = Array.from(document.querySelectorAll('h2, h3'));
                                        const header = headers.find(h => h.innerText.includes('Job Description'));
                                        if (header && header.parentElement) {
                                            return header.parentElement.innerText;
                                        }
                                        return "";
                                    }""")
                                except:
                                    pass

                            if not job_description:
                                # Fallback to main article
                                article = new_page.locator('article, main').first
                                if article.count() > 0:
                                    job_description = article.inner_text().strip()

                            # Refine Title from Description (if present)
                            # User HTML showed: Title: Customer Success ...
                            title_match = re.search(r"Title:\s*(.+)", job_description)
                            if title_match:
                                better_title = title_match.group(1).strip()
                                if better_title:
                                    title = better_title
                            
                            # Extract Company
                            company = ""
                            
                            # Strategy 1: "About [Company]" in description
                            if not company:
                                about_match = re.search(r"About\s+([A-Z][a-zA-Z0-9\s\.]+?)(?:\r|\n|$)", job_description)
                                if about_match:
                                    company_candidate = about_match.group(1).strip()
                                    if company_candidate not in ["the usage", "the role", "this position", "our team", "us"]:
                                        company = company_candidate

                            # Strategy 2: Internal FlexJobs Company Link
                            if not company:
                                try:
                                    comp_link = new_page.locator('a[href*="/remote-jobs/company/"], a[href*="/company/"]').first
                                    if comp_link.count() > 0:
                                        # e.g. /remote-jobs/company/melaleuca
                                        href_comp = comp_link.get_attribute('href')
                                        if href_comp:
                                            company = href_comp.split("/")[-1].replace("-", " ").title()
                                except:
                                    pass

                            # Strategy 3: Apply Link URL (External)
                            if not company:
                                try:
                                    apply_btn = new_page.locator('a#apply-btn, a:has-text("Apply")').first
                                    if apply_btn.count() > 0:
                                        href = apply_btn.get_attribute('href')
                                        if href:
                                            if "ashbyhq.com" in href:
                                                company = href.split("ashbyhq.com/")[-1].split("/")[0]
                                            elif "greenhouse.io" in href:
                                                company = href.split("greenhouse.io/")[-1].split("/")[0]
                                            elif "lever.co" in href:
                                                company = href.split("lever.co/")[-1].split("/")[0]
                                            
                                            if company:
                                                company = company.replace("-", " ").title()
                                except:
                                    pass

                            # Strategy 3: Fallback selectors (often hidden)
                            if not company:
                                company_selectors = ['a[id^="company-link-"]', '.company-name']
                                for sel in company_selectors:
                                    if new_page.locator(sel).count() > 0:
                                        text = new_page.locator(sel).first.inner_text().strip()
                                        if text and "Job Description" not in text:
                                            company = text
                                            break
                            
                            # Clean up description noise (remove metadata lines)
                            clean_desc_lines = []
                            for line in job_description.split('\n'):
                                line_clean = line.strip()
                                if not line_clean:
                                    continue
                                # Skip lines that are just metadata headers if they are short
                                if any(line_clean.lower().startswith(x) for x in ["title:", "location:", "employment type", "location type", "department", "job description:"]):
                                    pass
                                else:
                                    clean_desc_lines.append(line)
                            
                            # Reassemble description or use the raw one if cleaning reduced it too much
                            if len(clean_desc_lines) > 2:
                                job_description = "\n".join(clean_desc_lines)
                            else:
                                # Fallback to raw if we stripped too much
                                pass 

                            # Clean up description noise (standard)
                            noise = ["Skip to content", "Dashboard", "FlexJobs"]
                            if any(x in job_description[:100] for x in noise):
                                if "Job Description" in job_description:
                                    job_description = job_description.split("Job Description")[-1]

                            # Description Cleaning: Remove "Job Description" header robustly
                            job_description = re.sub(r'(?i)^Job Description[:\s]*', '', job_description).strip()
                            if "Job Description" in job_description:
                                # Split and take last part, but be careful
                                parts = job_description.split("Job Description")
                                if len(parts) > 1 and len(parts[-1]) > 100:
                                     job_description = parts[-1].strip()

                            # Format description to be one line as requested
                            job_description = " ".join(job_description.split()) # Replaces all whitespace with single space

                            # Extract Salary from Metadata (Primary Source)
                            salary_text = ""
                            try:
                                # Strategy 1: Find li container that has "Salary:"
                                # <li class...><p>Salary:</p><p...>Value</p></li>
                                salary_li = new_page.locator('li').filter(has_text="Salary:").first
                                if salary_li.count() > 0:
                                    # Get text of the value (usually the second paragraph or the text not "Salary:")
                                    full_text = salary_li.inner_text()
                                    # Remove "Salary:"
                                    salary_text = full_text.replace("Salary:", "").strip()
                                    
                                    if "We're sorry" in salary_text:
                                        salary_text = ""
                                
                                # Strategy 2: If finding by li failed, try specific p tag pairing
                                if not salary_text:
                                    salary_labels = new_page.locator('p').filter(has_text=re.compile(r'^\s*Salary:\s*$')).all()
                                    for label in salary_labels:
                                        val_elem = label.locator('xpath=following-sibling::p').first
                                        if val_elem.count() > 0:
                                            salary_text = val_elem.inner_text().strip()
                                            if "We're sorry" not in salary_text:
                                                break
                            except Exception as e:
                                print(f"[!] Error extracting salary metadata: {e}")
                                
                            if salary_text:
                                print(f"[+] Found Salary Metadata: {salary_text}")
                            elif "14.40" in new_page.content(): # Debug check
                                print("[!] Salary '14.40' found in page source but not extracted!")

                            # Analysis
                            # Role Code logic: Title > Query
                            role_type = 'EA' # Default
                            
                            # Check Title first
                            title_lower = title.lower()
                            if 'customer' in title_lower or 'success' in title_lower or 'support' in title_lower or 'client' in title_lower:
                                role_type = 'CS'
                            elif 'executive' in title_lower or 'assistant' in title_lower or 'admin' in title_lower:
                                role_type = 'EA'
                            else:
                                # Fallback to Query
                                q_lower = query.lower()
                                if 'customer' in q_lower or 'success' in q_lower:
                                    role_type = 'CS'
                                elif 'executive' in q_lower or 'assistant' in q_lower:
                                    role_type = 'EA'
                            
                            # Parse salary (use metadata text if found, else description)
                            if salary_text:
                                salary_range, salary_annual, _ = parse_salary(salary_text)
                            else:
                                salary_range, salary_annual, _ = parse_salary(job_description)
                            
                            country_code = "US" 
                            ranking = calculate_ranking(job_description, title, role_type, salary_annual, country_code)
                            key_requirements = extract_key_requirements(job_description)
                            
                            # Cover Letter
                            cover_letter = ""
                            try:
                                cover_letter = generate_cover_letter(job_description, title, company, role_type, job_url)
                            except:
                                pass

                            # Add to batch
                            batch = [
                                today,
                                job_url,
                                company,
                                title,
                                role_type,
                                country_code,
                                location,
                                salary_range,
                                ranking,
                                "Ready to Apply",
                                '', '', '',
                                cover_letter,
                                '',
                                job_description[:5000].strip(),
                                key_requirements,
                                job_url
                            ]
                            
                            information.append(batch)
                            jobs_collected += 1
                            print(f"[+] Added job {jobs_collected}/{max_jobs}: {title} ({role_type}) | Company: {company} | Salary: {salary_range}")
                            
                        except Exception as e:
                            print(f"[!] Error processing job details: {e}")
                        finally:
                            new_page.close()
                            
                    except Exception as e:
                        print(f"[!] Error with job item: {e}")
                        continue
                        
            except Exception as e:
                print(f"[!] Error searching query '{query}': {e}")
                
        browser.close()
        
    # Save to sheet
    if len(information) > 0:
        current_values = get_values()
        start_index = len(current_values) if current_values else 0
        end_index = start_index + len(information)
        append_rows(information)
        dropdown_menu(start_index, end_index)
        print(f"[+] Successfully added {len(information)} jobs from FlexJobs")
    else:
        print("[+] No new jobs found from FlexJobs")

if __name__ == "__main__":
    flexjobs()
