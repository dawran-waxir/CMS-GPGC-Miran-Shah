"""Database connection, safe schema upgrade and transaction helper."""
import os
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from .models import Base

_engine = None
_Session = None

def get_setting(key, default=None):
    try:
        import streamlit as st
        return st.secrets.get(key, os.getenv(key, default))
    except Exception:
        return os.getenv(key, default)

def normalise_url(url):
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url

def init_db(url=None):
    """Create the engine once, then create missing tables and columns."""
    global _engine, _Session
    url = normalise_url(url or get_setting("DATABASE_URL", "sqlite:///gpgc_cms.db"))
    kwargs = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 15}
    _engine = create_engine(url, **kwargs)
    _Session = sessionmaker(bind=_engine, expire_on_commit=False)
    upgrade_schema(_engine)
    return _engine

def upgrade_schema(engine):
    """Additive, repeatable upgrade: never drops or rewrites existing data."""
    Base.metadata.create_all(engine)
    insp = inspect(engine)
    quote = engine.dialect.identifier_preparer.quote
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            existing = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name in existing:
                    continue
                ddl = f"ALTER TABLE {quote(table.name)} ADD COLUMN {quote(col.name)} {col.type.compile(engine.dialect)}"
                default = col.default.arg if col.default is not None and col.default.is_scalar else None
                if isinstance(default, bool):
                    ddl += f" DEFAULT {'TRUE' if default else 'FALSE'}"
                elif isinstance(default, (int, float)):
                    ddl += f" DEFAULT {default}"
                elif isinstance(default, str):
                    ddl += " DEFAULT '" + default.replace("'", "''") + "'"
                conn.execute(text(ddl))

def new_session():
    return _Session()

def engine():
    return _engine

@contextmanager
def session_scope():
    db = _Session()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

def local(dt):
    """Stored times are UTC; show Pakistan time (UTC+5)."""
    return (dt + timedelta(hours=5)).strftime("%d %b %Y %H:%M") if dt else ""

def today():
    return (now() + timedelta(hours=5)).date()
