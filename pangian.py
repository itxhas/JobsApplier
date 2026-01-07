import requests
from bs4 import BeautifulSoup
from datetime import datetime
from chatgpt import analyze_job_fit, generate_cover_letter, detect_role_type
from gsheet_api import append_rows, dropdown_menu, get_values, get_existing_job_links, initialize_sheet
from ranking_utils import parse_salary, calculate_ranking, extract_key_requirements

# Initialize current date in 'YYYY-MM-DD' format.
today = datetime.now().strftime('%Y-%m-%d')



def pangian(search_queries=None, max_jobs_per_query=30):
    """
    Main function to scrape job listings from Pangian, score them, and append to Google Sheets.
    
    Args:
        search_queries: List of search terms (default: ['executive assistant', 'customer success'])
        max_jobs_per_query: Maximum jobs to collect per search query
    """
    
    # Initialize the sheet if needed
    initialize_sheet()
    
    # Get existing job links to avoid duplicates
    existing_links = get_existing_job_links()
    
    if search_queries is None:
        search_queries = ['executive assistant', 'customer success']

    # HTTP headers to mimic a browser request; important to avoid being blocked by the remote site.
    headers = {
        'accept': 'application/json, text/plain, */*',
        'accept-language': 'es-ES,es;q=0.9,en;q=0.8',
        'priority': 'u=1, i',
        'referer': 'https://pangian.com/remote/job-board',
        'sec-ch-ua': '"Google Chrome";v="143", "Chromium";v="143", "Not A(Brand";v="24"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
        'sec-fetch-dest': 'empty',
        'sec-fetch-mode': 'cors',
        'sec-fetch-site': 'same-origin',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36',
    }

    information = []
    
    # Use a requests.Session for connection reuse and consistent headers.
    with requests.Session() as session:
        session.headers = headers

        for query in search_queries:
            page = 1
            jobs_collected = 0

            while jobs_collected < max_jobs_per_query:
                # Parameters for the API endpoint: page, limit, search query, etc.
                params = {
                    'page': page,
                    'limit': '50',
                    'q': query,
                    'featured': 'false',
                    'pro': 'false',
                }

                try:
                    # Call Pangian's public API endpoint returning JSON with job listings.
                    response = session.get(
                        'https://pangian.com/remote/api/v1/job-listings/search/location',
                        params=params,
                        headers=headers,
                        timeout=30
                    )
                    response.raise_for_status()
                    objeto_p = response.json()
                except Exception as e:
                    print(f"[!] Error fetching Pangian page {page} for query '{query}': {e}")
                    break

                jobs = objeto_p.get('data', [])

                if not jobs:
                    break

                for job in jobs:
                    if jobs_collected >= max_jobs_per_query:
                        break

                    job_link = job.get('job_url', '')
                    
                    # Skip if duplicate
                    if job_link in existing_links:
                        continue
                    
                    existing_links.add(job_link)  # Mark as seen

                    company = job.get('company', '')
                    title = job.get('job_title', '')
                    region = job.get('country_code', '')
                    time_zone = job.get('job_location', '')
                    date_found = today
                    description_html = job.get('description', '')

                    # Convert HTML description to plain text using BeautifulSoup.
                    soup = BeautifulSoup(description_html, 'lxml')
                    job_description = soup.get_text(strip=True, separator=' ')

                    # Detect role type (EA/CS)
                    role_type = detect_role_type(title, job_description)
                    if not role_type:
                        role_type = 'EA'  # Default to EA if unclear

                    # Parse salary
                    salary_min = job.get('job_salary_min')
                    salary_max = job.get('job_salary_max')
                    salary_text = job.get('salary', '')
                    salary_range, salary_annual, is_hourly = parse_salary(salary_text, salary_min, salary_max)

                    # Calculate ranking
                    ranking = calculate_ranking(job_description, title, role_type, salary_annual, region)

                    # Extract key requirements
                    key_requirements = extract_key_requirements(job_description)

                    # Generate cover letter
                    try:
                        cover_letter = generate_cover_letter(job_description, title, company, role_type, job_link)
                    except Exception as e:
                        print(f"[!] Error generating cover letter for {title}: {e}")
                        cover_letter = ""

                    # Fields to be filled later by the user/process.
                    status = "Ready to Apply"
                    date_applied = ''
                    follow_up_date = ''
                    interview_date = ''
                    notes = ''
                    apply_link = job_link  # Same as job link unless different

                    # Build row in the exact column order specified
                    # Date Found, Job Link, Company Name, Job Title, Role Type, Country/Region, 
                    # Job Timezone, Salary Range, Ranking, Status, Date Applied, Follow Up Date, 
                    # Interview Date, Cover Letter Text, Notes, Job Description, Key Requirements, Apply Link
                    batch = [
                        date_found,
                        job_link,
                        company,
                        title,
                        role_type,
                        region,
                        time_zone,
                        salary_range,
                        ranking,
                        status,
                        date_applied,
                        follow_up_date,
                        interview_date,
                        cover_letter,
                        notes,
                        job_description[:5000],  # Limit description length
                        key_requirements,
                        apply_link
                    ]

                    information.append(batch)
                    jobs_collected += 1

                total_pages = objeto_p.get('totalPages', 0)

                # Pagination: stop when we've reached the last page.
                if total_pages == page or total_pages == 0:
                    break
                else:
                    page = page + 1

    
    if len(information) != 0:
        current_values = get_values()
        start_index = len(current_values) if current_values else 0
        end_index = start_index + len(information)

        # Append collected rows to Google Sheets
        append_rows(information)
        
        # Set the dropdown menu for the new rows (Status column)
        if start_index > 0:  # Only if there's a header row
            dropdown_menu(start_index, end_index)
        
        print(f"[+] Successfully added {len(information)} new jobs from Pangian to Google Sheets")
    else:
        print("[+] No new jobs found from Pangian")

if __name__ == '__main__':
    # Entry point: run the scraper when executed as a script.
    pangian()