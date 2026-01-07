"""
Main orchestrator script for job application automation.
Runs all scrapers and coordinates the workflow.
"""

import sys
import argparse
from datetime import datetime
from pangian import pangian
from flexjobs import flexjobs
from remote_co import remote_co
from bayt import bayt
from gsheet_api import initialize_sheet

def main():
    """Main function to run all job scrapers."""
    
    parser = argparse.ArgumentParser(description='Job Application Automation System')
    parser.add_argument('--sites', nargs='+', 
                       choices=['pangian', 'flexjobs', 'remote', 'bayt', 'all'],
                       default=['all'],
                       help='Which sites to scrape (default: all)')
    parser.add_argument('--queries', nargs='+',
                       default=['executive assistant', 'customer success'],
                       help='Search queries (default: executive assistant, customer success)')
    parser.add_argument('--max-jobs', type=int, default=30,
                       help='Maximum jobs per site (default: 30)')
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("Job Application Automation System")
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    # Initialize Google Sheet
    print("\n[+] Initializing Google Sheet...")
    try:
        initialize_sheet()
        print("[+] Google Sheet initialized successfully")
    except Exception as e:
        print(f"[!] Error initializing Google Sheet: {e}")
        sys.exit(1)
    
    sites_to_run = []
    if 'all' in args.sites:
        sites_to_run = ['pangian', 'flexjobs', 'remote', 'bayt']
    else:
        sites_to_run = args.sites
    
    # Map site names to functions
    site_functions = {
        'pangian': pangian,
        'flexjobs': flexjobs,
        'remote': remote_co,
        'bayt': bayt
    }
    
    # Run scrapers
    for site in sites_to_run:
        if site not in site_functions:
            print(f"[!] Unknown site: {site}")
            continue
        
        print(f"\n{'=' * 60}")
        print(f"Scraping {site.upper()}...")
        print(f"{'=' * 60}")
        
        try:
            scraper_func = site_functions[site]
            # Pangian uses max_jobs_per_query, others use max_jobs
            if site == 'pangian':
                scraper_func(search_queries=args.queries, max_jobs_per_query=args.max_jobs)
            else:
                scraper_func(search_queries=args.queries, max_jobs=args.max_jobs)
        except Exception as e:
            print(f"[!] Error scraping {site}: {e}")
            import traceback
            traceback.print_exc()
            continue
    
    print("\n" + "=" * 60)
    print(f"Completed at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    print("\n[+] All scrapers completed. Check your Google Sheet for results.")


if __name__ == '__main__':
    main()

