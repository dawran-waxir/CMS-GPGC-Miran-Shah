"""Render every page for every role with Streamlit's test runner."""
import os, time
import pytest
from sqlalchemy import select
from streamlit.testing.v1 import AppTest

from cms.models import User
from cms.permissions import ROLES

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")

def signed_in(env, username):
    with env.session_scope() as db:
        u = db.scalar(select(User).where(User.username == username))
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["user_id"] = u.id
    at.session_state["session_version"] = u.session_version
    at.session_state["last_seen"] = time.time()
    return at

def clean(at, where):
    assert not at.exception, f"{where}: {[e.value for e in at.exception]}"
    assert not at.error or where.endswith("System"), f"{where}: {[e.value for e in at.error]}"

@pytest.mark.parametrize("role", ROLES)
def test_every_page_renders(env, role, monkeypatch):
    import streamlit as st
    monkeypatch.setenv("DATABASE_URL", str(env.engine().url))
    st.cache_resource.clear()
    at = signed_in(env, "root.admin" if role == "super_admin" else f"demo.{role}").run()
    clean(at, f"{role}/start")
    pages = list(at.button_group[0].options)
    for i, option in enumerate(pages):
        name = getattr(option, "content", option)
        at.session_state["nav"] = name
        at.run()
        clean(at, f"{role}/{name}")
