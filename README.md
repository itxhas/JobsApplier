# Job Application Automation System

Automate your job search by scraping job postings from multiple sites, ranking them based on your CV, and generating personalized cover letters.

## Features

- 🔍 **Multi-site scraping**: Pangian.com, FlexJobs.com, Remote.co, Bayt.com
- 🤖 **AI-powered ranking**: Automatically scores jobs 1-5 based on CV fit, salary, and location
- ✍️ **Cover letter generation**: Creates personalized 150-200 word cover letters
- 📊 **Google Sheets integration**: Organizes everything in a structured spreadsheet
- 🎯 **Smart filtering**: Detects EA vs CS roles, avoids duplicates
- 📍 **Location preference**: Prioritizes USA, Canada, and Dubai

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure

1. **Google Sheets API:**
   - Get credentials from [Google Cloud Console](https://console.cloud.google.com/)
   - Download JSON key file
   - Edit `gsheet_api.py`:
     ```python
     SPREADSHEET_ID = "your-spreadsheet-id"
     KEY = 'credentials.json'
     ```

2. **OpenAI API:**
   - Get API key from [OpenAI Platform](https://platform.openai.com/)
   - Edit `chatgpt.py`:
     ```python
     api_key = 'your-api-key'
     ```

3. **CV Files:**
   - Place your CVs in `curriculums/`:
     - `EA.pdf` (Executive Assistant)
     - `CS.pdf` (Customer Success)

### 3. Run

```bash
# Run all scrapers
python main.py

# Run specific sites
python main.py --sites pangian bayt

# Custom search queries
python main.py --queries "executive assistant" "virtual assistant"
```

## Project Structure

```
Jobs_Applier/
├── main.py              # Main orchestrator
├── pangian.py          # Pangian scraper
├── flexjobs.py         # FlexJobs scraper
├── remote_co.py        # Remote.co scraper
├── bayt.py             # Bayt.com scraper
├── chatgpt.py          # AI functions
├── ranking_utils.py    # Ranking calculations
├── gsheet_api.py       # Google Sheets API
├── pdf_code.py         # CV extraction
├── requirements.txt    # Dependencies
├── SOP_GUIDE.md        # Detailed documentation
└── curriculums/
    ├── EA.pdf
    └── CS.pdf
```

## Google Sheet Columns

1. Date Found
2. Job Link
3. Company Name
4. Job Title
5. Role Type (EA/CS)
6. Country / Region
7. Job Timezone
8. Salary Range
9. Ranking (1-5)
10. Status (dropdown)
11. Date Applied
12. Follow Up Date
13. Interview Date
14. Cover Letter Text
15. Notes
16. Job Description
17. Key Requirements
18. Apply Link

## Ranking System

Jobs are ranked 1-5 based on:

- **Base Fit (1-4)**: AI analysis of CV match
- **Salary Adjustment**: +1 if ≥$80k, -1 if <$65k
- **Location Bonus**: +1 for USA, Canada, or Dubai

## Scheduling

### Windows Task Scheduler

1. Open Task Scheduler
2. Create Basic Task → Daily
3. Action: Start Program
4. Program: `python`
5. Arguments: `main.py`
6. Start in: Your project directory

### Make/n8n

Use a Schedule trigger → HTTP/Execute Command module to run `python main.py` daily.

## Documentation

See [SOP_GUIDE.md](SOP_GUIDE.md) for:
- Detailed setup instructions
- Troubleshooting guide
- Customization options
- Maintenance procedures

## Requirements

- Python 3.8+
- Google Sheets API access
- OpenAI API key
- CV files (PDF format)

## Notes

- **FlexJobs & Remote.co**: These are paid sites. You may need to add authentication/login functionality.
- **Rate Limiting**: Be respectful of site rate limits. The system includes delays.
- **API Costs**: Each job uses ~2-3 OpenAI API calls (ranking + cover letter).

## Support

For issues or questions, refer to the troubleshooting section in `SOP_GUIDE.md`.

---

**Version:** 1.0  
**Last Updated:** 2024

