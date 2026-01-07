from openai import OpenAI
from pdf_code import extract_text_ea, extract_text_cs
import os
import sys

# Try to import config, provide helpful error if not found
try:
    from config import OPENAI_API_KEY
    api_key = OPENAI_API_KEY
except ImportError:
    print("\n" + "="*60)
    print("ERROR: config.py not found!")
    print("="*60)
    print("Please create a config.py file with your OpenAI API key.")
    print("You can copy config_template.py and fill in your values:")
    print("  1. Copy config_template.py to config.py")
    print("  2. Add your OpenAI API key to OPENAI_API_KEY")
    print("  3. Get your API key from: https://platform.openai.com/api-keys")
    print("="*60 + "\n")
    sys.exit(1)

if not api_key or api_key == "":
    print("\n" + "="*60)
    print("ERROR: OpenAI API key not configured!")
    print("="*60)
    print("Please add your OpenAI API key to config.py")
    print("Get your API key from: https://platform.openai.com/api-keys")
    print("="*60 + "\n")
    sys.exit(1)

client = OpenAI(api_key=api_key)

# Global flag to suppress repetitive error logs
_quota_error_logged = False


def analyze_job_fit(job_description, job_title, role_type):
    """Analyze compatibility between a résumé and a job posting.
    Returns a single digit as string: 4 (high), 3 (medium), 2 (low), 1 (none).
    """

    # Select the résumé text depending on the role type
    if role_type == 'EA':
        resume_text = extract_text_ea()
    else:
        resume_text = extract_text_cs()

    # Build the prompt sent to the model
    prompt = f"""Analyze the résumé text, the job title, and the job posting description.
    Your response must follow these rules: if the job posting is highly compatible with the résumé, respond with the digit 4;
    if the compatibility is medium, respond with the digit 3; if the compatibility is low, respond with the digit 2;
    and if there is no compatibility between the résumé and the job posting, respond with the digit 1.

    Job posting description: {job_description}

    Job Title: {job_title}

    Résumé: {resume_text}
    """

    try:
        # Call the OpenAI chat completion API
        response = client.chat.completions.create(
            model="gpt-4o-mini",  # Fixed model name
            messages=[
                {"role": "system", "content": "You are an expert in analyzing résumé content to determine whether it is compatible with a job posting. Respond with only a single digit: 1, 2, 3, or 4."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,  # Lower temperature for more consistent scoring
        )

        # Extract text response and print token usage for monitoring
        response_text = response.choices[0].message.content.strip()

        print(f"[+] Job Fit Analysis - Prompt tokens: {response.usage.prompt_tokens}, Completion tokens: {response.usage.completion_tokens}, Total: {response.usage.total_tokens}")

        # Extract just the digit if response contains extra text
        for char in response_text:
            if char.isdigit():
                return char
        
        return response_text
    
    except Exception as e:
        # Handle quota errors and other API issues gracefully
        if "insufficient_quota" in str(e) or "429" in str(e):
            print(f"[!] OpenAI quota exceeded - using default ranking (3)")
            return "3"  # Default to medium fit
        else:
            print(f"[!] Error analyzing job fit: {e}")
            return "3"  # Default to medium fit on any error


def generate_cover_letter(job_description, job_title, company_name, role_type, job_link=""):
    """Generate a tailored cover letter (150-200 words) in English.
    
    Args:
        job_description: Full job posting description
        job_title: Job title
        company_name: Company name
        role_type: 'EA' or 'CS'
        job_link: Optional job link for context
    
    Returns:
        Cover letter text (150-200 words)
    """
    
    # Select the résumé text depending on the role type
    if role_type == 'EA':
        resume_text = extract_text_ea()
    else:
        resume_text = extract_text_cs()
    
    # Build the prompt for cover letter generation
    prompt = f"""Write a professional cover letter in English for this job application. 

Requirements:
- Length: 150-200 words
- Language: English (always)
- Style: Professional, confident, and tailored to the specific role

Structure:
1. Greeting: "Dear Hiring Manager," (or use a name if available in the job description)
2. Paragraph 1: "I'm writing to apply..." + why you're interested in the company/role
3. Paragraph 2: 2-3 achievements/skills with metrics aligned to the job description
4. Paragraph 3 (short): "What draws me..." + connection to mission/impact
5. Closing: "I'd welcome the opportunity..."
6. Sign-off: "Sincerely," or "Best regards," + [Your Name]

Guidelines:
- Use the job description to identify key requirements and mention how your experience matches
- Include 1-2 relevant metrics from the résumé that align with the job description
- Avoid generic phrases; be specific about the company/role
- Personalize based on the job description and company name
- Do NOT include placeholders like [Your Name] - just end with "Sincerely," or "Best regards,"

Job Title: {job_title}
Company Name: {company_name}
Job Description: {job_description[:2000]}  # Limit description length for token efficiency

Résumé: {resume_text[:3000]}  # Limit résumé length for token efficiency

Generate the cover letter now:"""

    try:
        # Call the OpenAI chat completion API
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are an expert cover letter writer who creates personalized, professional cover letters that highlight relevant experience and achievements."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,  # Slightly higher for more natural writing
        )

        # Extract text response
        cover_letter = response.choices[0].message.content.strip()

        print(f"[+] Cover Letter Generated - Prompt tokens: {response.usage.prompt_tokens}, Completion tokens: {response.usage.completion_tokens}, Total: {response.usage.total_tokens}")

        return cover_letter
    
    except Exception as e:
        # Handle quota errors and other API issues gracefully
        if "insufficient_quota" in str(e) or "429" in str(e):
            global _quota_error_logged
            if not _quota_error_logged:
                print(f"[!] OpenAI quota exceeded - skipping cover letter generation (Future errors suppressed)")
                _quota_error_logged = True
            return "[Cover letter generation skipped - OpenAI quota exceeded. Please add credits to your account.]"
        else:
            print(f"[!] Error generating cover letter: {e}")
            return "[Cover letter generation failed - please check OpenAI API configuration]"


def detect_role_type(job_title, job_description):
    """Detect if the job is EA (Executive Assistant) or CS (Customer Success) based on keywords.
    
    Returns:
        'EA', 'CS', or '' (empty if unclear)
    """
    
    # Keywords for EA roles
    ea_keywords = [
        'executive assistant', 'ea', 'executive support', 'administrative assistant',
        'personal assistant', 'pa', 'executive coordinator', 'chief of staff',
        'office manager', 'administrative coordinator'
    ]
    
    # Keywords for CS roles
    cs_keywords = [
        'customer success', 'cs', 'customer success manager', 'csm',
        'customer support', 'client success', 'customer experience',
        'account manager', 'customer relations', 'client relations'
    ]
    
    # Combine title and description for analysis
    text_to_analyze = (job_title + " " + job_description[:500]).lower()
    
    ea_score = sum(1 for keyword in ea_keywords if keyword in text_to_analyze)
    cs_score = sum(1 for keyword in cs_keywords if keyword in text_to_analyze)
    
    if ea_score > cs_score and ea_score > 0:
        return 'EA'
    elif cs_score > ea_score and cs_score > 0:
        return 'CS'
    else:
        return ''  # Unclear, will need manual review


# Backward compatibility
def chat_gpt(job_description, job_title, role_type):
    """Legacy function name - redirects to analyze_job_fit."""
    return analyze_job_fit(job_description, job_title, role_type)


