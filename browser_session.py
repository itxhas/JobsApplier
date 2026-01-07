"""
Browser session management for authenticated scrapers.
Handles login, cookie storage, and session persistence.
"""

import json
import os
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, Browser, BrowserContext, Page

# Session storage directory
SESSIONS_DIR = Path(__file__).parent / "sessions"
SESSIONS_DIR.mkdir(exist_ok=True)

# Cookie file paths
REMOTE_CO_COOKIES = SESSIONS_DIR / "remote_co_cookies.json"
FLEXJOBS_COOKIES = SESSIONS_DIR / "flexjobs_cookies.json"


def save_cookies(context: BrowserContext, cookie_file: Path):
    """Save browser cookies to a JSON file."""
    cookies = context.cookies()
    with open(cookie_file, 'w') as f:
        json.dump(cookies, f, indent=2)
    print(f"[+] Cookies saved to {cookie_file}")


def load_cookies(context: BrowserContext, cookie_file: Path) -> bool:
    """Load cookies from a JSON file into the browser context."""
    if not cookie_file.exists():
        return False
    
    try:
        with open(cookie_file, 'r') as f:
            cookies = json.load(f)
        context.add_cookies(cookies)
        print(f"[+] Cookies loaded from {cookie_file}")
        return True
    except Exception as e:
        print(f"[!] Error loading cookies: {e}")
        return False


def login_remote_co(page: Page, email: str, password: str) -> bool:
    """
    Log in to Remote.co and return True if successful.
    Uses exact selectors from the login form.
    
    Args:
        page: Playwright page object
        email: Login email
        password: Login password
    
    Returns:
        True if login successful, False otherwise
    """
    try:
        print("[+] Navigating to Remote.co login page...")
        page.goto("https://remote.co/login", timeout=60000)
        
        # Wait for the login form to load
        print("[+] Waiting for login form...")
        page.wait_for_selector('input#email', timeout=15000)
        
        print("[+] Filling in email...")
        # Fill email field using the exact selector from the form
        page.fill('input#email', email)
        
        print("[+] Filling in password...")
        # Fill password field using the exact selector from the form
        page.fill('input#password', password)
        
        # Small delay to ensure form is ready
        time.sleep(1)
        
        print("[+] Clicking Log In button...")
        # Click the login submit button using the exact ID from the form
        page.click('button#login-submit')
        
        # Wait for navigation after login
        print("[+] Waiting for login to complete...")
        time.sleep(3)  # Give time for login to process
        
        # Check if login was successful
        current_url = page.url
        print(f"[+] Current URL after login: {current_url}")
        
        # If we're not on the login page anymore, consider it successful
        if "login" not in current_url.lower():
            print("[+] Login successful! Redirected from login page")
            return True
        
        # Check for error messages
        error_selectors = ['.error', '.alert-danger', '[class*="error"]', '.sc-error']
        for selector in error_selectors:
            if page.locator(selector).count() > 0:
                try:
                    error_text = page.locator(selector).first.inner_text()
                    print(f"[!] Login error: {error_text}")
                except:
                    pass
                return False
        
        # If still on login page, login might have failed
        print("[!] Still on login page - login may have failed")
        print("[!] Waiting a bit longer in case of slow redirect...")
        time.sleep(3)
        
        # Check URL again
        if "login" not in page.url.lower():
            print("[+] Login successful after delay!")
            return True
        
        return False
        
    except Exception as e:
        print(f"[!] Error during login: {e}")
        import traceback
        traceback.print_exc()
        return False


def login_flexjobs(page: Page, email: str, password: str) -> bool:
    """
    Log in to FlexJobs and return True if successful.
    
    Args:
        page: Playwright page object
        email: Login email
        password: Login password
    
    Returns:
        True if login successful, False otherwise
    """
    try:
        print("[+] Navigating to FlexJobs login page...")
        page.goto("https://www.flexjobs.com/login", timeout=60000)
        
        # Wait for the login form to load
        print("[+] Waiting for login form...")
        page.wait_for_selector('input#email', timeout=15000)
        
        print("[+] Filling in email...")
        page.fill('input#email', email)
        
        print("[+] Filling in password...")
        page.fill('input#password', password)
        
        # Small delay
        time.sleep(1)
        
        print("[+] Clicking Log In button...")
        page.click('button#login-submit')
        
        # Wait for navigation
        print("[+] Waiting for login to complete...")
        time.sleep(5)  # Give time for login to process
        
        # Check login success
        current_url = page.url
        print(f"[+] Current URL after login: {current_url}")
        
        if "login" not in current_url.lower():
            print("[+] Login successful! Redirected from login page")
            return True
            
        # Check for errors
        error_selectors = [
            '.alert-danger', 
            '.error-message', 
            '[class*="error"]',
            '#error-message',
            'div[role="alert"]'
        ]
        
        for selector in error_selectors:
            if page.locator(selector).count() > 0:
                try:
                    error_text = page.locator(selector).first.inner_text().strip()
                    if error_text:
                        print(f"[!] Login failed with message: {error_text}")
                        return False
                except:
                    pass
        
        # Check if we are still on the exact same page
        print("[!] Still on login page without clear error.")
        return False
        
    except Exception as e:
        print(f"[!] Error during FlexJobs login: {e}")
        return False


def get_authenticated_browser_context(
    playwright,
    email: str,
    password: str,
    cookie_file: Path,
    login_func,
    headless: bool = True,
    test_url: str = "https://remote.co/remote-jobs/"
) -> tuple[Browser, BrowserContext]:
    """
    Get an authenticated browser context with session persistence.
    
    Args:
        playwright: Playwright instance
        email: Login email
        password: Login password
        cookie_file: Path to cookie storage file
        login_func: Function to perform login (takes page, email, password)
        headless: Whether to run browser in headless mode
        test_url: URL to visit to test if session is valid
    
    Returns:
        Tuple of (browser, context)
    """
    # Launch browser with HTTP2 disabled and other flags to avoid detection
    browser = playwright.chromium.launch(
        headless=headless,
        args=[
            '--disable-http2',
            '--no-sandbox',
            '--disable-setuid-sandbox',
            '--disable-blink-features=AutomationControlled'
        ]
    )
    # Enable larger viewport for better visibility
    context = browser.new_context(
        viewport={'width': 1366, 'height': 768},
        user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    )
    
    # Try to load existing cookies
    cookies_loaded = load_cookies(context, cookie_file)
    
    # Create a page to test/perform login
    page = context.new_page()
    
    # Add stealth scripts to avoid detection
    page.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined
        });
    """)
    
    if cookies_loaded:
        # Test if cookies are still valid
        print(f"[+] Testing existing session on {test_url}...")
        try:
            # Navigate to a protected page to test session
            page.goto(test_url, timeout=30000)
            time.sleep(2) # Wait for load
            
            # Check if we're logged in
            # FlexJobs specific: "Log Out" or "My Dashboard"
            # Remote.co specific: "Logout"
            if page.locator('a:has-text("Logout"), a:has-text("Log Out"), a:has-text("Sign Out")').count() > 0:
                print("[+] Existing session is valid!")
                page.close()
                return browser, context
            elif "login" in page.url.lower():
                 print("[!] Redirected to login page - session expired.")
            elif "members" in page.url.lower():
                 print("[+] detailed URL contains 'members' - session is valid!")
                 page.close()
                 return browser, context
            else:
                 # Check for dashboard elements
                 if page.locator('.dashboard, .my-account, #dashboard').count() > 0:
                      print("[+] Dashboard found - session is valid!")
                      page.close()
                      return browser, context
                      
                 print("[!] Session expired or invalid (logout/dashboard not found), logging in again...")
        except Exception as e:
            print(f"[!] Error testing session: {e}")
            print("[!] Logging in again...")
    
    # Need to login
    print("[+] Performing login...")
    if login_func(page, email, password):
        # Save cookies immediately after successful login
        save_cookies(context, cookie_file)
        print("[+] Session cookies saved!")
        page.close()
        return browser, context
    else:
        # Save cookies anyway if we are redirected to a logged-in page
        if "login" not in page.url.lower():
             save_cookies(context, cookie_file)
             print("[+] Session cookies saved (partial login success)!")
             page.close()
             return browser, context
             
        page.close()
        browser.close()
        raise Exception("Login failed")
