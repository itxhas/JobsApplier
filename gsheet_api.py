from googleapiclient.discovery import build
from google.oauth2 import service_account


SPREADSHEET_ID = "1jOM_AhnWmpxYY2Ahjsg6LEeONQtl_1SF0EMH6FP1S0Y"

def connect_gsheet():
    """Connect to the Google Sheets API and return the service client."""
    SCOPE = ["https://www.googleapis.com/auth/spreadsheets"]
    KEY = 'jobs-483606-75bebf488c8a.json'  # JSON key file
    creds = service_account.Credentials.from_service_account_file(KEY, scopes=SCOPE)
    service = build('sheets', 'v4', credentials=creds)
    return service


def get_values():
    """Retrieve values from the spreadsheet 'Jobs' range."""
    service = connect_gsheet()
    try:
        response = service.spreadsheets().values().get(spreadsheetId=SPREADSHEET_ID, range='Jobs').execute()
        values = response.get('values', [])
        return values
    except Exception as e:
        print(f"Error getting values: {e}")
        return []


def get_sheet_id(sheet_name="Jobs"):
    """Get the sheet ID for a given sheet name."""
    service = connect_gsheet()
    try:
        spreadsheet = service.spreadsheets().get(spreadsheetId=SPREADSHEET_ID).execute()
        for sheet in spreadsheet.get('sheets', []):
            if sheet['properties']['title'] == sheet_name:
                return sheet['properties']['sheetId']
        # If sheet not found, return the first sheet's ID
        if spreadsheet.get('sheets'):
            return spreadsheet['sheets'][0]['properties']['sheetId']
        return 0
    except Exception as e:
        print(f"Error getting sheet ID: {e}")
        return 0


def dropdown_menu(start_index, end_index, sheet_name="Jobs"):
    """Create a dropdown data validation on the Status column for a range of rows.
    
    start_index: zero-based start row index (1-based in Google Sheets, so add 1 for header)
    end_index: zero-based end row index (exclusive)
    sheet_name: Name of the sheet tab (default: "Jobs")
    Note: Status column is at index 9 (0-based), which is column J (1-based)
    """
    service = connect_gsheet()
    sheet_id = get_sheet_id(sheet_name)

    instruction = {
        "setDataValidation": {
            "range": {
                "sheetId": sheet_id,
                "startRowIndex": start_index + 1,  # +1 to skip header row
                "endRowIndex": end_index + 1,  # +1 to skip header row
                "startColumnIndex": 9,  # Status column (0-based: Date Found=0, Status=9)
                "endColumnIndex": 10
            },
            "rule": {
                "condition": {
                    "type": 'ONE_OF_LIST',  # fixed list of values
                    "values": [
                        {"userEnteredValue": "Ready to Apply"},
                        {"userEnteredValue": "Applied"},
                        {"userEnteredValue": "Pending / Waiting"},
                        {"userEnteredValue": "Follow-up Sent"},
                        {"userEnteredValue": "Rejected"},
                    ],
                },
                "showCustomUi": True,  # show dropdown UI
                "strict": True  # disallow values outside the list
            },
        },
    }

    request_body = {"requests": [instruction]}

    service.spreadsheets().batchUpdate(
        spreadsheetId=SPREADSHEET_ID,
        body=request_body
    ).execute()


def get_existing_job_links():
    """Get all existing job links from the sheet to check for duplicates.
    Returns a set of job links (column index 1)."""
    values = get_values()
    if not values or len(values) <= 1:  # No header or no data
        return set()
    
    # Skip header row (index 0), get job links from column 1
    existing_links = set()
    for row in values[1:]:  # Skip header
        if len(row) > 1 and row[1]:  # Check if Job Link exists
            existing_links.add(row[1].strip())
    return existing_links


def initialize_sheet():
    """Initialize the Google Sheet with headers if it doesn't exist."""
    service = connect_gsheet()
    
    # Check if sheet exists and has headers
    try:
        values = get_values()
        if values and len(values) > 0:
            # Headers already exist
            return
    except:
        pass
    
    # Headers in the exact order specified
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
    
    # Set Status column dropdown for header row (will be applied to new rows)
    # Note: This sets up the column, but dropdown_menu should be called for each new row batch


def append_rows(rows):
    """Append rows (list of lists) to the spreadsheet range 'Jobs'."""
    body = {"values": rows}
    service = connect_gsheet()
    service.spreadsheets().values().append(
        spreadsheetId=SPREADSHEET_ID,
        range="Jobs", # Name of the Google Sheets tab
        valueInputOption='RAW',
        body=body
    ).execute()


