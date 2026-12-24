from flask import Blueprint, abort, g, redirect, render_template, request, url_for
from sqlalchemy import select

from ..db import session
from ..models import Attendance, Course, ExamResult, FeeRecord, Student, StudentProfile, User
from ..security import ADMINS, MANAGERS, STAFF, audit, page
from ..services import grade, overview, rate, semesters, visible_students
from . import done, number, text

bp = Blueprint("students", __name__)


def _record(student):
    db = session()
    statuses = db.scalars(select(Attendance.status).where(Attendance.student_id == student.id)).all()
    profile = db.get(StudentProfile, student.id)
    query = select(ExamResult, Course).join(Course, ExamResult.course_id == Course.id).where(ExamResult.student_id == student.id)
    if g.user.role in ("student", "parent"):
        query = query.where(ExamResult.status == "Approved")
    results, points, hours = {}, 0, 0
    for result, course in db.execute(query.order_by(ExamResult.semester.desc(), Course.code)).all():
        letter, value = grade(result.marks)
        results.setdefault(result.semester, []).append(
            dict(title=course.title, credits=course.credits, marks=result.marks, grade=letter, status=result.status))
        if result.status == "Approved":
            points += value * course.credits
            hours += course.credits
    fee = None
    if g.user.role in ADMINS + ("student", "parent"):
        fees = db.scalars(select(FeeRecord).where(FeeRecord.student_id == student.id)).all()
        balance = sum(f.amount - f.paid_amount for f in fees)
        if fees:
            fee = "Paid" if balance <= 0 else f"PKR {balance:,.0f} due"
        else:
            fee = profile.fee_status if profile else "No record"
    return dict(student=student, semester=profile.semester if profile else None, attendance=rate(statuses),
                results=results, cgpa=f"{points / hours:.2f}" if hours else None, semesters_done=len(results), fee=fee)


@bp.get("/students")
@page("students")
def index():
    everyone = visible_students()
    term = request.args.get("q", "").strip().lower()
    matches = [s for s in everyone if term in s.student_no.lower() or term in s.full_name.lower()]
    chosen = request.args.get("id", type=int)
    student = next((s for s in matches if s.id == chosen), matches[0] if matches else None)
    accounts = []
    if g.user.role in ADMINS:
        accounts = session().scalars(select(User).where(User.role.in_(["student", "parent"]), User.active.is_(True))
                                     .order_by(User.full_name)).all()
    return render_template("students.html", students=everyone, matches=matches, term=term,
                           record=_record(student) if student else None, accounts=accounts, semesters=semesters())


@bp.post("/students/add")
@page("students", MANAGERS)
def add():
    number_, name = text("student_no"), text("full_name")
    if not number_ or not name:
        return done("students.index", "Roll number and student name are required.", "error")
    db = session()
    if db.scalar(select(Student).where(Student.student_no == number_)):
        return done("students.index", "Roll number already exists.", "error")
    student = Student(student_no=number_, full_name=name, program=text("program"), department=text("department"),
                      academic_session=text("academic_session"), status=text("status", "Active"))
    db.add(student)
    db.flush()
    db.add(StudentProfile(student_id=student.id, semester=number("semester", 1), fee_status=text("fee_status", "Pending")))
    audit("student_created", f"Student {number_}")
    db.commit()
    return done("students.index", "Student profile registered.", id=student.id)


@bp.post("/students/<int:student_id>/link")
@page("students", ADMINS)
def link(student_id):
    db = session()
    student = db.get(Student, student_id) or abort(404)
    for field, role in (("user_id", "student"), ("parent_user_id", "parent")):
        account = db.get(User, number(field)) if number(field) else None
        setattr(student, field, account.id if account and account.role == role else None)
    audit("student_accounts_linked", student.student_no)
    db.commit()
    return done("students.index", "Accounts linked.", id=student.id)


@bp.get("/students/low-attendance")
@page("students", STAFF)
def low_attendance():
    rows = [(s.student_no, s.full_name, s.department, f"{v}%") for s, v in overview()["low"]]
    return render_template("list.html", active="students", title="Below 75% Attendance",
                           subtitle="May not be eligible to sit exams", headers=["Roll No", "Name", "Department", "Attendance"], rows=rows)


@bp.get("/students/incomplete")
@page("students", STAFF)
def incomplete():
    rows = [(s.student_no, s.full_name, s.program or "Missing", s.department or "Missing") for s in overview()["incomplete"]]
    return render_template("list.html", active="students", title="Incomplete Profiles",
                           subtitle="Program or department is missing", headers=["Roll No", "Name", "Program", "Department"], rows=rows)
