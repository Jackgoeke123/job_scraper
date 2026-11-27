"""Runtime configuration and on-disk paths."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

DB_PATH = DATA_DIR / "jobs.db"
PROFILE_PATH = DATA_DIR / "profile.json"

# Default resume used to build the match profile. Override from the UI.
DEFAULT_RESUME = Path.home() / "Desktop" / "Jonathan Goeke RESUME.docx"

# Scrape tuning.
REQUEST_TIMEOUT = 25.0
MAX_CONCURRENCY = 8
USER_AGENT = "job_scraper/1.0 (personal job search tool)"
