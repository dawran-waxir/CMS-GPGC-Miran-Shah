import streamlit as st

from .. import services as sv, backup, sample
from ..db import engine, get_setting, today
from .common import header, query, act

LABELS = {"attendance_threshold": "Attendance alert below (%)", "attendance_back_days": "Days a teacher may back-date attendance",
          "pass_percent": "Pass mark (%)", "loan_days": "Library loan period (days)", "fine_per_day": "Library fine per day (PKR)",
          "max_loans": "Books per borrower"}

def system_page(me):
    header("System", "College rules, backup and health")
    st.warning("These defaults are placeholders. Confirm each with the college before a pilot.")
    with st.form("settings"):
        values = {k: st.number_input(label, 0.0, value=query(sv.setting, k), step=1.0) for k, label in LABELS.items()}
        ok = st.form_submit_button("Save settings", type="primary")
    if ok:
        act(sv.save_settings, me["id"], values)
    st.markdown("#### Health")
    kind = engine().dialect.name
    st.write(f"Database: **{kind}** — connected.")
    if kind == "sqlite":
        st.error("SQLite on Streamlit Cloud is erased when the app restarts. Set DATABASE_URL to a managed PostgreSQL database.")
    st.markdown("#### Backup")
    st.caption("The file holds personal data and password hashes. Store it securely and never upload it to GitHub. "
               "To restore, run `python -m cms.backup restore FILE` against an empty database.")
    if st.button("Prepare backup"):
        data = act(backup.export_backup, me["id"], rerun=False)
        if data:
            st.download_button("Download backup", data, f"gpgc_backup_{today()}.json", "application/json")
    if str(get_setting("ENABLE_SAMPLE_DATA", "")).lower() == "true":
        st.markdown("#### Demonstration data")
        pw = st.text_input("Password for the demo accounts (12+ characters)", type="password")
        if st.button("Load sample data"):
            act(sample.load, me["id"], pw, success="Sample data loaded. Demo users start with 'demo.'")
