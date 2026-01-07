# Quick Start: Create Your config.py File

Follow these steps to complete the setup:

## Step 1: Create config.py

Create a new file called `config.py` in the `Jobs_Applier` folder with this exact content:

```python
# Configuration file for API keys and settings

# OpenAI API Key (required for ranking and cover letter generation)
# Get your key from: https://platform.openai.com/api-keys
OPENAI_API_KEY = "YOUR_API_KEY_HERE"

# Google Sheets Configuration (already set up - don't change)
GOOGLE_SPREADSHEET_ID = "1jOM_AhnWmpxYY2Ahjsg6LEeONQtl_1SF0EMH6FP1S0Y"
GOOGLE_CREDENTIALS_FILE = "jobs-483606-75bebf488c8a.json"

# Search Configuration
DEFAULT_SEARCH_QUERIES = ['executive assistant', 'customer success']
DEFAULT_MAX_JOBS = 30

# Location Preferences (for ranking)
PREFERRED_COUNTRIES = ['US', 'CA', 'AE']  # USA, Canada, Dubai (UAE)

# Salary Thresholds (for ranking)
SALARY_HIGH_THRESHOLD = 80000  # >= this gets +1 point
SALARY_LOW_THRESHOLD = 65000   # < this gets -1 point
```

## Step 2: Get Your OpenAI API Key

1. Go to https://platform.openai.com/api-keys
2. Sign in or create an account
3. Click "Create new secret key"
4. Copy the key (starts with `sk-proj-...` or `sk-...`)

## Step 3: Add Your API Key

Replace `"YOUR_API_KEY_HERE"` in config.py with your actual API key.

Example:
```python
OPENAI_API_KEY = "sk-proj-abc123xyz..."
```

## Step 4: Test the System

Run a small test:
```bash
python main.py --sites pangian --max-jobs 2
```

## Step 5: Check Your Results

Open your Google Sheet:
https://docs.google.com/spreadsheets/d/1jOM_AhnWmpxYY2Ahjsg6LEeONQtl_1SF0EMH6FP1S0Y/edit

---

## ✅ What's Already Done

- ✅ Google Sheets connected and configured
- ✅ All 4 scrapers ready (Pangian, FlexJobs, Remote.co, Bayt)
- ✅ AI ranking and cover letter generation implemented
- ✅ CV files loaded (EA.pdf and CS.pdf)
- ✅ Duplicate detection working
- ✅ Status dropdown configured

## ⚠️ What You Need to Do

- ⚠️ Create config.py file with your OpenAI API key

That's it! Once you add your API key, the system is ready to use.
