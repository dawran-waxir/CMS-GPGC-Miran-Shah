"""Shared queries and calculations used by several pages."""
import os
from datetime import timedelta

from flask import g
from sqlalchemy import func, select

from .config import today
from .db import SessionLocal, session
from .models import (Announcement, Attendance, AuditLog, Course, ExamResult, FeeRecord, Student,
                     StudentProfile, User)
from .security import ADMINS, MANAGERS, ROLE_LABELS, STAFF, can, csrf_token, ph

GRADES = ((80, "A", 4), (70, "B", 3), (60, "C", 2), (50, "D", 1), (0, "F", 0))


def bootstrap_admin():
    username = os.getenv("BOOTSTRAP_ADMIN_USERNAME", "").strip().lower()
    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD")
    if not username or not password:
        return
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.username == username)):
            return
        user = User(username=username, full_name="System Super Administrator", email="", role="super_admin",
                    department="Administration", password_hash=ph.hash(password), active=True)
        db.add(user)
        db.flush()
        db.add(AuditLog(user_id=user.id, action="bootstrap_admin_created", details="Initial administrator created"))
        db.commit()


def grade(marks):
    return next((letter, points) for low, letter, points in GRADES if marks >= low)


def rate(statuses):
    """Present and Late count as attended; Excused (leave) days are left out."""
    counted = [s for s in statuses if s != "Excused"]
    return round(100 * sum(s in ("Present", "Late") for s in counted) / len(counted)) if counted else None


def initials(name):
    return "".join(part[0] for part in (name or "").split()[:2]).upper() or "?"


def visible_students():
    query = select(Student).order_by(Student.student_no)
    role = g.user.role
    if role == "student":
        query = query.where(Student.user_id == g.user.id)
    elif role == "parent":
        query = query.where(Student.parent_user_id == g.user.id)
    elif role == "hod" and g.user.department:
        query = query.where(Student.department == g.user.department)
    elif role not in STAFF + ADMINS:
        return []
    return session().scalars(query).all()


def visible_courses():
    query = select(Course).order_by(Course.code)
    if g.user.role == "teacher":
        query = query.where(Course.teacher_user_id == g.user.id)
    return session().scalars(query).all()


def semesters():
    return {p.student_id: p.semester for p in session().scalars(select(StudentProfile)).all()}


def overview():
    """Dashboard numbers, limited to what the signed-in staff member looks after."""
    if "overview" in g:
        return g.overview
    db, now = session(), today()
    students = [s for s in visible_students() if s.status == "Active"]
    ids = {s.id for s in students}
    courses = visible_courses()
    course_ids = {c.id for c in courses}
    records = [a for a in db.scalars(select(Attendance)).all()
               if a.student_id in ids and (g.user.role != "teacher" or a.course_id in course_ids)]
    todays = [a for a in records if a.attendance_date == now]
    marked = {a.course_id for a in todays}
    departments = sorted({s.department for s in students if s.department})
    by_student = {}
    for a in records:
        by_student.setdefault(a.student_id, []).append(a.status)
    by_department = []
    for name in departments:
        value = rate([x for s in students if s.department == name for x in by_student.get(s.id, [])])
        if value is not None:
            by_department.append({"label": name, "value": value})
    trend = []
    for offset in range(6, -1, -1):
        day = now - timedelta(days=offset)
        value = rate([a.status for a in records if a.attendance_date == day])
        if value is not None:
            trend.append({"label": day.strftime("%a"), "value": value})
    low = [(s, rate(by_student.get(s.id, []))) for s in students]
    low = [(s, v) for s, v in low if v is not None and v < 75]
    unpaid = set()
    if g.user.role in ADMINS:
        unpaid = {f.student_id for f in db.scalars(select(FeeRecord)).all() if f.amount - f.paid_amount > 0}
    drafts = db.scalars(select(ExamResult).where(ExamResult.status == "Draft")).all()
    drafts = [r for r in drafts if r.student_id in ids] if g.user.role in MANAGERS else []
    g.overview = {
        "students": len(students), "departments": len(departments),
        "present": rate([a.status for a in todays]),
        "attended": sum(a.status in ("Present", "Late") for a in todays), "marked_today": len(todays),
        "pending": [c for c in courses if c.id not in marked], "courses": len(courses),
        "unpaid": len(unpaid), "low": low, "drafts": len(drafts),
        "incomplete": [s for s in students if not s.program or not s.department],
        "by_department": by_department, "trend": trend,
        "average": round(sum(t["value"] for t in trend) / len(trend), 1) if trend else None,
    }
    return g.overview


def action_items():
    if not g.user or g.user.role not in STAFF:
        return []
    data, items = overview(), []
    if data["pending"]:
        items.append(dict(icon="clock", tone="amber", title=f'{len(data["pending"])} attendance registers not submitted',
                          note=", ".join(c.code for c in data["pending"][:6]) + " - today",
                          label="Remind Teachers" if g.user.role in MANAGERS else "Mark Attendance",
                          endpoint="communications.remind" if g.user.role in MANAGERS else "attendance.register",
                          post=g.user.role in MANAGERS))
    if data["low"]:
        items.append(dict(icon="alert", tone="red", title=f'{len(data["low"])} students below 75% attendance',
                          note="May not be eligible to sit final semester exams", label="Review List",
                          endpoint="students.low_attendance"))
    if data["drafts"]:
        items.append(dict(icon="file", tone="indigo", title=f'{data["drafts"]} exam results in draft',
                          note="Marks entered, waiting for approval", label="Approve Results", endpoint="academics.exams"))
    if data["incomplete"]:
        items.append(dict(icon="folder", tone="teal", title=f'{len(data["incomplete"])} student profiles incomplete',
                          note="Program or department is missing", label="Open Forms", endpoint="students.incomplete"))
    return items


def my_notices(limit=50):
    rows = session().scalars(select(Announcement).order_by(Announcement.created_at.desc()).limit(200)).all()
    if g.user.role in MANAGERS:
        return rows[:limit]
    mine = ("everyone", g.user.role, ROLE_LABELS.get(g.user.role, "").lower())
    return [r for r in rows if r.published and r.audience.lower() in mine][:limit]


def public_counts():
    db = session()
    todays = db.scalars(select(Attendance.status).where(Attendance.attendance_date == today())).all()
    return {
        "students": db.scalar(select(func.count()).select_from(Student)) or 0,
        "departments": db.scalar(select(func.count(func.distinct(Student.department))).where(Student.department != "")) or 0,
        "present": rate(todays),
    }


def init_app(app):
    app.jinja_env.filters["initials"] = initials
    app.jinja_env.globals["csrf_token"] = csrf_token  # visible inside imported macros

    @app.context_processor
    def shared_values():
        values = dict(csrf_token=csrf_token, can=can, ROLE_LABELS=ROLE_LABELS, ADMINS=ADMINS,
                      MANAGERS=MANAGERS, STAFF=STAFF, today=today())
        if g.get("user"):
            values["alerts"] = action_items()
            values["pending_count"] = len(overview()["pending"]) if g.user.role in STAFF else 0
        return values
