import os
import base64
from datetime import date, datetime
import streamlit as st
import pandas as pd
from sqlalchemy import create_engine, String, Integer, Boolean, Date, DateTime, ForeignKey, Text, Float, select, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError

APP_NAME = "GPGC Miran Shah College Management System"
ROLES = ["super_admin", "second_admin", "teacher", "student", "parent", "librarian", "employee", "hod", "hostel_warden"]
ROLE_LABELS = {
    "super_admin": "Super Admin", "second_admin": "Second Admin", "teacher": "Teacher",
    "student": "Student", "parent": "Parent", "librarian": "Librarian",
    "employee": "Employee", "hod": "Head of Department", "hostel_warden": "Hostel Warden"
}
ph = PasswordHasher()

GITHUB_LOGO_URL = "https://raw.githubusercontent.com/dawran-waxir/CMS-GPGC-Miran-Shah/main/gpgc-cms-streamlit-github/gpgc-cms-streamlit/logo.jpg"

st.set_page_config(page_title=APP_NAME, page_icon="🎓", layout="wide", initial_sidebar_state="expanded")

def get_logo_html(width="65px"):
    for local_file in ["logo.jpg", "logo.png"]:
        if os.path.exists(local_file):
            try:
                with open(local_file, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode()
                ext = "jpeg" if local_file.endswith(".jpg") else "png"
                return f'<img src="data:image/{ext};base64,{b64}" style="width:{width}; height:auto; border-radius:50%; display:inline-block; vertical-align:middle;">'
            except Exception:
                pass
    return f'<img src="{GITHUB_LOGO_URL}" style="width:{width}; height:auto; border-radius:50%; display:inline-block; vertical-align:middle;">'

# UI styling
# Always use the light theme, even when the visitor's device is in dark mode.
theme_changed = False
for option, value in {
    "theme.base": "light", "theme.primaryColor": "#0f5c45", "theme.backgroundColor": "#f2f4f3",
    "theme.secondaryBackgroundColor": "#ffffff", "theme.textColor": "#16211d",
}.items():
    if st.get_option(option) != value:
        st._config.set_option(option, value)
        theme_changed = True
if theme_changed:
    st.rerun()  # reload once so the first visitor also gets the light theme

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');

:root {
    --green-900:#0e3a2d; --green-700:#0f5c45; --bg:#f2f4f3; --card:#ffffff;
    --line:#dde3e1; --ink:#16211d; --muted:#56655f; --amber:#8a4b00; --amber-bg:#fff3e4;
}
html, body, .stApp, .stApp input, .stApp textarea, .stApp button, .stApp p, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4, [data-testid="stSidebar"] small, [data-testid="stSidebar"] b {
    font-family: 'IBM Plex Sans', -apple-system, 'Segoe UI', Roboto, sans-serif !important;
}
.stApp { background: var(--bg); color: var(--ink); }
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding: 3rem 2.2rem 3.5rem; max-width: 1320px; }

/* Sidebar */
[data-testid="stSidebar"] { background: var(--green-900); }
[data-testid="stSidebar"] p, [data-testid="stSidebar"] h3, [data-testid="stSidebar"] span { color: #ffffff; }
[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,.18); }
.brand { display:flex; align-items:center; gap:.75rem; margin-bottom:1rem; }
.brand b { display:block; font-size:1.1rem; color:#fff; }
.brand small, .who small { display:block; color:#b7ccc4; font-size:.85rem; }
.who b { color:#fff; }

/* Sidebar navigation (radio shown as a menu) */
[data-testid="stSidebar"] [data-testid="stRadio"], [data-testid="stSidebar"] [data-testid="stRadio"] > div,
[data-testid="stSidebar"] div[role="radiogroup"] > div, [data-testid="stSidebar"] [data-testid="stElementContainer"]:has([data-testid="stRadio"]) { width:100% !important; }
[data-testid="stSidebar"] div[role="radiogroup"] { gap:.25rem; width:100%; }
[data-testid="stSidebar"] div[role="radiogroup"] label {
    width:100%; margin:0; padding:.6rem .8rem; border-radius:8px; cursor:pointer;
}
[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child:not(:only-child),
[data-testid="stSidebar"] label[data-testid="stRadioOption"] > div > div:first-child:not([data-testid="stMarkdownContainer"]) { display:none; }
[data-testid="stSidebar"] div[role="radiogroup"] label:hover { background: rgba(255,255,255,.10); }
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) { background:#ffffff; }
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p { color: var(--green-900); font-weight:700; }
[data-testid="stSidebar"] button { background:transparent !important; border:1px solid rgba(255,255,255,.45) !important; }
[data-testid="stSidebar"] button:hover { background:rgba(255,255,255,.12) !important; }

/* Page heading */
.page-head { margin-bottom:1.3rem; }
.page-head h2 { margin:0; padding:0; font-size:2rem; font-weight:700; color:var(--ink); }
.page-head p { margin:.25rem 0 0; color:var(--muted); }

/* Cards */
div[data-testid="stMetric"], div[data-testid="stForm"], div[data-testid="stExpander"] details {
    background: var(--card); border:1px solid var(--line); border-radius:12px;
}
div[data-testid="stMetric"] { padding:18px 20px; }
div[data-testid="stMetric"] label p { color: var(--muted); }
div[data-testid="stMetricValue"] { font-weight:700; color:var(--ink); }
div[data-testid="stForm"] { padding:1.3rem 1.4rem; }
div[data-testid="stExpander"] div[data-testid="stForm"] { border:0; padding:0; }
div[data-testid="stDataFrame"] { background:var(--card); border-radius:12px; }

/* Buttons */
.stButton button, .stFormSubmitButton button { border-radius:8px; font-weight:600; min-height:2.8rem; }
button[kind="primary"], button[kind="primaryFormSubmit"] {
    background:var(--green-700) !important; border:1px solid var(--green-700) !important; color:#fff !important;
}
button[kind="primary"] p, button[kind="primaryFormSubmit"] p { color:#fff !important; }
button[kind="primary"]:hover, button[kind="primaryFormSubmit"]:hover { background:var(--green-900) !important; }
.main button[kind="secondaryFormSubmit"], [data-testid="stMain"] button[kind="secondaryFormSubmit"] {
    background:#fff; color:var(--green-700); border:1px solid var(--green-700);
}

/* Sign-in screen */
.login-panel {
    background:var(--green-900); border-radius:16px; min-height:78vh; padding:3rem;
    display:flex; flex-direction:column; justify-content:flex-end;
}
.login-panel .eyebrow { color:#b7ccc4; font-weight:600; margin:1.5rem 0 .6rem; }
.login-panel h1 { color:#fff; font-size:2.8rem; line-height:1.15; padding:0; margin:0 0 1rem; }
.login-panel p.lead { color:#dbe7e2; font-size:1.1rem; margin:0; }

@media (max-width: 640px) {
    .block-container { padding: 3.5rem 1rem 2rem; }
    .login-panel { min-height:0; padding:1.6rem; }
    .login-panel h1 { font-size:1.8rem; }
}
</style>""", unsafe_allow_html=True)

class Base(DeclarativeBase): pass

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(160))
    email: Mapped[str] = mapped_column(String(180), default="")
    role: Mapped[str] = mapped_column(String(30), index=True)
    department: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Student(Base):
    __tablename__ = "students"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_no: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(160))
    program: Mapped[str] = mapped_column(String(120), default="")
    department: Mapped[str] = mapped_column(String(120), default="")
    academic_session: Mapped[str] = mapped_column(String(60), default="")
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    parent_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Active")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Course(Base):
    __tablename__ = "courses"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(180))
    department: Mapped[str] = mapped_column(String(120), default="")
    program: Mapped[str] = mapped_column(String(120), default="")
    teacher_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    term: Mapped[str] = mapped_column(String(60), default="")
    credits: Mapped[int] = mapped_column(Integer, default=3)

class Attendance(Base):
    __tablename__ = "attendance"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), index=True)
    attendance_date: Mapped[date] = mapped_column(Date, default=date.today)
    status: Mapped[str] = mapped_column(String(20), default="Present")
    recorded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Announcement(Base):
    __tablename__ = "announcements"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(180))
    body: Mapped[str] = mapped_column(Text)
    audience: Mapped[str] = mapped_column(String(40), default="Everyone")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    published: Mapped[bool] = mapped_column(Boolean, default=True)

class Book(Base):
    __tablename__ = "books"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    accession_no: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    author: Mapped[str] = mapped_column(String(160), default="")
    category: Mapped[str] = mapped_column(String(100), default="")
    total_copies: Mapped[int] = mapped_column(Integer, default=1)
    available_copies: Mapped[int] = mapped_column(Integer, default=1)

class HostelRoom(Base):
    __tablename__ = "hostel_rooms"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    hostel_name: Mapped[str] = mapped_column(String(120))
    room_no: Mapped[str] = mapped_column(String(40))
    capacity: Mapped[int] = mapped_column(Integer, default=1)
    occupied: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Available")

class FeeRecord(Base):
    __tablename__ = "fee_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    description: Mapped[str] = mapped_column(String(160))
    amount: Mapped[float] = mapped_column(Float, default=0)
    paid_amount: Mapped[float] = mapped_column(Float, default=0)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Unpaid")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(120))
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

def get_setting(key, default=None):
    try:
        return st.secrets.get(key, os.getenv(key, default))
    except Exception:
        return os.getenv(key, default)

@st.cache_resource
def database_resources():
    url = get_setting("DATABASE_URL", "sqlite:///gpgc_cms.db")
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://") and "+psycopg" not in url:
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    kwargs = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    engine = create_engine(url, **kwargs)
    Base.metadata.create_all(engine)
    return engine, sessionmaker(bind=engine, expire_on_commit=False)

engine, SessionLocal = database_resources()

def audit(db, user_id, action, details=""):
    db.add(AuditLog(user_id=user_id, action=action, details=details[:4000]))

def bootstrap_admin():
    username = get_setting("BOOTSTRAP_ADMIN_USERNAME")
    password = get_setting("BOOTSTRAP_ADMIN_PASSWORD")
    if not username or not password:
        return
    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.username == username.strip().lower()))
        if not existing:
            user = User(username=username.strip().lower(), full_name="System Super Administrator", email="", role="super_admin", department="Administration", password_hash=ph.hash(password), active=True)
            db.add(user); db.flush(); audit(db, user.id, "bootstrap_admin_created", "Initial administrator created from deployment secrets")
            db.commit()

bootstrap_admin()

def current_user():
    uid = st.session_state.get("user_id")
    if not uid: return None
    with SessionLocal() as db:
        user = db.get(User, uid)
        if not user or not user.active:
            st.session_state.clear(); return None
        return {"id": user.id, "username": user.username, "full_name": user.full_name, "role": user.role, "department": user.department, "email": user.email}

def login(username, password):
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == username.strip().lower()))
        if not user or not user.active:
            return False
        try:
            valid = ph.verify(user.password_hash, password)
        except (VerifyMismatchError, InvalidHashError):
            valid = False
        if not valid: return False
        if ph.check_needs_rehash(user.password_hash): user.password_hash = ph.hash(password)
        audit(db, user.id, "login", "Successful login")
        db.commit()
        st.session_state.user_id = user.id
        return True

def df_query(statement):
    with SessionLocal() as db:
        rows = db.execute(statement).all()
        if not rows: return pd.DataFrame()
        return pd.DataFrame([dict(r._mapping) for r in rows])

def metric_row(items):
    cols = st.columns(len(items))
    for col, (label, value) in zip(cols, items):
        col.metric(label, value)

def render_section_header(title, subtitle=""):
    sub_html = f"<p>{subtitle}</p>" if subtitle else ""
    st.markdown(f'<div class="page-head"><h2>{title}</h2>{sub_html}</div>', unsafe_allow_html=True)

def login_screen():
    logo_html = get_logo_html("80px")
    left, right = st.columns([1, 1], gap="large", vertical_alignment="center")
    with left:
        st.markdown(f'''
        <div class="login-panel">
            <div>{logo_html}</div>
            <p class="eyebrow">College Management System</p>
            <h1>Government Post Graduate College Miran Shah</h1>
            <p class="lead">Academic records, attendance, library, fees and hostel management in one place.</p>
        </div>
        ''', unsafe_allow_html=True)
    with right:
        _, middle, _ = st.columns([1, 5, 1])
        with middle:
            with st.form("login_form", clear_on_submit=False):
                st.subheader("Sign in")
                username = st.text_input("Username", autocomplete="username")
                password = st.text_input("Password", type="password", autocomplete="current-password")
                submit = st.form_submit_button("Sign in", type="primary", use_container_width=True)
            st.caption("Use the credentials issued by the college administration.")
            if submit:
                if login(username, password):
                    st.rerun()
                else:
                    st.error("Authentication failed. Check your username and password.")

def show_announcements(user, manage=False):
    can_manage = manage and user["role"] in ("super_admin", "second_admin", "hod")
    with SessionLocal() as db:
        stmt = select(Announcement).order_by(Announcement.created_at.desc()).limit(100)
        if not can_manage:
            stmt = select(Announcement).where(Announcement.published == True).order_by(Announcement.created_at.desc()).limit(30)
        all_rows = db.scalars(stmt).all()
        rows = [r for r in all_rows if r.audience.lower() in ("everyone", user["role"], ROLE_LABELS.get(user["role"], "").lower())]
        records = [{"id": r.id, "title": r.title, "body": r.body, "audience": r.audience,
                    "created_at": r.created_at, "published": r.published} for r in rows]
    if not records:
        st.info("No notices or announcements posted yet.")
        return
    for item in records:
        with st.expander(f"{'📌 ' if item['published'] else '📝 Draft · '}{item['title']} · {item['created_at']:%d %b %Y}"):
            st.write(item["body"])
            st.caption(f"Audience: {item['audience']} · Status: {'Published' if item['published'] else 'Draft'}")
            if can_manage:
                with st.form(f"edit_announcement_{item['id']}"):
                    new_title = st.text_input("Title", value=item["title"], key=f"ann_title_{item['id']}")
                    new_body = st.text_area("Details", value=item["body"], height=110, key=f"ann_body_{item['id']}")
                    audience_options = ["Everyone"] + ROLES
                    current_audience = item["audience"] if item["audience"] in audience_options else "Everyone"
                    new_audience = st.selectbox("Audience", audience_options,
                        index=audience_options.index(current_audience),
                        format_func=lambda r: "Everyone" if r == "Everyone" else ROLE_LABELS[r],
                        key=f"ann_audience_{item['id']}")
                    new_published = st.checkbox("Published", value=item["published"], key=f"ann_pub_{item['id']}")
                    c1, c2 = st.columns(2)
                    save = c1.form_submit_button("Save Changes", type="primary", use_container_width=True)
                    delete = c2.form_submit_button("Delete Notice", use_container_width=True)
                if save:
                    if not new_title.strip() or not new_body.strip():
                        st.error("Title and details are required.")
                    else:
                        with SessionLocal() as db:
                            row = db.get(Announcement, item["id"])
                            if row:
                                row.title = new_title.strip(); row.body = new_body.strip()
                                row.audience = new_audience; row.published = new_published
                                audit(db, user["id"], "announcement_updated", f"Announcement #{row.id}: {row.title}")
                                db.commit()
                        st.success("Announcement updated."); st.rerun()
                if delete:
                    with SessionLocal() as db:
                        row = db.get(Announcement, item["id"])
                        if row:
                            audit(db, user["id"], "announcement_deleted", f"Announcement #{row.id}: {row.title}")
                            db.delete(row); db.commit()
                    st.success("Announcement deleted."); st.rerun()

def admin_users(user):
    render_section_header("User & Role Management", "Create and manage system user credentials and role authorizations")
    with st.form("create_user_form"):
        a,b = st.columns(2)
        username = a.text_input("Username *").strip().lower()
        full_name = b.text_input("Full Name *").strip()
        email = a.text_input("Email Address").strip()
        role = b.selectbox("Role", ROLES, format_func=lambda r: ROLE_LABELS[r])
        department = a.text_input("Department / Unit", value="Administration").strip()
        password = b.text_input("Initial Password *", type="password", help="Minimum 12 characters.")
        create = st.form_submit_button("Create Account", type="primary")
    if create:
        if not username or not full_name or len(password) < 12:
            st.error("Username, full name, and minimum 12-character password are required.")
        elif role == "super_admin" and user["role"] != "super_admin":
            st.error("Only a Super Admin can create another Super Admin.")
        else:
            with SessionLocal() as db:
                if db.scalar(select(User).where(User.username == username)):
                    st.error("Username already exists.")
                else:
                    u = User(username=username, full_name=full_name, email=email, role=role, department=department, password_hash=ph.hash(password), active=True)
                    db.add(u); db.flush(); audit(db, user["id"], "user_created", f"Created {username} with role {role}"); db.commit()
                    st.success(f"Account for {full_name} ({ROLE_LABELS[role]}) created successfully.")
                    st.rerun()
    st.markdown("#### User Accounts Directory")
    statement = select(User.id, User.username, User.full_name, User.email, User.role, User.department, User.active, User.created_at).order_by(User.id.desc())
    if user["role"] != "super_admin": statement = statement.where(User.role != "super_admin")
    data = df_query(statement)
    if not data.empty:
        data["role"] = data["role"].map(ROLE_LABELS).fillna(data["role"])
        st.dataframe(data, use_container_width=True, hide_index=True)

def students_module(user):
    render_section_header("Student Directory", "Manage enrollment profiles and academic standing")
    if user["role"] in ("super_admin", "second_admin", "hod"):
        with st.expander("Register New Student Profile", expanded=False):
            with st.form("add_student"):
                c1,c2 = st.columns(2)
                student_no = c1.text_input("Student Roll No *").strip()
                name = c2.text_input("Full Name *").strip()
                program = c1.text_input("Program (e.g. BS Computer Science)").strip()
                department = c2.text_input("Department").strip()
                session = c1.text_input("Academic Session (e.g. 2026-2028)").strip()
                status = c2.selectbox("Status", ["Active", "On Leave", "Graduated", "Withdrawn"])
                save = st.form_submit_button("Save Student", type="primary")
            if save:
                if not student_no or not name: st.error("Roll number and student name required.")
                else:
                    with SessionLocal() as db:
                        if db.scalar(select(Student).where(Student.student_no == student_no)):
                            st.error("Roll number already exists.")
                        else:
                            db.add(Student(student_no=student_no, full_name=name, program=program, department=department, academic_session=session, status=status))
                            audit(db, user["id"], "student_created", f"Student {student_no}"); db.commit()
                            st.success("Student profile registered."); st.rerun()
    with SessionLocal() as db:
        q = select(Student)
        if user["role"] == "student": q = q.where(Student.user_id == user["id"])
        elif user["role"] == "parent": q = q.where(Student.parent_user_id == user["id"])
        elif user["role"] == "hod" and user["department"]: q = q.where(Student.department == user["department"])
        records = db.scalars(q.order_by(Student.full_name)).all()
        rows = [{"Roll No": x.student_no, "Name": x.full_name, "Program": x.program, "Department": x.department, "Session": x.academic_session, "Status": x.status} for x in records]
    if rows: st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else: st.info("No student records found.")

def courses_module(user):
    render_section_header("Courses & Teaching Assignments", "Academic curriculum and faculty course scheduling")
    if user["role"] in ("super_admin", "second_admin", "hod"):
        with st.expander("Create Course Entry"):
            with st.form("add_course"):
                a,b = st.columns(2)
                code = a.text_input("Course Code *").strip().upper()
                title = b.text_input("Course Title *").strip()
                dept = a.text_input("Department", value=user["department"] if user["role"] == "hod" else "").strip()
                program = b.text_input("Program").strip()
                term = a.text_input("Semester / Term").strip()
                credits = b.number_input("Credits", min_value=0, max_value=12, value=3)
                teacher_options = {}
                with SessionLocal() as db:
                    teachers = db.scalars(select(User).where(User.role == "teacher", User.active == True).order_by(User.full_name)).all()
                    teacher_options = {f"{t.full_name} ({t.username})": t.id for t in teachers}
                teacher_label = st.selectbox("Assigned Instructor", ["Unassigned"] + list(teacher_options))
                save = st.form_submit_button("Save Course", type="primary")
            if save:
                if not code or not title: st.error("Course code and title are required.")
                else:
                    with SessionLocal() as db:
                        if db.scalar(select(Course).where(Course.code == code)): st.error("Course code already exists.")
                        else:
                            db.add(Course(code=code, title=title, department=dept, program=program, term=term, credits=int(credits), teacher_user_id=teacher_options.get(teacher_label)))
                            audit(db, user["id"], "course_created", code); db.commit(); st.success("Course entry saved."); st.rerun()
    with SessionLocal() as db:
        q = select(Course, User.full_name).outerjoin(User, Course.teacher_user_id == User.id)
        if user["role"] == "teacher": q = q.where(Course.teacher_user_id == user["id"])
        rows = db.execute(q.order_by(Course.code)).all()
        data = [{"Code": c.code, "Title": c.title, "Department": c.department, "Program": c.program, "Term": c.term, "Credits": c.credits, "Instructor": teacher or "Unassigned"} for c,teacher in rows]
    if data: st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)

def attendance_module(user):
    render_section_header("Attendance Register", "Class attendance tracking and status logs")
    if user["role"] in ("teacher", "super_admin", "second_admin", "hod"):
        with SessionLocal() as db:
            cq = select(Course)
            if user["role"] == "teacher": cq = cq.where(Course.teacher_user_id == user["id"])
            courses = db.scalars(cq.order_by(Course.code)).all()
            students = db.scalars(select(Student).where(Student.status == "Active").order_by(Student.full_name)).all()
        if courses and students:
            course_map = {f"{c.code} — {c.title}": c.id for c in courses}
            student_map = {f"{s.student_no} — {s.full_name}": s.id for s in students}
            with st.form("attendance_form"):
                selected_course = st.selectbox("Course", list(course_map))
                selected_student = st.selectbox("Student", list(student_map))
                att_date = st.date_input("Date", value=date.today())
                status = st.selectbox("Status", ["Present", "Absent", "Late", "Excused"])
                save = st.form_submit_button("Record Attendance", type="primary")
            if save:
                with SessionLocal() as db:
                    db.add(Attendance(student_id=student_map[selected_student], course_id=course_map[selected_course], attendance_date=att_date, status=status, recorded_by=user["id"]))
                    audit(db, user["id"], "attendance_recorded", f"{selected_student}, {att_date}"); db.commit(); st.success("Attendance entry saved."); st.rerun()
    with SessionLocal() as db:
        q = select(Attendance.attendance_date, Student.student_no, Student.full_name, Course.code, Course.title, Attendance.status).join(Student, Attendance.student_id == Student.id).join(Course, Attendance.course_id == Course.id).order_by(Attendance.attendance_date.desc()).limit(300)
        rows = db.execute(q).all()
        data = [{"Date": d, "Roll No": no, "Student": name, "Course": code, "Title": title, "Status": status} for d,no,name,code,title,status in rows]
    if data:
        table = pd.DataFrame(data).style.apply(
            lambda row: ["background-color:#fff3e4; color:#8a4b00" if row["Status"] == "Absent" else ""] * len(row), axis=1)
        st.dataframe(table, use_container_width=True, hide_index=True)

def library_module(user):
    render_section_header("Library Catalogue", "Book inventory and availability catalog")
    if user["role"] in ("librarian", "super_admin", "second_admin"):
        with st.expander("Add Catalogue Entry"):
            with st.form("add_book"):
                a,b = st.columns(2)
                accession = a.text_input("Accession No *").strip()
                title = b.text_input("Title *").strip()
                author = a.text_input("Author").strip()
                category = b.text_input("Category").strip()
                copies = a.number_input("Copies", min_value=1, value=1)
                save = st.form_submit_button("Add Entry", type="primary")
            if save:
                if not accession or not title: st.error("Accession number and title are required.")
                else:
                    with SessionLocal() as db:
                        db.add(Book(accession_no=accession, title=title, author=author, category=category, total_copies=int(copies), available_copies=int(copies)))
                        audit(db, user["id"], "book_created", accession); db.commit(); st.success("Book added to catalog."); st.rerun()
    with SessionLocal() as db:
        books = db.scalars(select(Book).order_by(Book.title)).all()
        data = [{"Accession": b.accession_no, "Title": b.title, "Author": b.author, "Category": b.category, "Total": b.total_copies, "Available": b.available_copies} for b in books]
    if data: st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)

def hostel_module(user):
    render_section_header("Hostel Facilities", "Room allocations and occupancy tracking")
    if user["role"] in ("hostel_warden", "super_admin", "second_admin"):
        with st.expander("Add Hostel Room"):
            with st.form("add_room"):
                a,b = st.columns(2)
                hostel = a.text_input("Hostel Name *").strip()
                room = b.text_input("Room No *").strip()
                capacity = a.number_input("Capacity", min_value=1, value=2)
                occupied = b.number_input("Occupied Beds", min_value=0, value=0)
                save = st.form_submit_button("Save Room", type="primary")
            if save:
                if not hostel or not room: st.error("Hostel name and room number required.")
                else:
                    with SessionLocal() as db:
                        db.add(HostelRoom(hostel_name=hostel, room_no=room, capacity=int(capacity), occupied=int(occupied)))
                        audit(db, user["id"], "hostel_room_created", f"{hostel}/{room}"); db.commit(); st.success("Room registered."); st.rerun()
    with SessionLocal() as db:
        rooms = db.scalars(select(HostelRoom).order_by(HostelRoom.hostel_name)).all()
        data = [{"Hostel": r.hostel_name, "Room": r.room_no, "Capacity": r.capacity, "Occupied": r.occupied, "Vacancies": r.capacity-r.occupied, "Status": r.status} for r in rooms]
    if data: st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)

def fees_module(user):
    render_section_header("Fee Records", "Student tuition ledgers and fee status")
    if user["role"] in ("super_admin", "second_admin"):
        with st.expander("Issue Fee Record"):
            with SessionLocal() as db:
                students = db.scalars(select(Student).order_by(Student.full_name)).all()
            if students:
                smap = {f"{s.student_no} — {s.full_name}": s.id for s in students}
                with st.form("fee_form"):
                    student = st.selectbox("Student", list(smap))
                    desc = st.text_input("Description", value="Semester Tuition Fee")
                    amount = st.number_input("Total Amount (PKR)", min_value=0.0)
                    paid = st.number_input("Paid Amount (PKR)", min_value=0.0)
                    due = st.date_input("Due Date", value=date.today())
                    save = st.form_submit_button("Record Fee", type="primary")
                if save:
                    status = "Paid" if paid >= amount else ("Partial" if paid > 0 else "Unpaid")
                    with SessionLocal() as db:
                        db.add(FeeRecord(student_id=smap[student], description=desc, amount=amount, paid_amount=paid, due_date=due, status=status))
                        audit(db, user["id"], "fee_record_created", f"{student}"); db.commit(); st.success("Record saved."); st.rerun()
    with SessionLocal() as db:
        q = select(FeeRecord, Student.student_no, Student.full_name).join(Student, FeeRecord.student_id == Student.id).order_by(FeeRecord.created_at.desc())
        rows = db.execute(q).all()
        data = [{"Roll No": no, "Student": name, "Description": f.description, "Amount": f.amount, "Paid": f.paid_amount, "Balance": f.amount-f.paid_amount, "Status": f.status} for f,no,name in rows]
    if data: st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)

def ai_assistant(user):
    render_section_header("AI Academic Assistant", "Powered by Groq LLM integration")
    key = get_setting("GROQ_API_KEY")
    if not key:
        st.warning("Configure `GROQ_API_KEY` in Streamlit secrets to activate AI query capabilities.")
        return
    prompt = st.text_area("Your Query", placeholder="Ask any study, procedural, or academic question...", height=110)
    if st.button("Ask AI Assistant", type="primary"):
        if not prompt.strip(): st.error("Please enter a question.")
        else:
            try:
                from groq import Groq
                client = Groq(api_key=key)
                model = get_setting("GROQ_MODEL", "llama-3.3-70b-versatile")
                with st.spinner("Analyzing request..."):
                    result = client.chat.completions.create(model=model, messages=[{"role":"system","content":"You are a helpful educational assistant for Government Post Graduate College Miran Shah."},{"role":"user","content":prompt}], temperature=0.4, max_tokens=1000)
                st.markdown(result.choices[0].message.content)
            except Exception as e:
                st.error(f"Error: {str(e)[:200]}")

def dashboard(user, nav_area):
    role = user["role"]

    with SessionLocal() as db:
        n_students = db.scalar(select(func.count()).select_from(Student)) or 0
        n_users = db.scalar(select(func.count()).select_from(User).where(User.active == True)) or 0
        n_courses = db.scalar(select(func.count()).select_from(Course)) or 0
        n_ann = db.scalar(select(func.count()).select_from(Announcement).where(Announcement.published == True)) or 0

    allowed = {
        "super_admin": ["Overview", "Students", "Courses", "Attendance", "Fees", "Library", "Hostel", "Announcements", "User Management", "AI Assistant", "Audit Log"],
        "second_admin": ["Overview", "Students", "Courses", "Attendance", "Fees", "Library", "Hostel", "Announcements", "User Management", "AI Assistant"],
        "teacher": ["Overview", "Students", "Courses", "Attendance", "Announcements", "AI Assistant"],
        "student": ["Overview", "Students", "Courses", "Attendance", "Fees", "Library", "Announcements", "AI Assistant"],
        "parent": ["Overview", "Students", "Attendance", "Fees", "Announcements", "AI Assistant"],
        "librarian": ["Overview", "Library", "Announcements", "AI Assistant"],
        "employee": ["Overview", "Announcements", "AI Assistant"],
        "hod": ["Overview", "Students", "Courses", "Attendance", "Announcements", "AI Assistant"],
        "hostel_warden": ["Overview", "Hostel", "Announcements", "AI Assistant"]
    }
    available = allowed.get(role, ["Overview", "Announcements"])

    state_key = f"active_module_{role}"
    if state_key not in st.session_state or st.session_state[state_key] not in available:
        st.session_state[state_key] = "Overview"

    nav_labels = {"Overview": "Dashboard", "Announcements": "Notices"}
    selected_module = nav_area.radio(
        "Portal Navigation",
        available,
        format_func=lambda m: nav_labels.get(m, m),
        key=state_key,
        label_visibility="collapsed"
    )

    if selected_module == "Overview":
        render_section_header("Today at the college", f"{date.today():%A, %d %B %Y} · Welcome back, {user['full_name']}")
        metric_row([("Active accounts", n_users), ("Students enrolled", n_students), ("Courses offered", n_courses), ("Active notices", n_ann)])
        st.subheader("Notices")
        show_announcements(user, manage=role in ("super_admin", "second_admin", "hod"))
    elif selected_module == "Students": students_module(user)
    elif selected_module == "Courses": courses_module(user)
    elif selected_module == "Attendance": attendance_module(user)
    elif selected_module == "Fees": fees_module(user)
    elif selected_module == "Library": library_module(user)
    elif selected_module == "Hostel": hostel_module(user)
    elif selected_module == "Announcements": show_announcements(user, manage=role in ("super_admin", "second_admin", "hod"))
    elif selected_module == "User Management": admin_users(user)
    elif selected_module == "AI Assistant": ai_assistant(user)
    elif selected_module == "Audit Log":
        render_section_header("System Audit Log", "Security events and user system logs")
        if role != "super_admin": st.error("Unauthorized.")
        else:
            with SessionLocal() as db:
                rows = db.execute(select(AuditLog.created_at, User.username, AuditLog.action, AuditLog.details).outerjoin(User, AuditLog.user_id == User.id).order_by(AuditLog.created_at.desc()).limit(250)).all()
                data = [{"Time": t, "User": u or "system", "Action": a, "Details": d} for t,u,a,d in rows]
            st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)

def main():
    user = current_user()
    if not user:
        login_screen()
        return
    with st.sidebar:
        logo_html = get_logo_html("48px")
        st.markdown(f'<div class="brand">{logo_html}<div><b>GPGC Miran Shah</b><small>College management</small></div></div>', unsafe_allow_html=True)
        nav_area = st.container()
        st.divider()
        details = ROLE_LABELS.get(user["role"], user["role"])
        if user["department"]:
            details += f" · {user['department']}"
        st.markdown(f'<div class="who"><b>{user["full_name"]}</b><small>{details}</small></div>', unsafe_allow_html=True)
        if st.button("Sign Out", use_container_width=True):
            with SessionLocal() as db:
                audit(db, user["id"], "logout", "User logged out"); db.commit()
            st.session_state.clear(); st.rerun()
    dashboard(user, nav_area)

if __name__ == "__main__":
    main()
