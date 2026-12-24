from flask import g
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from . import config
from .models import Base

_options = {"pool_pre_ping": True}
if config.DATABASE_URL.startswith("sqlite"):
    _options["connect_args"] = {"check_same_thread": False}
engine = create_engine(config.DATABASE_URL, **_options)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def init_db():
    # Creates missing tables only. Existing tables and rows are left as they are.
    Base.metadata.create_all(engine)


def session():
    """One database session per web request."""
    if "db" not in g:
        g.db = SessionLocal()
    return g.db


def close_session(_error=None):
    database = g.pop("db", None)
    if database is not None:
        database.close()
