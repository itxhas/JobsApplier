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
    
    print(f"[+] Starting browser for FlexJobs...")
    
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
                
                # Try to find job list items by looking for job title links
                print("[!] Looking for job links...")
                job_links_elements = page.locator('a[id^="job-name-"]').all()
                
                if not job_links_elements:
                    # Alternative selector
                    job_links_elements = page.locator('a[href*="/job/"]').all()
                
                print(f"[+] Found {len(job_links_elements)} potential job listings")
                
                # Process jobs
                processed_urls = set()
                
                for job_link in job_links_elements:
                    if jobs_collected >= max_jobs:
                        break
                        
                    try:
                        job_url = job_link.get_attribute('href')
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
                        
                        # Navigate to job page
                        new_page = context.new_page()
                        try:
                            new_page.goto(job_url, timeout=45000)
                            time.sleep(2) # Wait for render
                            
                            # DEBUG: Save page content for inspection
                            # with open("debug_page.html", "w", encoding="utf-8") as f:
                            #     f.write(new_page.content())
                            
                            # EXTRACT DATE POSTED - FIXED
                            date_posted = today  # Default to today
                            try:
                                # Look for the Date Posted element with ID
                                date_elem = new_page.locator('#date-posted').first
                                if date_elem.count() > 0:
                                    # Get the parent li and then find the value
                                    parent_li = date_elem.locator('xpath=..').locator('xpath=..').first
                                    if parent_li.count() > 0:
                                        # Find the value paragraph
                                        value_p = parent_li.locator('p.sc-db2f117-4, p.eHdPlV').first
                                        if value_p.count() > 0:
                                            date_text = value_p.inner_text().strip()
                                            if date_text:
                                                # Convert date from MM/DD/YY to YYYY-MM-DD
                                                try:
                                                    month, day, year = date_text.split('/')
                                                    if len(year) == 2:
                                                        year = '20' + year
                                                    date_posted = f"{year}-{month.zfill(2)}-{day.zfill(2)}"
                                                except:
                                                    pass
                            except Exception as e:
                                print(f"[!] Error extracting date posted: {e}")
                            
                            # Alternative date extraction if above fails
                            if date_posted == today:
                                try:
                                    date_text = new_page.locator('text=Date Posted:').first.inner_text()
                                    if date_text:
                                        date_match = re.search(r'(\d{1,2}/\d{1,2}/\d{2,4})', date_text)
                                        if date_match:
                                            date_str = date_match.group(1)
                                            month, day, year = date_str.split('/')
                                            if len(year) == 2:
                                                year = '20' + year
                                            date_posted = f"{year}-{month.zfill(2)}-{day.zfill(2)}"
                                except:
                                    pass

                            # EXTRACT TITLE - FIXED
                            title = ""
                            try:
                                # First try h1 with the specific class from HTML sample
                                h1_elem = new_page.locator('h1.sc-55b3af4-5, h1.eKpDOr').first
                                if h1_elem.count() > 0:
                                    span_elem = h1_elem.locator('span.sc-55b3af4-6, span.gCxXEw').first
                                    if span_elem.count() > 0:
                                        title = span_elem.inner_text().strip()
                                    else:
                                        title = h1_elem.inner_text().strip()
                                else:
                                    # Fallback to regular h1
                                    h1_elem = new_page.locator('h1').first
                                    if h1_elem.count() > 0:
                                        title = h1_elem.inner_text().strip()
                                        
                                # Clean title
                                if title:
                                    title = title.replace("Title:", "").strip()
                            except Exception as e:
                                print(f"[!] Error extracting title: {e}")
                                title = new_page.title().split('|')[0].strip()

                            # EXTRACT COMPANY NAME - FIXED
                            company = ""
                            try:
                                # Method 1: Look for h2 after h1 (based on HTML sample)
                                company_h2 = new_page.locator('h2').first
                                if company_h2.count() > 0:
                                    company_text = company_h2.inner_text().strip()
                                    # Check if this looks like a company name (not other text)
                                    if (company_text and 
                                        len(company_text) < 100 and 
                                        not company_text.startswith("See Current") and
                                        not company_text.startswith("Report Job") and
                                        "Job Description" not in company_text):
                                        company = company_text
                                
                                # Method 2: Look for company link
                                if not company:
                                    company_link = new_page.locator('a[href*="/remote-jobs/company/"]').first
                                    if company_link.count() > 0:
                                        href = company_link.get_attribute('href')
                                        if href:
                                            # Extract company name from URL
                                            company_name = href.split('/')[-1]
                                            company = company_name.replace('-', ' ').title()
                                
                                # Method 3: Check for "About [Company]" in description
                                if not company:
                                    content = new_page.content()
                                    about_match = re.search(r'About\s+([A-Z][a-zA-Z0-9\s&]+?)(?:\s|\.|$)', content)
                                    if about_match:
                                        company_candidate = about_match.group(1).strip()
                                        if len(company_candidate) > 1:
                                            company = company_candidate
                            
                            except Exception as e:
                                print(f"[!] Error extracting company: {e}")

                            # EXTRACT LOCATION/REGION - FIXED
                            location = "Remote"
                            country_code = "US"
                            try:
                                # Look for Location: in li elements
                                location_items = new_page.locator('li').filter(has_text=re.compile(r'^Location:', re.I)).all()
                                for loc_item in location_items:
                                    if "Location:" in loc_item.inner_text():
                                        # Get the div with location text
                                        location_div = loc_item.locator('div.sc-db2f117-13, div.bFomcw').first
                                        if location_div.count() > 0:
                                            location = location_div.inner_text().strip()
                                            # Clean up - get only the location part
                                            location = location.split('\n')[0].strip()
                                            break
                                        else:
                                            # Fallback: extract from inner text
                                            loc_text = loc_item.inner_text()
                                            location = loc_text.replace("Location:", "").strip()
                                            location = location.split('\n')[0].strip()
                                            break
                                
                                # If location is still "Remote", check for "Remote Work Level"
                                if location == "Remote":
                                    remote_elem = new_page.locator('li').filter(has_text=re.compile(r'^Remote Work Level:', re.I)).first
                                    if remote_elem.count() > 0:
                                        remote_text = remote_elem.inner_text()
                                        location = remote_text.replace("Remote Work Level:", "").strip()
                                
                                # Determine country code
                                location_lower = location.lower()
                                if "us national" in location_lower or "united states" in location_lower or "usa" in location_lower:
                                    country_code = "US"
                                elif any(x in location_lower for x in ["canada", "toronto", "vancouver", "montreal"]):
                                    country_code = "CA"
                                elif any(x in location_lower for x in ["uk", "united kingdom", "london", "england"]):
                                    country_code = "UK"
                                elif any(x in location_lower for x in ["australia", "sydney", "melbourne"]):
                                    country_code = "AU"
                                elif "remote" in location_lower:
                                    # Default to US for remote jobs
                                    country_code = "US"
                                    
                            except Exception as e:
                                print(f"[!] Error extracting location: {e}")

                            # EXTRACT JOB SCHEDULE (Timezone/Work Schedule) - FIXED
                            job_schedule = ""
                            try:
                                schedule_elem = new_page.locator('li').filter(has_text=re.compile(r'^Job Schedule:', re.I)).first
                                if schedule_elem.count() > 0:
                                    # Try to get the value paragraph
                                    value_p = schedule_elem.locator('p.sc-db2f117-4, p.eHdPlV').first
                                    if value_p.count() > 0:
                                        job_schedule = value_p.inner_text().strip()
                                    else:
                                        # Extract from text
                                        schedule_text = schedule_elem.inner_text()
                                        job_schedule = schedule_text.replace("Job Schedule:", "").strip()
                            except Exception as e:
                                print(f"[!] Error extracting job schedule: {e}")

                            # EXTRACT SALARY - FIXED
                            salary_range = ""
                            try:
                                salary_elem = new_page.locator('li').filter(has_text=re.compile(r'^Salary:', re.I)).first
                                if salary_elem.count() > 0:
                                    # Try to get the value paragraph
                                    value_p = salary_elem.locator('p.sc-db2f117-4, p.eHdPlV').first
                                    if value_p.count() > 0:
                                        salary_text = value_p.inner_text().strip()
                                        # Check if it's the "no salary" message
                                        if "We're sorry" not in salary_text and "did not include" not in salary_text:
                                            salary_range = salary_text
                                        else:
                                            salary_range = "Not disclosed"
                                    else:
                                        # Extract from text
                                        salary_text = salary_elem.inner_text()
                                        salary_text = salary_text.replace("Salary:", "").strip()
                                        if "We're sorry" not in salary_text and "did not include" not in salary_text:
                                            salary_range = salary_text
                                        else:
                                            salary_range = "Not disclosed"
                            except Exception as e:
                                print(f"[!] Error extracting salary: {e}")
                            
                            # If salary not found in metadata, try to parse from description
                            if not salary_range:
                                try:
                                    salary_range, _, _ = parse_salary(new_page.content())
                                except:
                                    pass

                            # EXTRACT JOB DESCRIPTION - FIXED
                            job_description = ""
                            try:
                                # Method 1: Look for the job description div with specific ID
                                desc_div = new_page.locator('#job-description').first
                                if desc_div.count() > 0:
                                    # Get the inner content div
                                    inner_div = desc_div.locator('div.sc-db2f117-7, div.iweTfm').first
                                    if inner_div.count() > 0:
                                        job_description = inner_div.inner_text().strip()
                                    else:
                                        job_description = desc_div.inner_text().strip()
                                
                                # Method 2: If still empty, look for "Job Description" header
                                if not job_description:
                                    job_desc_header = new_page.locator('text=Job Description').first
                                    if job_desc_header.count() > 0:
                                        # Get the parent container
                                        parent = job_desc_header.locator('xpath=..').locator('xpath=..').first
                                        if parent.count() > 0:
                                            job_description = parent.inner_text().strip()
                                
                                # Method 3: Extract from page content using regex
                                if not job_description:
                                    content = new_page.content()
                                    # Look for job description section
                                    desc_match = re.search(r'<div[^>]*id="job-description"[^>]*>.*?<div[^>]*class="[^"]*iweTfm[^"]*"[^>]*>(.*?)</div>', content, re.DOTALL)
                                    if desc_match:
                                        # Extract text from HTML
                                        html_content = desc_match.group(1)
                                        # Remove HTML tags
                                        clean_text = re.sub(r'<[^>]+>', ' ', html_content)
                                        clean_text = re.sub(r'\s+', ' ', clean_text).strip()
                                        job_description = clean_text
                                
                                # Clean up the description
                                if job_description:
                                    # Remove "Job Description" header if present at start
                                    job_description = re.sub(r'^(?i)job\s*description\s*[:]*\s*', '', job_description)
                                    # Remove common noise
                                    noise_phrases = ["Skip to content", "Dashboard", "FlexJobs", "See Current", "Report Job"]
                                    for phrase in noise_phrases:
                                        job_description = job_description.replace(phrase, "")
                                    # Clean extra whitespace
                                    job_description = ' '.join(job_description.split())
                                    
                            except Exception as e:
                                print(f"[!] Error extracting job description: {e}")
                            
                            # If description is still too short, use page content as fallback
                            if len(job_description) < 100:
                                try:
                                    # Get main content area
                                    main_content = new_page.locator('main, article, .content').first
                                    if main_content.count() > 0:
                                        job_description = main_content.inner_text().strip()
                                        # Clean it
                                        job_description = ' '.join(job_description.split())
                                except:
                                    pass

                            # DETERMINE ROLE TYPE
                            role_type = 'EA'  # Default
                            title_lower = title.lower()
                            if any(keyword in title_lower for keyword in ['customer', 'success', 'support', 'client']):
                                role_type = 'CS'
                            elif any(keyword in title_lower for keyword in ['executive', 'assistant', 'admin', 'administrative']):
                                role_type = 'EA'
                            else:
                                # Fallback to query
                                query_lower = query.lower()
                                if any(keyword in query_lower for keyword in ['customer', 'success']):
                                    role_type = 'CS'
                                elif any(keyword in query_lower for keyword in ['executive', 'assistant']):
                                    role_type = 'EA'

                            # CALCULATE RANKING
                            salary_annual = None
                            if salary_range and salary_range != "Not disclosed":
                                try:
                                    _, salary_annual, _ = parse_salary(salary_range)
                                except:
                                    pass
                            
                            ranking = calculate_ranking(job_description, title, role_type, salary_annual, country_code)
                            
                            # EXTRACT KEY REQUIREMENTS
                            key_requirements = ""
                            try:
                                key_requirements = extract_key_requirements(job_description)
                            except:
                                pass

                            # GENERATE COVER LETTER
                            cover_letter = ""
                            try:
                                cover_letter = generate_cover_letter(job_description, title, company, role_type, job_url)
                            except Exception as e:
                                print(f"[!] Error generating cover letter: {e}")
                                cover_letter = "[Cover letter generation failed]"

                            # GET APPLY LINK
                            apply_link = job_url  # Default to job page
                            try:
                                apply_btn = new_page.locator('a#apply-btn, a:has-text("Apply")').first
                                if apply_btn.count() > 0:
                                    href = apply_btn.get_attribute('href')
                                    if href and href.startswith('http'):
                                        apply_link = href
                            except:
                                pass

                            # Create data batch for spreadsheet
                            batch = [
                                date_posted,       # Date Found (should be date posted, not today)
                                job_url,           # Job Link
                                company,           # Company Name
                                title,             # Job Title
                                role_type,         # Role Type
                                location,          # Country / Region
                                job_schedule,      # Job Timezone/Schedule
                                salary_range,      # Salary Range
                                ranking,           # Ranking
                                "Ready to Apply",  # Status
                                '',                # Date Applied
                                '',                # Follow Up Date
                                '',                # Interview Date
                                cover_letter,      # Cover Letter Text
                                '',                # Notes
                                job_description[:5000].strip() if job_description else '',  # Job Description (truncated)
                                key_requirements,  # Key Requirements / Keywords
                                apply_link         # Apply Link
                            ]
                            
                            information.append(batch)
                            jobs_collected += 1
                            print(f"[+] Added job {jobs_collected}/{max_jobs}: {title} at {company} ({role_type})")
                            print(f"    Location: {location} | Schedule: {job_schedule} | Salary: {salary_range} | Date: {date_posted}")
                            
                        except Exception as e:
                            print(f"[!] Error processing job details: {e}")
                            import traceback
                            traceback.print_exc()
                        finally:
                            new_page.close()
                            
                    except Exception as e:
                        print(f"[!] Error with job item: {e}")
                        continue
                        
            except Exception as e:
                print(f"[!] Error searching query '{query}': {e}")
                import traceback
                traceback.print_exc()
                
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