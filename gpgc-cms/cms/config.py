import os
from datetime import datetime
from zoneinfo import ZoneInfo


def _database_url():
    url = os.getenv("DATABASE_URL", "sqlite:///gpgc_cms.db")
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


DATABASE_URL = _database_url()
SECRET_KEY = os.getenv("SECRET_KEY", "")
# Cookies are HTTPS-only on a live (non-SQLite) deployment.
SECURE_COOKIES = not DATABASE_URL.startswith("sqlite")
# Demo sign-in only works with a local SQLite file, never with the live database.
DEMO_MODE = os.getenv("DEMO_MODE") == "1" and DATABASE_URL.startswith("sqlite")
TIMEZONE = ZoneInfo(os.getenv("APP_TIMEZONE", "Asia/Karachi"))


def today():
    return datetime.now(TIMEZONE).date()
