"""Use an explicitly selected browser, a system browser, or Playwright Chromium."""
import os
import shutil
from pathlib import Path


def launch_browser(playwright):
    executable = (
        os.environ.get('PERSIAN_BOOK_CHROME')
        or shutil.which('google-chrome')
        or shutil.which('chromium')
        or shutil.which('chromium-browser')
    )
    if not executable and Path('/opt/google/chrome/chrome').is_file():
        executable = '/opt/google/chrome/chrome'
    return playwright.chromium.launch(
        executable_path=executable,
        headless=True,
        args=['--no-sandbox', '--disable-dev-shm-usage', '--disable-breakpad'],
    )
