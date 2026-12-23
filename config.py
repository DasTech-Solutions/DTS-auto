
from pathlib import Path

APP_NAME = "DTS Web Automation"
VERSION = "1.0.0"

BASE_DIR = Path(__file__).resolve().parent

# Website configuration
WEBSITE_URL = "https://www.doctorcontact.in"
LOGIN_URL = "https://www.doctorcontact.in/en/login"
REGISTER_URL = LOGIN_URL

BROWSER = "chrome"
HEADLESS = False

# File locations
IMPORT_DIR = BASE_DIR / "data" / "imports"
DATABASE_DIR = BASE_DIR / "data" / "database"
REPORT_DIR = BASE_DIR / "reports"
LOG_DIR = BASE_DIR / "logs"

for folder in [
    IMPORT_DIR,
    DATABASE_DIR,
    REPORT_DIR,
    LOG_DIR
]:
    folder.mkdir(parents=True, exist_ok=True)
