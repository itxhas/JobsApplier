# Job Application Automation System - Standard Operating Procedure (SOP)

## Table of Contents

1. [Overview](#overview)
2. [Initial Setup](#initial-setup)
3. [Configuration](#configuration)
4. [Running the Automation](#running-the-automation)
5. [Scheduling Daily Runs](#scheduling-daily-runs)
6. [Google Sheet Structure](#google-sheet-structure)
7. [Troubleshooting](#troubleshooting)
8. [Maintenance](#maintenance)
9. [Customization](#customization)

---

## Overview

This automation system scrapes job postings from 4 websites:

- **Pangian.com** (free)
- **FlexJobs.com** (paid - requires subscription)
- **Remote.co** (paid - requires subscription)
- **Bayt.com** (free)

For each job found, the system:

- Detects if it's an EA (Executive Assistant) or CS (Customer Success) role
- Calculates a ranking (1-5) based on CV fit, salary, and location
- Generates a personalized cover letter (150-200 words)
- Adds everything to a Google Sheet with proper organization

---

## Initial Setup

### 1. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 2. Set Up Google Sheets API

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project (or select existing)
3. Enable the **Google Sheets API**
4. Create a **Service Account**:
   - Go to "IAM & Admin" > "Service Accounts"
   - Click "Create Service Account"
   - Give it a name (e.g., "job-automation")
   - Grant it "Editor" role
   - Click "Done"
5. Create a **JSON Key**:
   - Click on the service account
   - Go to "Keys" tab
   - Click "Add Key" > "Create new key"
   - Choose "JSON" format
   - Download the JSON file
6. Save the JSON file in the project folder (e.g., `credentials.json`)
7. **Share your Google Sheet** with the service account email (found in the JSON file)

### 3. Configure Google Sheet Settings

Edit `gsheet_api.py`:

```python
SPREADSHEET_ID = "your-spreadsheet-id-here"  # Found in the Google Sheet URL
KEY = 'credentials.json'  # Path to your downloaded JSON key file
```

**To find your Spreadsheet ID:**

- Open your Google Sheet
- Look at the URL: `https://docs.google.com/spreadsheets/d/SPREADSHEET_ID/edit`
- Copy the `SPREADSHEET_ID` part

### 4. Set Up OpenAI API

Edit `chatgpt.py`:

```python
api_key = 'your-openai-api-key-here'
```

**To get an OpenAI API key:**

1. Go to [OpenAI Platform](https://platform.openai.com/)
2. Sign up or log in
3. Go to "API Keys"
4. Create a new secret key
5. Copy and paste it into `chatgpt.py`

**Important:** Keep your API keys secure. Never commit them to version control.

### 5. Verify CV Files

Ensure your CV files are in the `curriculums/` folder:

- `curriculums/EA.pdf` - Executive Assistant CV
- `curriculums/CS.pdf` - Customer Success CV

---

## Configuration

### Search Queries

By default, the system searches for:

- "executive assistant"
- "customer success"

To change this, edit `main.py` or use command-line arguments:

```bash
python main.py --queries "executive assistant" "virtual assistant" "customer success"
```

### Maximum Jobs Per Site

Default: 30 jobs per site per run. Change with:

```bash
python main.py --max-jobs 50
```

### Ranking Criteria

The ranking system (1-5) works as follows:

**Base Fit (1-4):** Determined by AI comparing your CV to the job description

- 4 = High fit
- 3 = Medium fit
- 2 = Low fit
- 1 = No fit

**Salary Adjustment:**

- +1 point if salary ≥ $80,000/year
- 0 points if salary $65,000-$79,999/year
- -1 point if salary < $65,000/year
- 0 points if salary not mentioned

**Location Preference:**

- +1 point for USA, Canada, or Dubai (UAE)

**Final Ranking:** Base + Salary + Location (capped at 5)

To adjust these thresholds, edit `ranking_utils.py`.

### Preferred Locations

Currently set to: USA, Canada, Dubai (UAE)

To change, edit `ranking_utils.py`:

```python
preferred_locations = ['US', 'CA', 'AE']  # Add more country codes as needed
```

---

## Running the Automation

### Run All Sites

```bash
python main.py
```

### Run Specific Sites

```bash
python main.py --sites pangian bayt
```

Available sites: `pangian`, `flexjobs`, `remote`, `bayt`

### Run with Custom Settings

```bash
python main.py --sites all --queries "executive assistant" "customer success" --max-jobs 50
```

---

## Scheduling Daily Runs

### Option 1: Windows Task Scheduler

1. Open **Task Scheduler** (search in Windows)
2. Click "Create Basic Task"
3. Name it "Job Automation Daily"
4. Set trigger to "Daily" at your preferred time (e.g., 9:00 AM)
5. Action: "Start a program"
6. Program: `python` (or full path: `C:\Python\python.exe`)
7. Arguments: `D:\Hassan Ali\Paid Projects\Scrapping\Jobs_Applier\main.py`
8. Start in: `D:\Hassan Ali\Paid Projects\Scrapping\Jobs_Applier`
9. Click "Finish"

### Option 2: Using Make (Integromat) or n8n

**For Make (Integromat):**

1. Create a new scenario
2. Add a "Schedule" module (trigger every day at your time)
3. Add an "HTTP" module to call your script
   - Method: POST
   - URL: Your server endpoint (if hosting)
   - Or use Make's "Run Python Script" module

**For n8n:**

1. Create a new workflow
2. Add a "Schedule Trigger" node (daily at your time)
3. Add an "Execute Command" node:
   - Command: `python`
   - Arguments: `main.py`
   - Working Directory: Your project path

### Option 3: Python Script with Schedule

Create `scheduler.py`:

```python
import schedule
import time
from main import main

# Schedule daily at 9:00 AM
schedule.every().day.at("09:00").do(main)

while True:
    schedule.run_pending()
    time.sleep(3600)  # Check every hour
```

Run: `python scheduler.py`

---

## Google Sheet Structure

The sheet has the following columns (in order):

1. **Date Found** - When the job was scraped
2. **Job Link** - URL to the job posting
3. **Company Name** - Company name
4. **Job Title** - Job title
5. **Role Type** - EA or CS (auto-detected)
6. **Country / Region** - Country code (e.g., US, CA, AE)
7. **Job Timezone** - Timezone or location info
8. **Salary Range** - Salary information if available
9. **Ranking** - 1-5 score (5 = best fit)
10. **Status** - Dropdown with: Ready to Apply, Applied, Pending / Waiting, Follow-up Sent, Rejected
11. **Date Applied** - When you applied (manual entry)
12. **Follow Up Date** - When to follow up (manual entry)
13. **Interview Date** - Interview date (manual entry)
14. **Cover Letter Text** - Auto-generated cover letter
15. **Notes** - Your notes (manual entry)
16. **Job Description** - Full job description (for reference)
17. **Key Requirements / Keywords** - Extracted keywords
18. **Apply Link** - Link to apply (usually same as Job Link)

### Using the Sheet

1. **Filter by Ranking:** Click the filter icon on the Ranking column, sort by highest first
2. **Filter by Status:** Use the Status dropdown to see jobs by stage
3. **Filter by Role Type:** Filter column E to see only EA or CS roles
4. **Filter by Location:** Filter column F to see preferred locations

---

## Troubleshooting

### Error: "Invalid credentials" or "Permission denied"

**Solution:**

1. Check that your JSON key file path is correct in `gsheet_api.py`
2. Verify the service account email has access to the Google Sheet
3. Make sure the Google Sheets API is enabled in Google Cloud Console

### Error: "OpenAI API error" or "Invalid API key"

**Solution:**

1. Verify your OpenAI API key in `chatgpt.py`
2. Check your OpenAI account has credits/balance
3. Ensure you're using a valid model name (currently `gpt-4o-mini`)

### No jobs found / Scraper returns empty

**Possible causes:**

1. **Site structure changed:** The website may have updated their HTML. You'll need to update the selectors in the scraper file.
2. **Rate limiting:** The site may be blocking requests. Add delays between requests.
3. **Authentication required:** For paid sites (FlexJobs, Remote.co), you may need to add login functionality.
4. **No new jobs:** All jobs may already be in the sheet (duplicate detection working).

**Solution:**

- Check the console output for error messages
- Test the scraper individually: `python pangian.py`
- Verify the site is accessible in a browser

### Duplicate jobs being added

**Solution:**

- The duplicate detection uses the Job Link column
- If the same job has different URLs, it may be added twice
- Check that `get_existing_job_links()` is working correctly

### Cover letters not generating

**Possible causes:**

1. OpenAI API error (check API key and credits)
2. Job description too long (currently limited to 2000 chars for efficiency)
3. Network timeout

**Solution:**

- Check console for error messages
- Verify OpenAI API is working: test with a simple API call
- Increase timeout in `chatgpt.py` if needed

### Ranking seems incorrect

**Solution:**

1. Check that the correct CV is being used (EA vs CS)
2. Verify salary parsing is working (check Salary Range column)
3. Review the ranking logic in `ranking_utils.py`
4. The base fit (1-4) comes from AI - if consistently wrong, you may need to refine the prompt in `chatgpt.py`

---

## Maintenance

### Weekly Tasks

1. **Review Google Sheet:**
   - Check for jobs with Ranking 4-5 (best fits)
   - Update Status column as you apply
   - Review and edit cover letters if needed

2. **Monitor API Usage:**
   - Check OpenAI API usage dashboard
   - Monitor costs (each job uses ~2-3 API calls)

### Monthly Tasks

1. **Update CVs:**
   - If you update your CVs, replace the PDFs in `curriculums/`
   - The system will automatically use the new CVs

2. **Review Scrapers:**
   - Test each scraper individually
   - Check if site structures have changed
   - Update selectors if needed

3. **Optimize Search Queries:**
   - Review which queries return the best results
   - Adjust search terms in `main.py` or command-line args

### When Sites Change Structure

If a website updates their HTML:

1. **Identify the change:**
   - Run the scraper and check error messages
   - Inspect the website's HTML (right-click > Inspect)

2. **Update the scraper:**
   - Open the relevant scraper file (e.g., `pangian.py`)
   - Find the CSS selectors (e.g., `soup.find('div', class_='job-listing')`)
   - Update to match the new HTML structure
   - Test with: `python pangian.py`

3. **Common changes:**
   - Class names change
   - HTML structure changes
   - JavaScript-rendered content (may need Selenium)

### Adding New Sites

To add a new job site:

1. Create a new file (e.g., `newsite.py`)
2. Follow the pattern from existing scrapers
3. Import required functions:

   ```python
   from chatgpt import detect_role_type, generate_cover_letter
   from ranking_utils import parse_salary, calculate_ranking
   from gsheet_api import get_existing_job_links, append_rows, dropdown_menu
   ```

4. Add the scraper function to `main.py`:

   ```python
   from newsite import newsite
   site_functions['newsite'] = newsite
   ```

---

## Customization

### Adjusting Ranking Criteria

Edit `ranking_utils.py`:

```python
def calculate_ranking(...):
    # Change salary thresholds
    if salary_annual >= 90000:  # Changed from 80000
        salary_points = 1
    # ... etc
```

### Changing Cover Letter Style

Edit `chatgpt.py` → `generate_cover_letter()` function:

Modify the prompt to change:

- Length (currently 150-200 words)
- Structure
- Tone
- Specific requirements

### Adding More Role Types

1. Update `detect_role_type()` in `chatgpt.py` to detect new roles
2. Add new CV files in `curriculums/` (e.g., `PM.pdf` for Project Manager)
3. Update `pdf_code.py` to extract text from new CVs
4. Update `chatgpt.py` to use the correct CV based on role type

### Modifying Search Queries

**Temporary (command line):**

```bash
python main.py --queries "your query" "another query"
```

**Permanent (code):**
Edit `main.py`:

```python
parser.add_argument('--queries', nargs='+',
                   default=['your', 'default', 'queries'],
                   help='Search queries')
```

---

## Support & Contact

If you encounter issues not covered in this guide:

1. Check the console output for error messages
2. Review the relevant scraper file for the failing site
3. Test individual components (Google Sheets API, OpenAI API)
4. Verify all credentials and API keys are correct

---

## Quick Reference

### File Structure

```text
Jobs_Applier/
├── main.py                 # Main orchestrator
├── pangian.py             # Pangian scraper
├── flexjobs.py            # FlexJobs scraper
├── remote_co.py           # Remote.co scraper
├── bayt.py                # Bayt.com scraper
├── chatgpt.py             # AI functions (ranking, cover letters)
├── ranking_utils.py       # Ranking calculations
├── gsheet_api.py          # Google Sheets integration
├── pdf_code.py            # CV text extraction
├── requirements.txt       # Python dependencies
├── SOP_GUIDE.md          # This file
└── curriculums/
    ├── EA.pdf            # Executive Assistant CV
    └── CS.pdf            # Customer Success CV
```

### Common Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run all scrapers
python main.py

# Run specific site
python main.py --sites pangian

# Run with custom queries
python main.py --queries "executive assistant" "virtual assistant"

# Test individual scraper
python pangian.py
```

---

**Last Updated:** 2024
**Version:** 1.0
