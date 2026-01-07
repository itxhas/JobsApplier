"""
Scraper for Bayt.com using Playwright
"""

import time
import re
import random
from datetime import datetime, timedelta
from playwright.sync_api import sync_playwright

from chatgpt import analyze_job_fit, generate_cover_letter, detect_role_type
from gsheet_api import get_existing_job_links, initialize_sheet, append_rows, dropdown_menu, get_values
from ranking_utils import parse_salary, calculate_ranking, extract_key_requirements

# Configuration fallback
try:
    from config import HEADLESS_BROWSER
except ImportError:
    HEADLESS_BROWSER = False

today = datetime.now().strftime('%Y-%m-%d')

def bayt(search_queries=None, max_jobs=50):
    """
    Scrape job listings from Bayt.com using Playwright
    
    Args:
        search_queries: List of search terms (default: ['executive assistant', 'customer success'])
        max_jobs: Maximum jobs to collect
    """
    
    # Initialize the sheet if needed
    initialize_sheet()
    
    # Get existing job links to avoid duplicates
    existing_links = get_existing_job_links()
    
    if search_queries is None:
        search_queries = ['executive assistant', 'customer success']

    information = []
    
    print(f"[+] Starting browser for Bayt...")
    
    with sync_playwright() as p:
        # Launch browser with stealth settings
        browser = p.chromium.launch(
            headless=HEADLESS_BROWSER,
            args=[
                '--disable-http2',
                '--no-sandbox',
                '--disable-setuid-sandbox',
                '--disable-blink-features=AutomationControlled'
            ]
        )
        context = browser.new_context(
            viewport={'width': 1280, 'height': 800},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        )
        
        # Add stealth script
        context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
        """)
        
        for query in search_queries:
            page_num = 1
            jobs_collected = 0
            
            # Create a new page for searching
            page = context.new_page()
            
            try:
                # Initial search URL
                search_url = f"https://www.bayt.com/en/jobs/?keywords={query.replace(' ', '+')}&page={page_num}"
                print(f"\n[+] Searching Bayt for: '{query}'")
                print(f"[+] URL: {search_url}")
                
                try:
                    page.goto(search_url, timeout=60000)
                    time.sleep(3) # Wait for load
                    
                    # Handle any popups/overlays if they appear
                    try:
                        page.locator('.p-close, .close, button[aria-label="Close"]').first.click(timeout=3000)
                    except:
                        pass
                except Exception as e:
                    print(f"[!] Error accessing search page: {e}")
                    continue
                
                while jobs_collected < max_jobs:
                    print(f"    Processing page {page_num}...")
                    
                    # Wait for results
                    try:
                        page.wait_for_selector('li[data-js-job]', timeout=15000)
                    except:
                        # Try alternative selector
                        if page.locator('.jb-row').count() == 0:
                            print("[!] No job list found or timeout")
                            break
                        
                    # Find all job cards
                    job_cards = page.locator('li[data-js-job], .jb-row').all()
                    
                    if not job_cards:
                        print("[!] No jobs found on this page")
                        break
                        
                    print(f"[+] Found {len(job_cards)} job cards on page {page_num}")
                    
                    for card in job_cards:
                        if jobs_collected >= max_jobs:
                            break
                            
                        try:
                            # 1. Title & Link
                            title_elem = card.locator('h2 a, h3 a, .job-title a').first
                            if title_elem.count() == 0:
                                continue
                                
                            title = title_elem.inner_text().strip()
                            # Title cleaning: sometimes it has "New" or other tags
                            title = title.split('\n')[0].strip()
                            
                            href = title_elem.get_attribute('href')
                            if not href:
                                continue
                                
                            if href.startswith('/'):
                                href = f"https://www.bayt.com{href}"
                                
                            # Skip if seen
                            if href in existing_links:
                                continue
                            
                            existing_links.add(href)
                            
                            # 2. Company
                            company = ""
                            company_elem = card.locator('.job-company-location-wrapper a.t-bold, .company-name').first
                            if company_elem.count() > 0:
                                company = company_elem.inner_text().strip()
                            else:
                                # Fallback to img title
                                img_elem = card.locator('img.jb-logo').first
                                if img_elem.count() > 0:
                                    company = img_elem.get_attribute('title') or ""
                                    
                            # 3. Location
                            location = ""
                            loc_container = card.locator('.job-company-location-wrapper .t-mute.t-small, .location').first
                            if loc_container.count() > 0:
                                location = loc_container.inner_text().strip()
                                # Clean up formatting
                                location = location.replace('·', ',')
                                location = " ".join(location.split())
                                
                            # 4. Date Posted
                            date_posted_str = today # Default
                            # Look for data-automation-jobactivedate or specific spans
                            date_elem = card.locator('span[data-automation-id="job-active-date"], .jb-date span').first
                            if date_elem.count() > 0:
                                date_text = date_elem.inner_text().strip()
                                date_posted_str = parse_relative_date(date_text)
                                
                            # 5. Salary
                            salary_text = ""
                            salary_elem = card.locator('.jb-label-salary, .salary').first
                            if salary_elem.count() > 0:
                                salary_text = salary_elem.inner_text().strip()
                                
                            # 6. Schedule / Remote
                            schedule_text = ""
                            remote_elem = card.locator('.jb-label-remote').first
                            career_elem = card.locator('.jb-label-careerlevel').first
                            
                            features = []
                            if remote_elem.count() > 0: features.append(remote_elem.inner_text().strip())
                            if career_elem.count() > 0: features.append(career_elem.inner_text().strip())
                            
                            schedule_text = ", ".join(features)
                            
                            # 7. Job Description (Summary from card)
                            description = ""
                            desc_elem = card.locator('.jb-descr, .summary').first
                            if desc_elem.count() > 0:
                                description = desc_elem.inner_text().strip()
                                description = description.replace("Summary:", "").strip()
                                
                            # Format description to be one line
                            description = " ".join(description.split())
                            
                            full_description = description
                            
                            # Determine Role Type
                            role_type = 'EA'
                            title_lower = title.lower()
                            query_lower = query.lower()
                            
                            if any(x in title_lower for x in ['customer', 'success', 'support', 'client', 'service']):
                                role_type = 'CS'
                            elif any(x in title_lower for x in ['executive', 'assistant', 'admin', 'personal assistant']):
                                role_type = 'EA'
                            else:
                                if any(x in query_lower for x in ['customer', 'success']):
                                    role_type = 'CS'
                                elif any(x in query_lower for x in ['executive', 'assistant']):
                                    role_type = 'EA'
                                    
                            # Parse salary
                            salary_range, salary_annual, _ = parse_salary(salary_text if salary_text else description)
                            if not salary_range and salary_text:
                                salary_range = salary_text
                            
                            # Determine Country Code
                            country_code = "PK" # Default
                            loc_upper = location.upper()
                            if "UAE" in loc_upper or "DUBAI" in loc_upper or "EMIRATES" in loc_upper:
                                country_code = "AE"
                            elif "SAUDI" in loc_upper or "KSA" in loc_upper:
                                country_code = "SA"
                            elif "QATAR" in loc_upper:
                                country_code = "QA"
                            elif "KUWAIT" in loc_upper:
                                country_code = "KW"
                            elif "EGYPT" in loc_upper:
                                country_code = "EG"
                            elif "PAKISTAN" in loc_upper or "PK" in loc_upper:
                                country_code = "PK"
                                
                            ranking = calculate_ranking(full_description, title, role_type, salary_annual, country_code)
                            key_requirements = extract_key_requirements(full_description)
                            
                            # Cover Letter
                            cover_letter = "" 
                            if len(full_description) > 50:
                                try:
                                    cover_letter = generate_cover_letter(full_description, title, company, role_type, href)
                                except:
                                    pass
                                    
                            # Batch
                            batch = [
                                date_posted_str,  # Date Found
                                href,             # Job Link
                                company,          # Company Name
                                title,            # Job Title
                                role_type,        # Role Type
                                location,         # Country / Region
                                schedule_text,    # Job Timezone
                                salary_range,     # Salary Range
                                ranking,          # Ranking
                                "Ready to Apply", # Status
                                '',
                                '',
                                '',
                                cover_letter,
                                '',
                                full_description, # Job Description
                                key_requirements, # Key Requirements
                                href              # Apply Link
                            ]
                            
                            information.append(batch)
                            jobs_collected += 1
                            try:
                                print(f"[+] Added job {jobs_collected}: {title} at {company}")
                            except UnicodeEncodeError:
                                print(f"[+] Added job {jobs_collected}: {title.encode('ascii', 'ignore').decode()} at {company.encode('ascii', 'ignore').decode()}")
                            
                        except Exception as e:
                            print(f"[!] Error extracting job card: {e}")
                            
                    # Pagination
                    try:
                        next_btn = page.locator('a.pager-next, a:has-text("Next")').first
                        if next_btn.count() > 0 and 'disabled' not in (next_btn.get_attribute('class') or ''):
                            next_url = next_btn.get_attribute('href')
                            if next_url:
                                if next_url.startswith('/'): next_url = f"https://www.bayt.com{next_url}"
                                page.goto(next_url, timeout=30000)
                                page_num += 1
                                time.sleep(random.uniform(2, 4))
                            else:
                                break
                        else:
                            break
                    except:
                        break
                        
            except Exception as e:
                print(f"[!] Error in Bayt search iteration: {e}")
            finally:
                page.close()
                
        browser.close()

    if len(information) != 0:
        current_values = get_values()
        start_index = len(current_values) if current_values else 0
        end_index = start_index + len(information)
        append_rows(information)
        dropdown_menu(start_index, end_index)
        print(f"[+] Successfully added {len(information)} new jobs from Bayt")
    else:
        print("[+] No new jobs found from Bayt")

def parse_relative_date(date_text):
    """
    Parse relative dates like "3 days ago", "Yesterday", "Just now"
    """
    if not date_text:
        return today
        
    text = date_text.lower().strip()
    
    if "just now" in text or "minute" in text or "hour" in text or "today" in text:
        return today
        
    if "yesterday" in text:
        d = datetime.now() - timedelta(days=1)
        return d.strftime('%Y-%m-%d')
        
    # "3 days ago"
    match = re.search(r'(\d+)\s+day', text)
    if match:
        days = int(match.group(1))
        d = datetime.now() - timedelta(days=days)
        return d.strftime('%Y-%m-%d')
        
    match = re.search(r'(\d+)\s+week', text)
    if match:
        weeks = int(match.group(1))
        d = datetime.now() - timedelta(weeks=weeks)
        return d.strftime('%Y-%m-%d')
        
    match = re.search(r'(\d+)\s+month', text)
    if match:
        months = int(match.group(1))
        d = datetime.now() - timedelta(days=months*30)
        return d.strftime('%Y-%m-%d')
        
    return today

if __name__ == "__main__":
    bayt()
