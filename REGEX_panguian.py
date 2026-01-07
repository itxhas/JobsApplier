import re

"""Below are various regular expressions that can be used 
to extract annual, monthly, or hourly salaries from the text of each Panguian job description."""

annual_salary = re.compile(r'\$\d{2,3}[,.]\d{3}([,.]\d{2})?\s*[\-—–]?(to)?\s*(USD\s*|usd\s*)?\$\d{2,3}[,.]\d{3}([,.]\d{2})?|\$?\d{2}[kK]\s*[\-—–]?(to)?\s*\$?\d{2}[kK]|\$\d{2,3}[,.]\d{3}\s*(anual|annually)|up to \$\d{2,3}[.,]?\d{2,3}')


monthly_salary = re.compile(r'\$\d{1}[,.]\d{3}\s*[\-—–]?\s*\$\d{1}[.,]\d{3}|\$\d{3,4}\s*[\-—–]?\s*\$\d{3,4}|\$\d{3,4}\s*[\-—–]?\s*\$\d{1}[,.]\d{3}')



hourly_salary = re.compile(r'\$?\d{2}[.,]?(\d{2})?\s*[\-—–]?\s*\$?\d{2}[.,]?(\d{2})?\s*(/hour|per hour)?|up to \$?\d{2}[.,]?(\d{2})?\s*(/hour|per hour)?')

