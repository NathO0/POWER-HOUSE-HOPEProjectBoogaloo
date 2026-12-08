"""Helpers shared by the list screens (customers, products, and later HR and sales)."""
import datetime
import re

from app.db import get_connection

# Deleted records (guide 3.3). Admins and Superadmins read the base table, so deleted
# rows appear under the Active / Inactive / All tabs with their Status and Stamp.
# Everyone else reads the *_active view and never sees a deleted row, its is_deleted
# flag or its stamp.
SEE_DELETED_ROLES = ("admin", "superadmin")
STATUSES = ("active", "inactive", "all")
ADMIN_DEFAULT_STATUS = "all"

# Which rows each tab keeps. Only these fixed pieces are ever put into the SQL text.
STATUS_CONDITIONS = {
    "active": "NOT is_deleted",
    "inactive": "is_deleted",
    "all": "TRUE",
}

# Today in the Philippines, worked out by the database: the same rule as price_as_of()
TODAY_SQL = "(now() AT TIME ZONE 'Asia/Manila')::date"

# Dates typed in the forms: YYYY-MM-DD, between these two (S2-DEV-07, shared since S3-DEV-04)
MIN_DATE = datetime.date(1900, 1, 1)
MAX_DATE = datetime.date(2100, 12, 31)
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")

# Tabs, line breaks and other control characters are refused in typed text
CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")

STAMP_RE = re.compile(r"^(ADD|EDIT|DELETE|RESTORE) (.+) (\d{4}-\d{2}-\d{2} \d{1,2}:\d{2} [AP]M)$")


def like_pattern(term):
    """A pattern for  LIKE ... ESCAPE '!'  that finds the term anywhere in a value.

    The characters % _ and ! in the term are taken literally, so searching for
    "50%" does not match everything.
    """
    escaped = term.replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return f"%{escaped}%"


def split_stamp(stamp):
    """Split a stamp such as  DELETE ana@hope.com 2026-12-08 10:48 AM  into its
    action, who and when, so the screen can show it on short lines. Returns None
    for anything shaped differently, and the screen then shows the stamp as it is."""
    match = STAMP_RE.match(stamp or "")
    if match is None:
        return None
    action, by, at = match.groups()
    return {"action": action, "by": by, "at": at}


def list_status(user_role, requested):
    """The tab a list shows: (status, default_status, see_deleted).

    Roles that cannot see deleted records always get "active", whatever the
    address asks for. An unknown value falls back to the role's default tab.
    """
    see_deleted = user_role in SEE_DELETED_ROLES
    default_status = ADMIN_DEFAULT_STATUS if see_deleted else "active"
    status = requested or default_status
    if not see_deleted or status not in STATUSES:
        status = default_status
    return status, default_status, see_deleted


def page_bounds(total, page, page_size):
    """(pages, page): the number of pages, and the page number kept inside 1..pages."""
    pages = max(1, -(-total // page_size))
    return pages, min(max(page, 1), pages)


def clean_text(raw, label, limit):
    """Check one required text box. Returns (value, None) with the value trimmed,
    or (None, message) when it is missing, too long or holds control characters."""
    value = raw.strip() if isinstance(raw, str) else ""
    if not value:
        return None, f"{label} is required."
    if CONTROL_CHARS.search(value):
        return None, f"{label} contains characters that are not allowed."
    if len(value) > limit:
        return None, f"{label} must be {limit} characters or fewer."
    return value, None


def today():
    """Today's date in the Philippines, as the database sees it."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(f"SELECT {TODAY_SQL}")
            return cur.fetchone()[0]
    finally:
        conn.close()


def parse_date(raw):
    """A date from YYYY-MM-DD text, or None if it is not a real date in range."""
    if not isinstance(raw, str) or not DATE_RE.fullmatch(raw.strip()):
        return None
    try:
        value = datetime.date.fromisoformat(raw.strip())
    except ValueError:
        return None
    return value if MIN_DATE <= value <= MAX_DATE else None
