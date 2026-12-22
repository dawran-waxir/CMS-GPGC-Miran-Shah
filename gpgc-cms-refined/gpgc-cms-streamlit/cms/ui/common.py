import base64, os
from functools import lru_cache
from html import escape

import pandas as pd
import streamlit as st

from ..db import session_scope
from ..permissions import Denied, Invalid, audit

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

@lru_cache
def _logo_b64():
    with open(os.path.join(ROOT, "logo.jpg"), "rb") as f:
        return base64.b64encode(f.read()).decode()

def logo(width):
    return (f'<img alt="GPGC Miran Shah logo" src="data:image/jpeg;base64,{_logo_b64()}" style="width:{width};height:auto;border-radius:50%;'
            'border:2px solid #d4af37;box-shadow:0 4px 12px rgba(0,0,0,.22);vertical-align:middle;">')

def apply_style():
    with open(os.path.join(ROOT, "cms", "ui", "style.css"), encoding="utf-8") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

def header(title, subtitle=""):
    st.markdown(f'<div class="section-header"><div>{logo("55px")}</div><div><h2>{escape(title)}</h2>'
                f'<p style="margin:0;color:#64748b;font-weight:500">{escape(subtitle)}</p></div></div>', unsafe_allow_html=True)

def hero(title, subtitle, width="72px"):
    st.markdown(f'<div class="hero-card"><div>{logo(width)}</div><div><h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div></div>',
                unsafe_allow_html=True)

def query(fn, *args, **kw):
    """Run a read service in its own transaction."""
    with session_scope() as db:
        return fn(db, *args, **kw)

def act(fn, *args, success="Saved.", rerun=True, **kw):
    """Run a write service. Errors are shown; refused attempts are audited."""
    try:
        with session_scope() as db:
            result = fn(db, *args, **kw)
    except Denied as e:
        with session_scope() as db:
            audit(db, st.session_state.get("user_id"), "permission_denied", f"{fn.__name__}: {e}", outcome="denied")
        st.error(str(e)); return None
    except (Invalid, ValueError) as e:
        st.error(str(e)); return None
    except Exception:
        import logging
        logging.exception("action failed: %s", fn.__name__)
        st.error("Something went wrong and nothing was saved. Please try again."); return None
    if rerun:
        st.session_state.flash = success
        st.rerun()
    return result if result is not None else True

def show_flash():
    msg = st.session_state.pop("flash", None)
    if msg:
        st.success(msg)

def table(rows, empty="No records found."):
    if rows:
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    else:
        st.info(empty)

def pick(label, items, fmt, key=None, box=st):
    """Selectbox over objects; returns the chosen id (or None)."""
    mapping = {i.id: fmt(i) for i in items}
    return box.selectbox(label, list(mapping), format_func=mapping.get, key=key)
