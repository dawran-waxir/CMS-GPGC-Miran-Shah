"""GPGC Miran Shah Smart Campus Management System (Streamlit)."""
import time

import streamlit as st
from sqlalchemy import select, func

from cms import auth, services as sv
from cms.db import init_db, session_scope
from cms.models import User
from cms.permissions import Denied, ROLE_LABELS, permissions_for, student_ids, course_ids
from cms.ui import people, academics, operations, system
from cms.ui.common import apply_style, header, hero, logo, query, act, show_flash

APP_NAME = "GPGC Miran Shah College Management System"
IDLE_MINUTES = 30

st.set_page_config(page_title=APP_NAME, page_icon="🎓", layout="wide", initial_sidebar_state="auto")
apply_style()

@st.cache_resource
def start():
    init_db()
    with session_scope() as db:
        auth.bootstrap_admin(db)
        sv.migrate_legacy_parent_links(db)
        sv.ensure_copies(db)
    return True

start()

def current_user():
    uid = st.session_state.get("user_id")
    if not uid:
        return None
    if time.time() - st.session_state.get("last_seen", 0) > IDLE_MINUTES * 60:
        st.session_state.clear()
        st.session_state.notice = "You were signed out after 30 minutes without activity."
        return None
    with session_scope() as db:
        u = db.get(User, uid)
        if not u or not u.active or (u.session_version or 1) != st.session_state.get("session_version"):
            st.session_state.clear()
            return None
        st.session_state.last_seen = time.time()
        return {"id": u.id, "full_name": u.full_name, "role": u.role, "department": u.department,
                "must_change": u.must_change_password, "mfa": u.mfa_enabled, "perms": permissions_for(db, u.role)}

def login_screen():
    hero(APP_NAME, "Government Post Graduate College Miran Shah · North Waziristan", "80px")
    left, right = st.columns([1.1, 1])
    with left:
        st.subheader("Academic Management Portal")
        st.write("Student records, courses, attendance, results, fees, library, hostel and college notices.")
        st.info("Sign in using credentials issued by the college administration.")
        if "notice" in st.session_state:
            st.warning(st.session_state.pop("notice"))
    with right:
        show_flash()
        with st.form("login_form"):
            st.subheader("Account Sign In")
            username = st.text_input("Username", autocomplete="username")
            password = st.text_input("Password", type="password", autocomplete="current-password")
            code = st.text_input("Authenticator code (only if you turned it on)", max_chars=6)
            ok = st.form_submit_button("Sign In to Portal", type="primary", width="stretch")
        if ok:
            with session_scope() as db:
                user, message = auth.login(db, username, password, code)
            if user:
                st.session_state.clear()
                st.session_state.update(user_id=user.id, session_version=user.session_version or 1, last_seen=time.time())
                st.rerun()
            st.error(message)
        with st.expander("I have a password reset code"):
            with st.form("reset", clear_on_submit=True):
                username = st.text_input("Username", key="reset_user")
                token = st.text_input("Reset code from the administrator")
                new = st.text_input("New password (12+ characters)", type="password")
                ok = st.form_submit_button("Set new password")
            if ok:
                act(auth.redeem_reset_token, username, token, new, success="Password set. You can sign in now.")

def overview(me):
    header("Overview", f"Welcome, {me['full_name']}")
    def stats(db):
        u = db.get(User, me["id"])
        role, items = me["role"], []
        if role in ("super_admin", "second_admin"):
            items = [("Students", len(student_ids(db, u))), ("Courses", len(course_ids(db, u))),
                     ("Active accounts", db.scalar(select(func.count()).select_from(User).where(User.active == True)))]  # noqa: E712
        elif role in ("teacher", "hod"):
            items = [("My courses" if role == "teacher" else "Department courses", len(course_ids(db, u))), ("Students", len(student_ids(db, u)))]
        if role in ("teacher", "hod", "super_admin", "second_admin"):
            waiting = {"hod": "submitted", "super_admin": "recommended", "second_admin": "recommended", "teacher": "draft"}[role]
            if "results.view" in me["perms"]:
                items.append(("Draft exams" if role == "teacher" else "Results awaiting you", len(sv.list_exams(db, u.id, [waiting]))))
        if role in ("student", "parent"):
            att = sv.attendance_summary(db, u.id) if "attendance.view" in me["perms"] else []
            pcts = [r["Attendance %"] for r in att if r["Attendance %"] is not None]
            items = [("Average attendance", f"{sum(pcts) / len(pcts):.0f}%" if pcts else "—")]
            if "fees.view" in me["perms"]:
                items.append(("Fee balance (PKR)", f"{sum(sv.fee_balance(f) for f, _ in sv.list_fees(db, u.id)):,.0f}"))
            if "library.view" in me["perms"]:
                items.append(("Books on loan", len(sv.list_loans(db, u.id, open_only=True))))
        if role == "librarian":
            loans = sv.list_loans(db, u.id, open_only=True)
            items = [("Books out", len(loans)), ("Overdue", sum(1 for l, *_ in loans if l.due_on < sv.today()))]
        if role == "hostel_warden":
            rooms = db.scalars(select(sv.HostelRoom)).all()
            items = [("Beds occupied", sum(r.occupied for r in rooms)), ("Beds vacant", sum(r.capacity - r.occupied for r in rooms))]
        return items
    items = query(stats)
    if items:
        for col, (label, value) in zip(st.columns(len(items)), items):
            col.metric(label, value)
    if "announce.view" in me["perms"]:
        st.markdown("#### Notices")
        operations.notices(me)

# label -> (permission needed, page)
PAGES = {
    "Overview": (None, overview),
    "Students": ("students.view", people.students_page),
    "Parent Links": ("parents.link", people.parents_page),
    "Courses": ("courses.view", academics.courses_page),
    "Attendance": ("attendance.view", academics.attendance_page),
    "Results": ("results.view", academics.results_page),
    "Fees": ("fees.view", operations.fees_page),
    "Library": ("library.view", operations.library_page),
    "Hostel": (("hostel.view", "hostel.manage"), operations.hostel_page),
    "Announcements": ("announce.view", operations.announcements_page),
    "Reports": ("reports.view", operations.reports_page),
    "AI Assistant": ("ai.use", operations.assistant_page),
    "Structure": ("structure.manage", people.structure_page),
    "Staff": ("staff.manage", people.staff_page),
    "User Management": ("users.manage", people.users_page),
    "Permissions": ("roles.manage", people.permissions_page),
    "Audit Log": ("audit.view", operations.audit_page),
    "System": ("system.manage", system.system_page),
    "My Account": (None, people.account_page),
}

def allowed_pages(me):
    return [name for name, (perm, _) in PAGES.items()
            if perm is None or any(p in me["perms"] for p in ((perm,) if isinstance(perm, str) else perm))]

def main():
    me = current_user()
    if not me:
        login_screen()
        return
    with st.sidebar:
        st.markdown(f'<div style="text-align:center">{logo("85px")}</div>', unsafe_allow_html=True)
        st.subheader(me["full_name"].replace("<", "").replace("[", "("))
        st.caption(f"{ROLE_LABELS[me['role']]}" + (f" · {me['department']}" if me["department"] else ""))
        st.divider()
        if st.button("Sign Out", width="stretch"):
            with session_scope() as db:
                sv.audit(db, me["id"], "logout", "User logged out")
            st.session_state.clear(); st.rerun()
        st.caption("GPGC Miran Shah · North Waziristan")
    hero("Government Post Graduate College Miran Shah", f"North Waziristan · {ROLE_LABELS[me['role']]} workspace")
    show_flash()
    if me["must_change"]:
        st.warning("Choose your own password before you continue.")
        people.change_password_form(me)
        return
    pages = allowed_pages(me)
    choice = st.pills("Portal navigation", pages, default="Overview", key="nav", label_visibility="collapsed") or "Overview"
    st.divider()
    try:
        PAGES[choice if choice in pages else "Overview"][1](me)
    except Denied as e:
        st.error(str(e))

main()
