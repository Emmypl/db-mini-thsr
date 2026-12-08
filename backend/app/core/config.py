import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BACKEND_DIR.parent
SCHEMA_FILE = ROOT_DIR / "schema" / "schema.sql"
DATA_DIR = ROOT_DIR / "data"

# .env is now OPTIONAL: every setting has a default
load_dotenv(ROOT_DIR / ".env")

DEBUG = os.environ.get("DEBUG", "false").lower() == "true"
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()

DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))
DB_NAME = os.environ.get("DB_NAME", "mini_thsr")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "postgres")

# Fixed by the assignment (appendix A)
SERVICE_START = date(2026, 12, 1)
SERVICE_END = date(2027, 1, 31)
ROWS_PER_CAR = 4
SEAT_LETTERS = ["A", "B", "C", "D", "E"]
