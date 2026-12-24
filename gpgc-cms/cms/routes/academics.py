"""Courses, exam results and teachers."""
from flask import Blueprint, abort, g, render_template
from sqlalchemy import select

from ..db import session
from ..models import Course, ExamResult, Student, User
from ..security import MANAGERS, STAFF, audit, page
from ..services import grade, visible_courses, visible_students
from . import done, number, text

bp = Blueprint("academics", __name__)


def _teachers():
    query = select(User).where(User.role == "teacher", User.active.is_(True)).order_by(User.full_name)
    if g.user.role == "hod" and g.user.department:
        query = query.where(User.department == g.user.department)
    return session().scalars(query).all()


@bp.get("/courses")
@page("courses")
def courses():
    names = {u.id: u.full_name for u in session().scalars(select(User)).all()}
    rows = [(c.code, c.title, c.department, c.program, c.term, c.credits, names.get(c.teacher_user_id, "Unassigned"))
            for c in visible_courses()]
    teachers = session().scalars(select(User).where(User.role == "teacher", User.active.is_(True))).all()
    return render_template("courses.html", rows=rows, teachers=teachers)


@bp.post("/courses")
@page("courses", MANAGERS)
def add_course():
    code, title = text("code").upper(), text("title")
    if not code or not title:
        return done("academics.courses", "Course code and title are required.", "error")
    db = session()
    if db.scalar(select(Course).where(Course.code == code)):
        return done("academics.courses", "Course code already exists.", "error")
    db.add(Course(code=code, title=title, department=text("department"), program=text("program"), term=text("term"),
                  credits=min(number("credits", 3), 12), teacher_user_id=number("teacher") or None))
    audit("course_created", code)
    db.commit()
    return done("academics.courses", "Course entry saved.")


@bp.get("/exams")
@page("exams")
def exams():
    students = {s.id: s for s in visible_students()}
    courses = {c.id: c for c in visible_courses()}
    everything = {c.id: c for c in session().scalars(select(Course)).all()}
    rows = []
    for r in session().scalars(select(ExamResult).order_by(ExamResult.id.desc())).all():
        family = g.user.role in ("student", "parent")
        if r.student_id not in students or (family and r.status != "Approved") or (g.user.role == "teacher" and r.course_id not in courses):
            continue
        rows.append(dict(id=r.id, student=students[r.student_id], course=everything[r.course_id],
                         semester=r.semester, marks=r.marks, grade=grade(r.marks)[0], status=r.status))
    return render_template("exams.html", rows=rows, students=students.values(), courses=courses.values())


@bp.post("/exams")
@page("exams", STAFF)
def save_result():
    db = session()
    student = next((s for s in visible_students() if s.id == number("student")), None) or abort(403)
    course = next((c for c in visible_courses() if c.id == number("course")), None) or abort(403)
    semester, marks = number("semester", 1), number("marks", -1, float)
    if not 0 <= marks <= 100 or not 1 <= semester <= 12:
        return done("academics.exams", "Marks must be 0-100 and semester 1-12.", "error")
    result = db.scalar(select(ExamResult).where(ExamResult.student_id == student.id, ExamResult.course_id == course.id,
                                                ExamResult.semester == semester))
    if result and result.status == "Approved" and g.user.role not in MANAGERS:
        return done("academics.exams", "Approved results can only be changed by an admin or HOD.", "error")
    if not result:
        result = ExamResult(student_id=student.id, course_id=course.id, semester=semester)
        db.add(result)
    result.marks, result.status, result.entered_by = marks, "Draft", g.user.id
    audit("result_saved", f"{student.student_no} {course.code} {marks}")
    db.commit()
    return done("academics.exams", "Result saved as draft.")


@bp.post("/exams/approve")
@page("exams", MANAGERS)
def approve():
    db = session()
    ids = {s.id for s in visible_students()}
    drafts = [r for r in db.scalars(select(ExamResult).where(ExamResult.status == "Draft")).all() if r.student_id in ids]
    for r in drafts:
        r.status = "Approved"
    audit("results_approved", f"{len(drafts)} results")
    db.commit()
    return done("academics.exams", f"{len(drafts)} results approved.")


@bp.get("/teachers")
@page("teachers")
def teachers():
    courses_ = session().scalars(select(Course)).all()
    rows = [(t.full_name, t.department, t.email, ", ".join(c.code for c in courses_ if c.teacher_user_id == t.id)) for t in _teachers()]
    return render_template("list.html", active="teachers", title="Teachers", subtitle="Faculty accounts and assigned courses",
                           headers=["Name", "Department", "Email", "Courses"], rows=rows)
