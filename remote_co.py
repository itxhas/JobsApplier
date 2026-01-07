"""
Scraper for Remote.co using browser automation with authentication.
Browser will be visible (headless=False) so you can see the login process.
"""

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
from datetime import datetime
from chatgpt import detect_role_type, generate_cover_letter
from gsheet_api import get_existing_job_links, initialize_sheet, append_rows, dropdown_menu, get_values
from ranking_utils import parse_salary, calculate_ranking, extract_key_requirements
from browser_session import get_authenticated_browser_context, login_remote_co, REMOTE_CO_COOKIES
import time
import re

try:
    from config import REMOTE_CO_EMAIL, REMOTE_CO_PASSWORD, HEADLESS_BROWSER
except ImportError:
    print("[!] Config not found. Using default settings.")
    REMOTE_CO_EMAIL = ""
    REMOTE_CO_PASSWORD = ""
    HEADLESS_BROWSER = False

today = datetime.now().strftime('%Y-%m-%d')


def remote_co(search_queries=None, max_jobs=50):
    """
    Scrape job listings from Remote.co using browser automation with login.
    Browser will be visible so you can see the process.
    
    Args:
        search_queries: List of search terms (default: ['executive assistant', 'customer success'])
        max_jobs: Maximum jobs to collect per query
    """
    
    # Initialize the sheet if needed
    initialize_sheet()
    
    # Get existing job links to avoid duplicates
    existing_links = get_existing_job_links()
    
    if search_queries is None:
        search_queries = ['executive assistant', 'customer success']

    if not REMOTE_CO_EMAIL or not REMOTE_CO_PASSWORD:
        print("[!] Remote.co credentials not configured in config.py")
        print("[!] Skipping Remote.co scraper")
        return

    information = []
    
    with sync_playwright() as playwright:
        try:
            # Get authenticated browser context
            print("[+] Starting browser for Remote.co (browser will be visible)...")
            browser, context = get_authenticated_browser_context(
                playwright,
                REMOTE_CO_EMAIL,
                REMOTE_CO_PASSWORD,
                REMOTE_CO_COOKIES,
                login_remote_co,
                headless=HEADLESS_BROWSER
            )
            
            print("[+] Successfully logged in to Remote.co!")
            print("[+] Browser will stay open for scraping...")
            
            page = context.new_page()
            
            for query in search_queries:
                jobs_collected = 0
                print(f"\n[+] Searching Remote.co for: '{query}'")
                
                try:
                    # Navigate to job search page
                    search_url = f"https://remote.co/remote-jobs/search/?search_keywords={query.replace(' ', '+')}"
                    print(f"[+] Navigating to: {search_url}")
                    page.goto(search_url, timeout=60000)
                    time.sleep(5)  # Wait for page to load
                    
                    # Find job listings using the ID-based selector found by investigation
                    print("[+] Looking for job listings...")
                    
                    # The subagent found that job links have IDs starting with "job-name-"
                    job_links_elements = page.locator('a[id^="job-name-"]').all()
                    
                    if len(job_links_elements) == 0:
                        print(f"[!] No job listings found using ID selector 'a[id^=\"job-name-\"]'")
                        
                        # Fallback: try looking for any links that look like job posts
                        all_links = page.locator('a[href*="/remote-jobs/"]').all()
                        print(f"[~] Found {len(all_links)} links with /remote-jobs/ in href")
                        
                        # Filter for actual job links (usually have longer paths, not category links)
                        job_links_elements = [
                            link for link in all_links 
                            if link.get_attribute('href') and 
                            '/remote-jobs/' in link.get_attribute('href') and 
                            len(link.get_attribute('href').split('/')) > 4
                        ]
                    
                    print(f"[+] Found {len(job_links_elements)} potential job links")
                    
                    if len(job_links_elements) == 0:
                        print(f"[!] No job listings found for query '{query}'")
                        print(f"[!] Waiting 5 seconds so you can see the page...")
                        time.sleep(5)
                        continue
                    
                    # Extract hrefs first to avoid stale element issues
                    job_urls = []
                    for link in job_links_elements:
                        href = link.get_attribute('href')
                        if href:
                            if href.startswith('/'):
                                href = f"https://remote.co{href}"
                            if href not in job_urls:
                                job_urls.append(href)
                    
                    print(f"[+] Processing {len(job_urls)} unique job URLs")
                    
                    # Process each job
                    for idx, job_url in enumerate(job_urls):
                        if jobs_collected >= max_jobs:
                            break
                        
                        # Skip if duplicate
                        if job_url in existing_links:
                            print(f"[~] Skipping duplicate: {job_url}")
                            continue
                        
                        existing_links.add(job_url)
                        
                        try:
                            print(f"\n[+] Processing job {jobs_collected + 1}/{max_jobs}: {job_url}")
                            job_page = context.new_page()
                            job_page.goto(job_url, timeout=30000)
                            time.sleep(2)
                            
                            # Extract job title
                            title = ""
                            # Try multiple selectors for title on the job page
                            title_selectors = [
                                'h1', 
                                '.job-title', 
                                '[class*="JobTitle"]', 
                                'h2.title'
                            ]
                            
                            for selector in title_selectors:
                                if job_page.locator(selector).count() > 0:
                                    title = job_page.locator(selector).first.inner_text().strip()
                                    if title:
                                        # Clean up common prefixes
                                        title = title.replace("Title:", "").strip()
                                        break
                                        
                            if not title:
                                # Fallback: use title from metadata or page title
                                title = job_page.title().split('|')[0].strip()
                                if "Remote.co" in title:
                                    title = title.replace("Remote.co", "").strip()
                            
                            if not title:
                                print(f"[!] Could not extract title, skipping")
                                job_page.close()
                                continue
                            
                            # Filter by query keywords (relaxed check)
                            query_lower = query.lower()
                            title_lower = title.lower()
                            
                            print(f"[+] Found title: {title}")
                            
                            # Extract Company
                            company = ""
                            # Strategy 1: Look for h2 sibling of h1 (User snippet: <div><h1>Title</h1><h2>Company</h2></div>)
                            try:
                                # Find the h1 title first
                                h1_elem = job_page.locator('h1').first
                                if h1_elem.count() > 0:
                                    # Look for sibling h2
                                    sibling_h2 = h1_elem.locator('xpath=following-sibling::h2').first
                                    if sibling_h2.count() > 0:
                                        company = sibling_h2.inner_text().strip()
                            except:
                                pass
                            
                            # Strategy 2: ID-based (fallback)
                            if not company:
                                company_elem = job_page.locator('[id^="company-name-"]').first
                                if company_elem.count() > 0:
                                    company = company_elem.inner_text().strip()

                            # Strategy 3: Internal link /company/ (User snippet: <a href="/company/intercom">)
                            if not company:
                                comp_link = job_page.locator('a[href^="/company/"]').first
                                if comp_link.count() > 0:
                                    href = comp_link.get_attribute('href')
                                    if href: # /company/intercom
                                        # Extract slug and format
                                        company = href.split('/')[-1].replace('-', ' ').title()

                            # Extract Metadata from #detail-list-wrapper (User specified highly reliable source)
                            # Initialize metadata vars
                            salary_text = ""
                            location_text = ""
                            job_schedule = ""
                            
                            try:
                                list_wrapper = job_page.locator('#detail-list-wrapper')
                                if list_wrapper.count() > 0:
                                    # Strategy: specific filtering for list items
                                    
                                    # 1. Salary
                                    # Find li that contains "Salary"
                                    # Use regex to avoid partial matches if needed, but "Salary" is distinct enough usually
                                    salary_li = list_wrapper.locator('li').filter(has_text="Salary").first
                                    if salary_li.count() > 0:
                                        raw_text = salary_li.inner_text().replace('\n', ' ').strip()
                                        # Remove "Salary" label
                                        # Assuming structure "Salary $..."
                                        # Regex replace "Salary" at start (case insensitive)
                                        salary_text = re.sub(r'(?i)^Salary\s*', '', raw_text).strip()
                                    
                                    # 2. Location
                                    # Find li that contains "Location"
                                    # prioritize exact "Location" over "Location info" etc if any
                                    location_li = list_wrapper.locator('li').filter(has_text="Location").first
                                    if location_li.count() > 0:
                                        raw_text = location_li.inner_text().replace('\n', ' ').strip()
                                        # Remove "Location" label
                                        location_text = re.sub(r'(?i)^Location\s*', '', raw_text).strip()
                            # 3. Job Schedule
                                    # Find li that contains "Job Schedule"
                                    schedule_li = list_wrapper.locator('li').filter(has_text="Job Schedule").first
                                    if schedule_li.count() > 0:
                                        raw_text = schedule_li.inner_text().replace('\n', ' ').strip()
                                        job_schedule = re.sub(r'(?i)^Job Schedule\s*', '', raw_text).strip()
                                        
                            except Exception as e:
                                print(f"[!] Error parsing detail list: {e}")

                            # Fallback Location
                            location = "Remote"
                            if location_text:
                                location = location_text
                            else:
                                location_elem = job_page.locator('.location, [class*="Location"]').first
                                if location_elem.count() > 0:
                                    text = location_elem.inner_text().strip()
                                    if text:
                                        location = text.replace("Location:", "").strip()

                            # Extract job description - CLEAN VERSION
                            job_description = ""
                            
                            # 1. Try specific description containers first
                            desc_selectors = [
                                '.job_description', 
                                '.job-description',
                                '[class*="JobDescription"]',
                                'div.job_listing-description'
                            ]
                            
                            found_desc = False
                            for selector in desc_selectors:
                                if job_page.locator(selector).count() > 0:
                                    job_description = job_page.locator(selector).first.inner_text().strip()
                                    if len(job_description) > 100:
                                        found_desc = True
                                        break
                            
                            # 2. If not found, try to locate the main content area
                            if not found_desc:
                                article = job_page.locator('article, main, [role="main"]').first
                                if article.count() > 0:
                                    job_description = article.inner_text().strip()
                            
                            # Default fallback
                            if not job_description:
                                job_description = title
                            
                            # CLEANUP: Remove common noise
                            noise_phrases = ["Skip to content", "Dashboard", "My Dashboard", "Remote Jobs"]
                            if any(phrase in job_description[:200] for phrase in noise_phrases):
                                if "Job Description" in job_description:
                                    parts = job_description.split("Job Description", 1)
                                    if len(parts) > 1:
                                        job_description = parts[1]
                                elif "About the Role" in job_description:
                                    parts = job_description.split("About the Role", 1)
                                    if len(parts) > 1:
                                        job_description = parts[1]
                                
                                if "MEET REMOTE.CO" in job_description:
                                    job_description = job_description.split("MEET REMOTE.CO")[0]

                            # Flatten description
                            job_description = " ".join(job_description.split()) # Replaces all whitespace with single space
                            
                            job_page.close()
                            
                            # Detect role type (FlexJobs logic)
                            role_type = 'EA' # Default
                            title_lower = title.lower()
                            if 'customer' in title_lower or 'success' in title_lower or 'support' in title_lower or 'client' in title_lower:
                                role_type = 'CS'
                            elif 'executive' in title_lower or 'assistant' in title_lower or 'admin' in title_lower:
                                role_type = 'EA'
                            else:
                                q_lower = query.lower()
                                if 'customer' in q_lower or 'success' in q_lower:
                                    role_type = 'CS'
                                elif 'executive' in q_lower or 'assistant' in q_lower:
                                    role_type = 'EA'
                            
                            # Parse salary (Priority: Metadata)
                            if salary_text:
                                salary_range, salary_annual, _ = parse_salary(salary_text)
                            else:
                                salary_range, salary_annual, _ = parse_salary(job_description)
                            
                            # Extract country/region from LOCATION
                            country_code = extract_country_from_location(location)
                            
                            # Calculate ranking
                            ranking = calculate_ranking(job_description, title, role_type, salary_annual, country_code)
                            
                            # Extract key requirements
                            key_requirements = extract_key_requirements(job_description)
                            
                            # Generate cover letter
                            try:
                                cover_letter = generate_cover_letter(job_description, title, company, role_type, job_url)
                            except Exception as e:
                                print(f"[!] Error generating cover letter: {e}")
                                cover_letter = ""
                            
                            # Build row - Ensure clean data
                            batch = [
                                today,
                                job_url,
                                company,
                                title,
                                role_type,
                                location,      # Mapped to Country/Region column per user request
                                job_schedule,  # Mapped to Job Timezone column per user request
                                salary_range,
                                ranking,
                                "Ready to Apply",
                                '',
                                '',
                                '',
                                cover_letter,
                                '',
                                job_description[:5000].strip(), # Limit length and trim
                                key_requirements,
                                job_url
                            ]
                            
                            information.append(batch)
                            jobs_collected += 1
                            print(f"[+] Added job {jobs_collected}/{max_jobs}: {title} at {company}")
                            
                        except Exception as e:
                            print(f"[!] Error processing job: {e}")
                            # Close page if open
                            try:
                                job_page.close()
                            except:
                                pass
                            continue
                    
                    print(f"\n[+] Collected {jobs_collected} jobs for query '{query}'")
                    
                except Exception as e:
                    print(f"[!] Error searching Remote.co for query '{query}': {e}")
                    import traceback
                    traceback.print_exc()
                    continue
            
            # Close browser
            print("\n[+] Closing browser...")
            page.close()
            browser.close()
            
        except Exception as e:
            print(f"[!] Error with Remote.co browser automation: {e}")
            import traceback
            traceback.print_exc()
            print("[!] Check the browser window for details")
    
    # Save to Google Sheets
    if len(information) != 0:
        current_values = get_values()
        start_index = len(current_values) if current_values else 0
        end_index = start_index + len(information)
        
        append_rows(information)
        if start_index > 0:
            dropdown_menu(start_index, end_index)
        
        print(f"\n[+] Successfully added {len(information)} new jobs from Remote.co to Google Sheets")
    else:
        print("\n[+] No new jobs found from Remote.co")


def extract_country_from_location(location_str):
    """Extract country code from location string."""
    if not location_str:
        return ''
    
    location_lower = location_str.lower()
    
    if 'usa' in location_lower or 'united states' in location_lower or ' us ' in location_lower or location_lower.endswith(' us'):
        return 'US'
    elif 'canada' in location_lower or ' ca ' in location_lower:
        return 'CA'
    elif 'uae' in location_lower or 'dubai' in location_lower or 'united arab emirates' in location_lower:
        return 'AE'
    elif 'uk' in location_lower or 'united kingdom' in location_lower or 'britain' in location_lower:
        return 'GB'
    elif 'anywhere' in location_lower or 'remote' in location_lower or 'worldwide' in location_lower:
        return 'REMOTE'
    
    # Try to extract country code
    import re
    country_match = re.search(r'\b([A-Z]{2})\b', location_str)
    if country_match:
        return country_match.group(1)
    
    return ''


if __name__ == '__main__':
    remote_co()
