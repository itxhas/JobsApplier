"""
Utility functions for calculating job rankings and parsing salary information.
"""

import re
from chatgpt import detect_role_type, analyze_job_fit


def parse_salary(salary_text, salary_min=None, salary_max=None):
    """Parse salary information from text or numeric values.
    
    Args:
        salary_text: Salary string from job posting
        salary_min: Minimum salary (numeric)
        salary_max: Maximum salary (numeric)
    
    Returns:
        tuple: (salary_range_string, annual_salary_for_ranking, is_hourly)
    """
    if not salary_text and not salary_min:
        return ("", None, False)
    
    # If we have numeric values, use those
    if salary_min is not None:
        # Check if it's hourly (typically < 100)
        if salary_min < 100:
            # Assume hourly, convert to annual (2080 hours/year)
            annual_min = salary_min * 2080
            if salary_max:
                annual_max = salary_max * 2080
                return (f"${salary_min:.2f}/hr - ${salary_max:.2f}/hr", annual_min, True)
            return (f"${salary_min:.2f}/hr", annual_min, True)
        else:
            # Assume annual
            if salary_max:
                return (f"${salary_min:,.0f} - ${salary_max:,.0f}", salary_min, False)
            return (f"${salary_min:,.0f}", salary_min, False)
    
    # Parse from text
    salary_str = str(salary_text).strip()
    if not salary_str or salary_str.lower() in ['n/a', 'na', 'not specified', 'confidential']:
        return ("", None, False)
    
    # Try to extract numbers
    # Look for hourly rates
    hourly_pattern = r'\$?(\d{1,3}(?:[.,]\d{2})?)\s*(?:USD\s*)?(?:/hour|/hr|per hour|hourly)'
    hourly_match = re.search(hourly_pattern, salary_str, re.IGNORECASE)
    if hourly_match:
        hourly_rate = float(hourly_match.group(1).replace(',', '.'))
        annual = hourly_rate * 2080
        return (salary_str, annual, True)
    
    # Look for annual ranges
    annual_range_pattern = r'\$?(\d{1,3}(?:[.,]\d{3})*)\s*[\-—–]\s*\$?(\d{1,3}(?:[.,]\d{3})*)'
    range_match = re.search(annual_range_pattern, salary_str)
    if range_match:
        min_val = int(range_match.group(1).replace(',', '').replace('.', ''))
        max_val = int(range_match.group(2).replace(',', '').replace('.', ''))
        return (salary_str, min_val, False)
    
    # Look for single annual values
    annual_pattern = r'\$?(\d{1,3}(?:[.,]\d{3})+)'
    annual_match = re.search(annual_pattern, salary_str)
    if annual_match:
        val = int(annual_match.group(1).replace(',', '').replace('.', ''))
        return (salary_str, val, False)
    
    # Look for k notation (e.g., $50k-$80k)
    k_pattern = r'\$?(\d{1,3})k\s*[\-—–]?\s*\$?(\d{1,3})?k?'
    k_match = re.search(k_pattern, salary_str, re.IGNORECASE)
    if k_match:
        min_k = int(k_match.group(1)) * 1000
        if k_match.group(2):
            max_k = int(k_match.group(2)) * 1000
            return (salary_str, min_k, False)
        return (salary_str, min_k, False)
    
    return (salary_str, None, False)


def calculate_ranking(job_description, job_title, role_type, salary_annual, country_code):
    """Calculate the final ranking (1-5) for a job posting.
    
    Ranking logic:
    - Base fit (1-4): From AI analysis of CV match
    - Salary adjustment: +1 if >= 80k, 0 if 65k-79k, -1 if < 65k, 0 if not mentioned
    - Location preference: +1 for USA, Canada, Dubai (UAE)
    - Final ranking capped at 5
    
    Args:
        job_description: Job posting description
        job_title: Job title
        role_type: 'EA' or 'CS'
        salary_annual: Annual salary (numeric) or None
        country_code: Country code (e.g., 'US', 'CA', 'AE')
    
    Returns:
        int: Ranking from 1 to 5
    """
    
    # Step 1: Get base fit score from AI (1-4)
    base_score_str = analyze_job_fit(job_description, job_title, role_type)
    try:
        base_score = int(base_score_str.strip())
        # Ensure it's between 1-4
        base_score = max(1, min(4, base_score))
    except (ValueError, AttributeError):
        # Default to 3 if AI fails
        base_score = 3
    
    # Step 2: Salary adjustment
    salary_points = 0
    if salary_annual is not None:
        if salary_annual >= 80000:
            salary_points = 1
        elif salary_annual < 65000:
            salary_points = -1
        # 65k-79k gets 0 points (no change)
    
    # Step 3: Location preference
    preferred_locations = ['US', 'CA', 'AE']  # USA, Canada, Dubai (UAE)
    location_points = 1 if country_code in preferred_locations else 0
    
    # Step 4: Calculate total (cap at 5)
    total_ranking = base_score + salary_points + location_points
    total_ranking = max(1, min(5, total_ranking))  # Ensure between 1-5
    
    return total_ranking


def extract_key_requirements(job_description):
    """Extract key requirements/keywords from job description using simple heuristics.
    
    This is a placeholder - could be enhanced with AI if needed.
    For now, returns common keywords found in job descriptions.
    """
    common_keywords = [
        'remote', 'full-time', 'part-time', 'contract', 'experience',
        'years', 'bachelor', 'degree', 'certification', 'skills',
        'proficient', 'expert', 'fluent', 'native', 'bilingual'
    ]
    
    found_keywords = []
    desc_lower = job_description.lower()
    for keyword in common_keywords:
        if keyword in desc_lower:
            found_keywords.append(keyword)
    
    return ", ".join(found_keywords[:10])  # Limit to 10 keywords

