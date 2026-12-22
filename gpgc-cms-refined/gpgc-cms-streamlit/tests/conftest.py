import os, sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cms import db as database, auth, sample  # noqa: E402

PW = "Sample-Pass-2027!"

@pytest.fixture
def env(tmp_path, monkeypatch):
    for k in ("GROQ_API_KEY", "DATABASE_URL"):
        monkeypatch.delenv(k, raising=False)
    pg = os.environ.get("TEST_PG_URL")
    if pg:  # start every test from an empty PostgreSQL schema
        from sqlalchemy import create_engine, text
        e = create_engine(database.normalise_url(pg))
        with e.begin() as c:
            c.execute(text("DROP SCHEMA public CASCADE")); c.execute(text("CREATE SCHEMA public"))
        e.dispose()
    database.init_db(pg or f"sqlite:///{tmp_path}/t.db")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_USERNAME", "root.admin")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", PW)
    with database.session_scope() as s:
        auth.bootstrap_admin(s)
    with database.session_scope() as s:
        sample.load(s, 1, PW)
    return database

@pytest.fixture
def db(env):
    s = env.new_session()
    yield s
    s.rollback(); s.close(); env.engine().dispose()
