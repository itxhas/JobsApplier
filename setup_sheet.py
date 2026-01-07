"""
Temporary script to set up the Google Sheet structure.
This will create the Jobs sheet tab and initialize headers.
"""
from googleapiclient.discovery import build
from google.oauth2 import service_account

SPREADSHEET_ID = "1jOM_AhnWmpxYY2Ahjsg6LEeONQtl_1SF0EMH6FP1S0Y"
KEY = 'jobs-483606-75bebf488c8a.json'

def setup_sheet():
    """Set up the Google Sheet with the Jobs tab and headers."""
    SCOPE = ["https://www.googleapis.com/auth/spreadsheets"]
    creds = service_account.Credentials.from_service_account_file(KEY, scopes=SCOPE)
    service = build('sheets', 'v4', credentials=creds)
    
    print("[+] Checking spreadsheet access...")
    try:
        # Get current spreadsheet metadata
        spreadsheet = service.spreadsheets().get(spreadsheetId=SPREADSHEET_ID).execute()
        print(f"[+] Successfully accessed spreadsheet: {spreadsheet.get('properties', {}).get('title', 'Unknown')}")
        
        # List existing sheets
        sheets = spreadsheet.get('sheets', [])
        print(f"[+] Found {len(sheets)} existing sheet(s):")
        for sheet in sheets:
            print(f"    - {sheet['properties']['title']}")
        
        # Check if "Jobs" sheet exists
        jobs_sheet_exists = any(sheet['properties']['title'] == 'Jobs' for sheet in sheets)
        
        if not jobs_sheet_exists:
            print("\n[+] Creating 'Jobs' sheet tab...")
            requests = [{
                'addSheet': {
                    'properties': {
                        'title': 'Jobs',
                        'gridProperties': {
                            'rowCount': 1000,
                            'columnCount': 18
                        }
                    }
                }
            }]
            
            batch_update_request = {'requests': requests}
            service.spreadsheets().batchUpdate(
                spreadsheetId=SPREADSHEET_ID,
                body=batch_update_request
            ).execute()
            print("[+] 'Jobs' sheet created successfully!")
        else:
            print("[+] 'Jobs' sheet already exists!")
        
        # Add headers
        print("\n[+] Setting up column headers...")
        headers = [
            "Date Found",
            "Job Link",
            "Company Name",
            "Job Title",
            "Role Type",
            "Country / Region",
            "Job Timezone",
            "Salary Range",
            "Ranking",
            "Status",
            "Date Applied",
            "Follow Up Date",
            "Interview Date",
            "Cover Letter Text",
            "Notes",
            "Job Description",
            "Key Requirements / Keywords",
            "Apply Link"
        ]
        
        body = {"values": [headers]}
        service.spreadsheets().values().update(
            spreadsheetId=SPREADSHEET_ID,
            range="Jobs!A1",
            valueInputOption='RAW',
            body=body
        ).execute()
        print("[+] Headers added successfully!")
        
        print("\n" + "="*60)
        print("✓ Google Sheet setup complete!")
        print("="*60)
        print(f"\nIMPORTANT: Make sure you've shared this sheet with:")
        print("  jobapplier@jobs-483606.iam.gserviceaccount.com")
        print("  (with Editor permissions)")
        print("\nSheet URL:")
        print(f"  https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/edit")
        
    except Exception as e:
        print(f"\n[!] Error: {e}")
        print("\nPossible issues:")
        print("1. The service account email hasn't been shared with the sheet")
        print("   Share with: jobapplier@jobs-483606.iam.gserviceaccount.com")
        print("2. The spreadsheet ID is incorrect")
        print("3. The credentials file is invalid")
        return False
    
    return True

if __name__ == '__main__':
    setup_sheet()
