import os
import base64
import html
from datetime import date, datetime, timedelta
import streamlit as st
import pandas as pd
import altair as alt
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
    "theme.base": "light", "theme.primaryColor": "#0d9488", "theme.backgroundColor": "#f8fafc",
    "theme.secondaryBackgroundColor": "#ffffff", "theme.textColor": "#0f172a",
}.items():
    if st.get_option(option) != value:
        st._config.set_option(option, value)
        theme_changed = True
if theme_changed:
    st.rerun()  # reload once so the first visitor also gets the light theme

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

html, body, .stApp, .stApp input, .stApp textarea, .stApp button, .stApp p, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4, [data-testid="stSidebar"] small, [data-testid="stSidebar"] b {
    font-family: 'Plus Jakarta Sans', -apple-system, 'Segoe UI', Roboto, sans-serif;
}
.stApp { background:#f8fafc; color:#0f172a; }
header[data-testid="stHeader"] { background:transparent; }
.block-container { padding:3rem 2.2rem 3.5rem; max-width:1320px; }

/* Sidebar */
[data-testid="stSidebar"] { background:linear-gradient(180deg,#064e3b 0%,#0f172a 60%,#1e1b4b 100%); }
[data-testid="stSidebar"] p, [data-testid="stSidebar"] span { color:#e2e8f0; }
[data-testid="stSidebar"] hr { border-color:rgba(255,255,255,.14); }
.brand { display:flex; align-items:center; gap:.75rem; margin-bottom:1rem; }
.brand b { display:block; font-size:1.05rem; color:#fff; }
.brand small { display:block; color:#6ee7b7; font-size:.82rem; }
[data-testid="stSidebar"] [data-testid="stRadio"], [data-testid="stSidebar"] [data-testid="stRadio"] > div,
[data-testid="stSidebar"] div[role="radiogroup"] > div, [data-testid="stSidebar"] [data-testid="stElementContainer"]:has([data-testid="stRadio"]) { width:100% !important; }
[data-testid="stSidebar"] div[role="radiogroup"] { gap:.25rem; width:100%; }
[data-testid="stSidebar"] div[role="radiogroup"] label { width:100%; margin:0; padding:.65rem .8rem; border-radius:12px; cursor:pointer; }
[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child:not(:only-child),
[data-testid="stSidebar"] label[data-testid="stRadioOption"] > div > div:first-child:not([data-testid="stMarkdownContainer"]) { display:none; }
[data-testid="stSidebar"] div[role="radiogroup"] label:hover { background:rgba(255,255,255,.07); }
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) { background:rgba(255,255,255,.15); }
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p { color:#fff; font-weight:700; }
[data-testid="stSidebar"] button { background:transparent !important; border:1px solid rgba(110,231,183,.45) !important; }

/* Headings, top bar */
.page-head { margin-bottom:1rem; }
.page-head h2 { margin:0; padding:0; font-size:2rem; font-weight:800; color:#0f172a; }
.page-head p { margin:.25rem 0 0; color:#64748b; }
.date-chip { display:inline-block; background:#ecfdf5; color:#0f766e; border:1px solid #a7f3d0; border-radius:99px; padding:.2rem .8rem; font-size:.8rem; font-weight:700; margin-bottom:.5rem; }
.user-chip { display:flex; gap:.6rem; align-items:center; justify-content:flex-end; }
.user-chip i { width:2.5rem; height:2.5rem; border-radius:12px; background:linear-gradient(135deg,#7c3aed,#4f46e5); color:#fff; display:flex; align-items:center; justify-content:center; font-style:normal; font-weight:800; }
.user-chip b { display:block; font-size:.88rem; line-height:1.2; }
.user-chip small { color:#0d9488; font-weight:600; }

/* Cards */
div[data-testid="stForm"], div[data-testid="stExpander"] details, div[class*="st-key-card"] {
    background:#fff; border:1px solid #e2e8f0; border-radius:20px; box-shadow:0 6px 20px rgba(15,23,42,.04);
}
div[data-testid="stForm"], div[class*="st-key-card"] { padding:1.3rem 1.4rem; }
div[data-testid="stExpander"] div[data-testid="stForm"], div[role="dialog"] div[data-testid="stForm"] { border:0; padding:0; box-shadow:none; }
.stat { background:#fff; border:1px solid #e2e8f0; border-radius:20px; padding:1.2rem; box-shadow:0 6px 20px rgba(15,23,42,.04); margin-bottom:.5rem; min-height:11rem; }
.stat i { width:2.9rem; height:2.9rem; border-radius:14px; display:flex; align-items:center; justify-content:center; font-style:normal; font-size:1.3rem; margin-bottom:.8rem; }
.stat strong { display:block; font-size:2rem; line-height:1.15; font-weight:800; }
.stat b { display:block; font-size:.9rem; }
.stat small { color:#94a3b8; }
.profile { background:linear-gradient(100deg,#0f766e,#0d9488 45%,#4338ca); border-radius:20px; padding:1.8rem 2rem; display:flex; gap:1.2rem; align-items:center; margin:.5rem 0 1rem; }
.profile i { width:4.8rem; height:4.8rem; border-radius:18px; background:rgba(255,255,255,.22); display:flex; align-items:center; justify-content:center; font-style:normal; font-weight:800; font-size:1.8rem; color:#fff; }
.profile b { display:block; color:#fff; font-size:1.6rem; }
.profile span { color:#e0f2f1; }

/* Buttons */
.stButton button, .stFormSubmitButton button, .stDownloadButton button { border-radius:12px; font-weight:700; min-height:2.8rem; }
button[kind="primary"], button[kind="primaryFormSubmit"] { background:linear-gradient(100deg,#0d9488,#059669) !important; border:0 !important; color:#fff !important; }
button[kind="primary"] p, button[kind="primaryFormSubmit"] p { color:#fff !important; }
button[kind="primary"]:hover, button[kind="primaryFormSubmit"]:hover { filter:brightness(1.08); }
.st-key-login_box button[kind="primaryFormSubmit"] { background:linear-gradient(100deg,#0d9488,#4f46e5) !important; min-height:3.1rem; }

/* Sign-in screen */
.login-panel { background:linear-gradient(135deg,#0f766e 0%,#0d9488 35%,#2563ab 70%,#4338ca 100%); border-radius:24px; min-height:80vh; padding:2.6rem; display:flex; flex-direction:column; justify-content:space-between; gap:2rem; }
.login-panel * { color:#fff; }
.login-panel .brand small { color:#a7f3d0; }
.login-panel .badge { display:inline-block; border:1px solid rgba(255,255,255,.3); background:rgba(255,255,255,.12); border-radius:99px; padding:.3rem .9rem; font-size:.82rem; font-weight:700; }
.login-panel h1 { font-size:2.9rem; font-weight:800; line-height:1.08; padding:0; margin:1rem 0; }
.login-panel p { font-size:1.08rem; opacity:.92; }
.tiles { display:flex; gap:.8rem; flex-wrap:wrap; }
.tiles div { background:rgba(255,255,255,.12); border:1px solid rgba(255,255,255,.25); border-radius:16px; padding:.8rem 1.1rem; min-width:8rem; }
.tiles b { display:block; font-size:1.5rem; }
.tiles small, .login-panel .foot { opacity:.8; font-size:.82rem; }

@media (max-width:640px) {
    .block-container { padding:3.5rem 1rem 2rem; }
    .login-panel { min-height:0; padding:1.5rem; }
    .login-panel h1 { font-size:1.9rem; }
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
    logo_html = get_logo_html("56px")
    with SessionLocal() as db:
        n_students = db.scalar(select(func.count()).select_from(Student)) or 0
        n_departments = db.scalar(select(func.count(func.distinct(Student.department))).where(Student.department != "")) or 0
        n_courses = db.scalar(select(func.count()).select_from(Course)) or 0
    left, right = st.columns([1, 1], gap="large", vertical_alignment="center")
    with left:
        st.markdown(f"""
<div class="login-panel">
<div class="brand">{logo_html}<div><b>GPGC Miran Shah</b><small>College Management System</small></div></div>
<div><span class="badge">● Academic Portal</span>
<h1>Government Post Graduate College Miran Shah</h1>
<p>Attendance, fees and student records in one place.</p>
<div class="tiles"><div><b>{n_students:,}</b><small>Students</small></div><div><b>{n_departments}</b><small>Departments</small></div><div><b>{n_courses}</b><small>Courses</small></div></div></div>
<div class="foot">North Waziristan • Khyber Pakhtunkhwa</div>
</div>
""", unsafe_allow_html=True)
    with right:
        _, middle, _ = st.columns([1, 6, 1])
        with middle, st.container(key="login_box"):
            with st.form("login_form", clear_on_submit=False):
                st.subheader("Welcome back")
                st.caption("Sign in to access your college workspace.")
                username = st.text_input("Username", autocomplete="username", icon=":material/person:")
                password = st.text_input("Password", type="password", autocomplete="current-password", icon=":material/lock:")
                submit = st.form_submit_button("Sign in to Portal →", type="primary", use_container_width=True)
            st.caption("Trouble signing in? Contact the college administration.")
            if submit:
                if login(username, password):
                    st.rerun()
                else:
                    st.error("Authentication failed. Check your username and password.")

def esc(value):
    return html.escape(str(value or ""))

def initials(name):
    return "".join(p[0] for p in str(name).split()[:2]).upper() or "?"

def attendance_rate(statuses):
    """Present and Late count as attended; Excused days are left out."""
    counted = [s for s in statuses if s != "Excused"]
    if not counted:
        return None
    return round(100 * sum(s in ("Present", "Late") for s in counted) / len(counted))

def stat_card(col, icon, tint, value, label, note):
    col.markdown(f'<div class="stat"><i style="background:{tint}">{icon}</i><strong>{value}</strong><b>{label}</b><small>{note}</small></div>', unsafe_allow_html=True)

def go_to(role, module):
    st.session_state[f"active_module_{role}"] = module

@st.dialog("Enroll New Student")
def enroll_dialog(user):
    with st.form("add_student"):
        c1,c2 = st.columns(2)
        name = c1.text_input("Full Name *").strip()
        student_no = c2.text_input("Student Roll No *").strip()
        program = c1.text_input("Program (e.g. BS Computer Science)").strip()
        department = c2.text_input("Department", value=user["department"] if user["role"] == "hod" else "").strip()
        session = c1.text_input("Academic Session (e.g. 2026-2028)").strip()
        status = c2.selectbox("Status", ["Active", "On Leave", "Graduated", "Withdrawn"])
        save = st.form_submit_button("Save Student", type="primary", use_container_width=True)
    if save:
        if not student_no or not name: st.error("Roll number and student name required.")
        else:
            with SessionLocal() as db:
                if db.scalar(select(Student).where(Student.student_no == student_no)):
                    st.error("Roll number already exists.")
                else:
                    db.add(Student(student_no=student_no, full_name=name, program=program, department=department, academic_session=session, status=status))
                    audit(db, user["id"], "student_created", f"Student {student_no}"); db.commit()
                    st.session_state.flash = "Student profile registered."; st.rerun()

def top_bar(user):
    _, add, who = st.columns([5, 1.5, 2], vertical_alignment="center")
    if user["role"] in ("super_admin", "second_admin", "hod"):
        if add.button("➕ Add Student", type="primary", use_container_width=True, key="top_add"):
            enroll_dialog(user)
    who.markdown(f'<div class="user-chip"><i>{esc(initials(user["full_name"]))}</i><div><b>{esc(user["full_name"])}</b><small>{ROLE_LABELS.get(user["role"], user["role"])}</small></div></div>', unsafe_allow_html=True)
    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))

def teachers_module(user):
    render_section_header("Teachers", "Faculty accounts and assigned courses")
    with SessionLocal() as db:
        q = select(User).where(User.role == "teacher", User.active == True)
        if user["role"] == "hod" and user["department"]: q = q.where(User.department == user["department"])
        teachers = db.scalars(q.order_by(User.full_name)).all()
        courses = db.scalars(select(Course)).all()
    data = [{"Name": t.full_name, "Department": t.department, "Email": t.email, "Courses": ", ".join(c.code for c in courses if c.teacher_user_id == t.id)} for t in teachers]
    if data: st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)
    else: st.info("No teacher accounts yet. Create them in User Management.")

def staff_overview(user):
    """Dashboard figures for staff. Teachers see their own courses, HODs their department."""
    role, today = user["role"], date.today()
    with SessionLocal() as db:
        sq = select(Student).where(Student.status == "Active")
        cq = select(Course)
        if role == "hod" and user["department"]:
            sq = sq.where(Student.department == user["department"])
            cq = cq.where(Course.department == user["department"])
        if role == "teacher": cq = cq.where(Course.teacher_user_id == user["id"])
        students = db.scalars(sq).all()
        courses = db.scalars(cq).all()
        by_id = {s.id: s for s in students}
        aq = select(Attendance)
        if role == "teacher": aq = aq.where(Attendance.course_id.in_([c.id for c in courses]))
        records = [a for a in db.scalars(aq).all() if a.student_id in by_id]
        unpaid = []
        if role in ("super_admin", "second_admin"):
            unpaid = [f for f in db.scalars(select(FeeRecord)).all() if f.amount - f.paid_amount > 0]

    todays = [a for a in records if a.attendance_date == today]
    marked = {a.course_id for a in todays}
    pending = [c for c in courses if c.id not in marked]
    rate = attendance_rate([a.status for a in todays])
    departments = {s.department for s in students if s.department}

    cols = st.columns(4)
    stat_card(cols[0], "👥", "#ede9fe", len(students), "Students Enrolled", f"across {len(departments)} departments")
    stat_card(cols[1], "✅", "#d1fae5", "—" if rate is None else f"{rate}%", "Present Today", "no attendance yet" if rate is None else f"of {len(todays)} records today")
    stat_card(cols[2], "📋", "#ffedd5", len(pending), "Registers Pending", f"of {len(courses)} courses today")
    if role in ("super_admin", "second_admin"):
        stat_card(cols[3], "❗", "#ffe4e6", len({f.student_id for f in unpaid}), "Fee Dues", "students with a balance")
    else:
        stat_card(cols[3], "📚", "#e0e7ff", len(courses), "Courses", "in your list")

    left, right = st.columns([3, 2])
    with left, st.container(key="card_dept"):
        st.markdown("**Attendance by Department**")
        st.caption("75% minimum required for exams")
        rows = []
        for d in sorted(departments):
            value = attendance_rate([a.status for a in records if by_id[a.student_id].department == d])
            if value is not None: rows.append({"Department": d, "Attendance": value})
        if rows:
            st.altair_chart(alt.Chart(pd.DataFrame(rows)).mark_bar(cornerRadius=8).encode(
                x=alt.X("Attendance:Q", scale=alt.Scale(domain=[0, 100]), title="% present"),
                y=alt.Y("Department:N", sort="-x", title=None),
                color=alt.condition(alt.datum.Attendance < 75, alt.value("#f43f5e"), alt.value("#0f766e")),
                tooltip=["Department", "Attendance"]).properties(height=250), use_container_width=True)
        else: st.info("The chart appears once attendance is recorded.")
    with right, st.container(key="card_trend"):
        st.markdown("**Weekly Attendance Trend**")
        st.caption("Last 7 days")
        rows = []
        for offset in range(6, -1, -1):
            day = today - timedelta(days=offset)
            value = attendance_rate([a.status for a in records if a.attendance_date == day])
            if value is not None: rows.append({"Day": day.strftime("%a %d"), "Attendance": value})
        if rows:
            st.altair_chart(alt.Chart(pd.DataFrame(rows)).mark_line(point=True, color="#4f46e5", strokeWidth=3).encode(
                x=alt.X("Day:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
                y=alt.Y("Attendance:Q", scale=alt.Scale(domain=[0, 100]), title=None),
                tooltip=["Day", "Attendance"]).properties(height=250), use_container_width=True)
        else: st.info("No attendance in the last 7 days.")

    with st.container(key="card_actions"):
        st.markdown("**⚡ Needs Your Action**")
        low = []
        for s in students:
            value = attendance_rate([a.status for a in records if a.student_id == s.id])
            if value is not None and value < 75:
                low.append({"Roll No": s.student_no, "Name": s.full_name, "Attendance %": value})
        incomplete = [s for s in students if not s.program or not s.department]
        items = []
        if pending: items.append((f"{len(pending)} attendance registers not submitted today", ", ".join(c.code for c in pending[:8]), "Mark Attendance", "Attendance"))
        if low: items.append((f"{len(low)} students below 75% attendance", "May not be eligible to sit exams", "Review List", None))
        if unpaid: items.append((f"{len({f.student_id for f in unpaid})} students have unpaid fees", "Balance outstanding", "Open Fees", "Fees"))
        if incomplete: items.append((f"{len(incomplete)} student profiles incomplete", "Program or department is missing", "Open Students", "Students"))
        if not items: st.caption("Nothing needs your attention right now.")
        for n, (title, note, label, target) in enumerate(items):
            text, action = st.columns([4, 1], vertical_alignment="center")
            text.markdown(f"**{title}**")
            text.caption(note)
            if target: action.button(label, key=f"act_{n}", on_click=go_to, args=(role, target), use_container_width=True)
            else:
                with action.popover(label, use_container_width=True):
                    st.dataframe(pd.DataFrame(low), hide_index=True)

def student_profile(user, records):
    st.markdown("#### Find a Student")
    term = st.text_input("Name or roll number", placeholder="e.g. CS-303", key="student_search").strip().lower()
    matches = {f"{s.student_no} • {s.full_name}": s for s in records if term in s.student_no.lower() or term in s.full_name.lower()}
    if not matches:
        st.info("No student matches that search."); return
    student = matches[st.selectbox("Student record", list(matches))]
    with SessionLocal() as db:
        aq = select(Attendance.status).where(Attendance.student_id == student.id)
        statuses = db.scalars(aq).all()
        fees = db.scalars(select(FeeRecord).where(FeeRecord.student_id == student.id)).all()
    rate = attendance_rate(statuses)
    subtitle = " · ".join(x for x in (student.student_no, student.program, student.department, student.academic_session) if x)
    st.markdown(f'<div class="profile"><i>{esc(initials(student.full_name))}</i><div><b>{esc(student.full_name)}</b><span>{esc(subtitle)}</span></div></div>', unsafe_allow_html=True)

    show_fees = user["role"] in ("super_admin", "second_admin", "student", "parent")
    cols = st.columns(3 if show_fees else 2)
    low = rate is not None and rate < 75
    attendance_text = "—" if rate is None else f"{rate}%"
    stat_card(cols[0], "📈", "#ffe4e6" if low else "#d1fae5", attendance_text, "Attendance", "Below the 75% requirement" if low else "All recorded classes")
    stat_card(cols[1], "🎓", "#e0e7ff", esc(student.status), "Status", "enrollment")
    summary = [("Roll No", student.student_no), ("Name", student.full_name), ("Program", student.program), ("Department", student.department), ("Session", student.academic_session), ("Status", student.status), ("Attendance", attendance_text)]
    if show_fees:
        balance = sum(f.amount - f.paid_amount for f in fees)
        fee_text = "No record" if not fees else ("Paid" if balance <= 0 else f"PKR {balance:,.0f}")
        stat_card(cols[2], "💳", "#d1fae5" if balance <= 0 else "#ffedd5", fee_text, "Fees", "balance due" if balance > 0 else "status")
        summary.append(("Fees", fee_text))
    page = "<h2>" + esc(APP_NAME) + "</h2><table>" + "".join(f"<tr><th align='left'>{k}</th><td>{esc(v)}</td></tr>" for k, v in summary) + "</table>"
    st.download_button("🖨️ Download record to print", "<!doctype html><meta charset='utf-8'>" + page, file_name=f"record_{student.id}.html", mime="text/html")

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
        if st.button("➕ Register New Student", key="page_add"):
            enroll_dialog(user)
    with SessionLocal() as db:
        q = select(Student)
        if user["role"] == "student": q = q.where(Student.user_id == user["id"])
        elif user["role"] == "parent": q = q.where(Student.parent_user_id == user["id"])
        elif user["role"] == "hod" and user["department"]: q = q.where(Student.department == user["department"])
        records = db.scalars(q.order_by(Student.full_name)).all()
        rows = [{"Roll No": x.student_no, "Name": x.full_name, "Program": x.program, "Department": x.department, "Session": x.academic_session, "Status": x.status} for x in records]
    if not rows:
        st.info("No student records found."); return
    student_profile(user, records)
    st.markdown("#### All Students")
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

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
    render_section_header("Mark Attendance", "Everyone starts as present. Change only the exceptions.")
    if user["role"] in ("teacher", "super_admin", "second_admin", "hod"):
        with SessionLocal() as db:
            cq = select(Course)
            if user["role"] == "teacher": cq = cq.where(Course.teacher_user_id == user["id"])
            courses = db.scalars(cq.order_by(Course.code)).all()
            students = db.scalars(select(Student).where(Student.status == "Active").order_by(Student.full_name)).all()
        if courses and students:
            course_map = {f"{c.code} — {c.title}": c.id for c in courses}
            with st.container(key="card_filters"):
                a, b, c = st.columns(3)
                programs = sorted({s.program for s in students if s.program})
                program = a.selectbox("Class (program)", ["All students"] + programs)
                selected_course = b.selectbox("Subject", list(course_map))
                att_date = c.date_input("Date", value=date.today())
            course_id = course_map[selected_course]
            roster = [s for s in students if program == "All students" or s.program == program]
            with SessionLocal() as db:
                saved = {a.student_id: a.status for a in db.scalars(select(Attendance).where(Attendance.course_id == course_id, Attendance.attendance_date == att_date).order_by(Attendance.id)).all()}
                history = db.execute(select(Attendance.student_id, Attendance.status).where(Attendance.course_id == course_id)).all()
            options = ["Present", "Absent", "Late", "Excused"]
            keys = {s.id: f"att_{course_id}_{att_date}_{s.id}" for s in roster}
            for s in roster:
                st.session_state.setdefault(keys[s.id], saved.get(s.id, "Present"))

            def mark_all_present():
                for key in keys.values():
                    st.session_state[key] = "Present"

            st.button("✔✔ Mark All Present", on_click=mark_all_present)
            chosen = [st.session_state[k] for k in keys.values()]
            st.markdown(f"🟢 **{chosen.count('Present')}** Present   🔴 **{chosen.count('Absent')}** Absent   🟡 **{chosen.count('Late')}** Late   🔵 **{chosen.count('Excused')}** Excused")
            if saved: st.caption("This register already has saved entries. Submitting updates them.")
            for s in roster:
                with st.container(key=f"card_row_{s.id}"):
                    who, pick = st.columns([2, 3], vertical_alignment="center")
                    value = attendance_rate([status for sid, status in history if sid == s.id])
                    who.markdown(f"**{s.full_name}**  {s.student_no}")
                    who.caption("No history yet" if value is None else f"{value}% in this subject" + (" · low" if value < 75 else ""))
                    pick.radio(f"Status for {s.full_name}", options, key=keys[s.id], horizontal=True, label_visibility="collapsed")
            if st.button(f"Submit Register ({len(roster)} students)", type="primary", use_container_width=True):
                with SessionLocal() as db:
                    for s in roster:
                        rows = db.scalars(select(Attendance).where(Attendance.student_id == s.id, Attendance.course_id == course_id, Attendance.attendance_date == att_date)).all()
                        if rows:
                            for row in rows:
                                row.status = st.session_state[keys[s.id]]; row.recorded_by = user["id"]
                        else:
                            db.add(Attendance(student_id=s.id, course_id=course_id, attendance_date=att_date, status=st.session_state[keys[s.id]], recorded_by=user["id"]))
                    audit(db, user["id"], "attendance_recorded", f"{selected_course}, {att_date}, {len(roster)} students"); db.commit()
                st.session_state.flash = "Register saved."; st.rerun()
            st.markdown("#### Recent Entries")
        else:
            st.info("Add at least one course and one active student to mark attendance.")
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
        "super_admin": ["Overview", "Students", "Courses", "Teachers", "Attendance", "Fees", "Library", "Hostel", "Announcements", "User Management", "AI Assistant", "Audit Log"],
        "second_admin": ["Overview", "Students", "Courses", "Teachers", "Attendance", "Fees", "Library", "Hostel", "Announcements", "User Management", "AI Assistant"],
        "teacher": ["Overview", "Students", "Courses", "Attendance", "Announcements", "AI Assistant"],
        "student": ["Overview", "Students", "Courses", "Attendance", "Fees", "Library", "Announcements", "AI Assistant"],
        "parent": ["Overview", "Students", "Attendance", "Fees", "Announcements", "AI Assistant"],
        "librarian": ["Overview", "Library", "Announcements", "AI Assistant"],
        "employee": ["Overview", "Announcements", "AI Assistant"],
        "hod": ["Overview", "Students", "Courses", "Teachers", "Attendance", "Announcements", "AI Assistant"],
        "hostel_warden": ["Overview", "Hostel", "Announcements", "AI Assistant"]
    }
    available = allowed.get(role, ["Overview", "Announcements"])

    state_key = f"active_module_{role}"
    if state_key not in st.session_state or st.session_state[state_key] not in available:
        st.session_state[state_key] = "Overview"

    nav_labels = {
        "Overview": ":material/dashboard: Dashboard", "Students": ":material/group: Students & Records",
        "Courses": ":material/menu_book: Courses", "Attendance": ":material/fact_check: Attendance",
        "Fees": ":material/account_balance_wallet: Fees & Dues", "Library": ":material/local_library: Library",
        "Hostel": ":material/hotel: Hostel", "Announcements": ":material/campaign: Notices",
        "Teachers": ":material/work: Teachers", "User Management": ":material/manage_accounts: User Management",
        "AI Assistant": ":material/smart_toy: AI Assistant", "Audit Log": ":material/history: Audit Log",
    }
    selected_module = nav_area.radio(
        "Portal Navigation",
        available,
        format_func=lambda m: nav_labels.get(m, m),
        key=state_key,
        label_visibility="collapsed"
    )

    top_bar(user)

    if selected_module == "Overview":
        st.markdown(f'<span class="date-chip">📅 {date.today():%A, %d %b %Y}</span>', unsafe_allow_html=True)
        render_section_header("Today at the college", f"Welcome back, {esc(user['full_name'])}")
        if role in ("super_admin", "second_admin", "hod", "teacher"):
            staff_overview(user)
        else:
            metric_row([("Active accounts", n_users), ("Students enrolled", n_students), ("Courses offered", n_courses), ("Active notices", n_ann)])
        st.subheader("Notices")
        show_announcements(user, manage=role in ("super_admin", "second_admin", "hod"))
    elif selected_module == "Teachers": teachers_module(user)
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
        logo_html = get_logo_html("46px")
        st.markdown(f'<div class="brand">{logo_html}<div><b>GPGC Miran Shah</b><small>College Management</small></div></div>', unsafe_allow_html=True)
        nav_area = st.container()
        st.divider()
        if st.button("Sign Out", use_container_width=True):
            with SessionLocal() as db:
                audit(db, user["id"], "logout", "User logged out"); db.commit()
            st.session_state.clear(); st.rerun()
    dashboard(user, nav_area)

if __name__ == "__main__":
    main()
