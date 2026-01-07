import pdfplumber
import os

# List files from the 'curriculums' folder
files = os.listdir('curriculums')

# Absolute path to the curriculums folder
folder_path = os.path.join(os.getcwd(), 'curriculums')

# Full paths for each file in the folder
file_paths = [os.path.join(folder_path, f) for f in files]

# Find EA and CS PDF paths (if present)
pdf_ea_path = next((p for p in file_paths if 'EA.pdf' in p), None)
pdf_cs_path = next((p for p in file_paths if 'CS.pdf' in p), None)


def extract_text_ea():
    """Extract and return the full text from the EA PDF file."""
    text = ''
    # Open the EA PDF and concatenate text from all pages
    with pdfplumber.open(pdf_ea_path) as pdf_file:
        for page in pdf_file.pages:
            text += page.extract_text() or ''
    return text


def extract_text_cs():
    """Extract and return the full text from the CS PDF file."""
    text = ''
    # Open the CS PDF and concatenate text from all pages
    with pdfplumber.open(pdf_cs_path) as pdf_file:
        for page in pdf_file.pages:
            text += page.extract_text() or ''
    return text


