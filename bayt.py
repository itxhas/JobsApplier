"""
Scraper for Bayt.com
"""

import requests
from bs4 import BeautifulSoup
from datetime import datetime
from chatgpt import analyze_job_fit, generate_cover_letter, detect_role_type
from gsheet_api import get_existing_job_links, initialize_sheet, append_rows, dropdown_menu, get_values
from ranking_utils import parse_salary, calculate_ranking, extract_key_requirements

today = datetime.now().strftime('%Y-%m-%d')


def bayt(search_queries=None, max_jobs=50):
    """
    Scrape job listings from Bayt.com
    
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

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9,ar;q=0.8',
    }

    information = []
    
    with requests.Session() as session:
        session.headers.update(headers)
        
        for query in search_queries:
            jobs_collected = 0
            page = 1
            
            while jobs_collected < max_jobs:
                # Bayt.com search URL (adjust based on actual site structure)
                search_url = f"https://www.bayt.com/en/jobs/?keywords={query.replace(' ', '+')}&page={page}"
                
                try:
                    response = session.get(search_url, timeout=30)
                    response.raise_for_status()
                    soup = BeautifulSoup(response.content, 'html.parser')
                    
                    # TODO: Parse job listings from Bayt.com HTML structure
                    # Find the actual selectors for job listings
                    job_listings = soup.find_all('li', class_='has-pointer-d')  # Placeholder selector
                    
                    if not job_listings:
                        break  # No more jobs
                    
                    for job_elem in job_listings:
                        if jobs_collected >= max_jobs:
                            break
                        
                        try:
                            # Extract job information (adjust selectors based on actual HTML)
                            title_elem = job_elem.find('h2', class_='jb-title')
                            if not title_elem:
                                continue
                            
                            link_elem = title_elem.find('a')
                            if not link_elem:
                                continue
                            
                            title = link_elem.get_text(strip=True)
                            job_link = link_elem.get('href', '')
                            
                            # Make absolute URL if relative
                            if job_link.startswith('/'):
                                job_link = f"https://www.bayt.com{job_link}"
                            
                            # Skip if duplicate
                            if job_link in existing_links:
                                continue
                            
                            existing_links.add(job_link)
                            
                            # Extract other fields
                            company_elem = job_elem.find('b', class_='jb-company-name')
                            company = company_elem.get_text(strip=True) if company_elem else ''
                            
                            location_elem = job_elem.find('span', class_='jb-location')
                            location = location_elem.get_text(strip=True) if location_elem else ''
                            
                            # Get full job description
                            try:
                                job_page = session.get(job_link, timeout=30)
                                job_soup = BeautifulSoup(job_page.content, 'html.parser')
                                desc_elem = job_soup.find('div', class_='job-description')
                                job_description = desc_elem.get_text(strip=True, separator=' ') if desc_elem else ''
                            except:
                                job_description = ''
                            
                            # Detect role type
                            role_type = detect_role_type(title, job_description)
                            if not role_type:
                                role_type = 'EA'
                            
                            # Parse salary (Bayt often shows salary in job listing)
                            salary_elem = job_elem.find('span', class_='jb-salary')
                            salary_text = salary_elem.get_text(strip=True) if salary_elem else ''
                            salary_range, salary_annual, _ = parse_salary(salary_text)
                            
                            # Extract country/region (Bayt is Middle East focused, often UAE)
                            country_code = extract_country_from_location(location)
                            if not country_code and 'dubai' in location.lower():
                                country_code = 'AE'
                            
                            # Calculate ranking
                            ranking = calculate_ranking(job_description, title, role_type, salary_annual, country_code)
                            
                            # Extract key requirements
                            key_requirements = extract_key_requirements(job_description)
                            
                            # Generate cover letter
                            try:
                                cover_letter = generate_cover_letter(job_description, title, company, role_type, job_link)
                            except Exception as e:
                                print(f"[!] Error generating cover letter for {title}: {e}")
                                cover_letter = ""
                            
                            # Build row
                            batch = [
                                today,
                                job_link,
                                company,
                                title,
                                role_type,
                                country_code,
                                location,
                                salary_range,
                                ranking,
                                "Ready to Apply",
                                '',
                                '',
                                '',
                                cover_letter,
                                '',
                                job_description[:5000],
                                key_requirements,
                                job_link
                            ]
                            
                            information.append(batch)
                            jobs_collected += 1
                            
                        except Exception as e:
                            print(f"[!] Error processing Bayt job: {e}")
                            continue
                    
                    # Check if there are more pages
                    next_page = soup.find('a', class_='pager-next')
                    if not next_page or 'disabled' in next_page.get('class', []):
                        break
                    
                    page += 1
                        
                except Exception as e:
                    print(f"[!] Error fetching Bayt for query '{query}' page {page}: {e}")
                    break
    
    if len(information) != 0:
        current_values = get_values()
        start_index = len(current_values) if current_values else 0
        end_index = start_index + len(information)
        
        append_rows(information)
        if start_index > 0:
            dropdown_menu(start_index, end_index)
        
        print(f"[+] Successfully added {len(information)} new jobs from Bayt.com to Google Sheets")
    else:
        print("[+] No new jobs found from Bayt.com")


def extract_country_from_location(location_str):
    """Extract country code from location string."""
    if not location_str:
        return ''
    
    location_lower = location_str.lower()
    
    if 'usa' in location_lower or 'united states' in location_lower or 'us' in location_lower:
        return 'US'
    elif 'canada' in location_lower or 'ca' in location_lower:
        return 'CA'
    elif 'uae' in location_lower or 'dubai' in location_lower or 'united arab emirates' in location_lower:
        return 'AE'
    elif 'saudi' in location_lower or 'ksa' in location_lower:
        return 'SA'
    elif 'qatar' in location_lower:
        return 'QA'
    elif 'kuwait' in location_lower:
        return 'KW'
    elif 'bahrain' in location_lower:
        return 'BH'
    elif 'oman' in location_lower:
        return 'OM'
    
    return location_str[:2].upper() if len(location_str) >= 2 else ''

