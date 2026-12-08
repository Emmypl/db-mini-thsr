import re
from datetime import date

from app.core.errors import invalid

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def parse_date(value, name: str = "date") -> date:
    # check the shape first: strptime would also accept "2026-1-5"
    if not isinstance(value, str) or not _DATE_RE.match(value):
        raise invalid(f"{name} must be YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise invalid(f"{name} is not a valid calendar date") from None


def check_time(value, name: str) -> str:
    if not isinstance(value, str) or not _TIME_RE.match(value):
        raise invalid(f"{name} must be HH:MM")
    return value


def require_str(value, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise invalid(f"{name} is required")
    return value.strip()
