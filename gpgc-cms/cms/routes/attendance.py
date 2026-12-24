from datetime import date

from flask import Blueprint, abort, g, render_template, request
from sqlalchemy import select

from ..config import today
from ..db import session
from ..models import Attendance, Course, RegisterPeriod, Student
from ..security import STAFF, audit, page
from ..services import rate, semesters, visible_courses, visible_students
from . import done, number, text

bp = Blueprint("attendance", __name__)

PERIODS = {n: f"Period {n} ({start} - {end})" for n, (start, end) in enumerate(
    [("08:30", "09:30"), ("09:30", "10:30"), ("10:30", "11:30"), ("11:30", "12:30"), ("13:00", "14:00"), ("14:00", "15:00")], 1)}
STATUSES = {"Present": "Present", "Absent": "Absent", "Late": "Late", "Excused": "Leave"}


def _classes():
    """Active students grouped by program and semester. Returns {label: [students]}."""
    term = semesters()
    # Teachers may mark any active student, as before.
    query = select(Student).where(Student.status == "Active").order_by(Student.student_no)
    groups = {"All active students": session().scalars(query).all()}
    for s in groups["All active students"]:
        if s.program:
            label = f"{s.program}, Semester {term[s.id]}" if s.id in term else s.program
            groups.setdefault(label, []).append(s)
    return groups


def _day(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return today()


@bp.get("/attendance")
@page("attendance")
def register():
    db = session()
    if g.user.role not in STAFF + ("second_admin", "super_admin"):
        mine = [s.id for s in visible_students()]
        query = select(Attendance.attendance_date, Course.code, Course.title, Attendance.status).join(
            Course, Attendance.course_id == Course.id).where(Attendance.student_id.in_(mine)).order_by(Attendance.attendance_date.desc())
        rows = [(d, code, title, STATUSES.get(s, s)) for d, code, title, s in db.execute(query.limit(300)).all()]
        return render_template("list.html", active="attendance", title="My Attendance", subtitle="Class attendance record",
                               headers=["Date", "Code", "Subject", "Status"], rows=rows)
    groups, courses = _classes(), visible_courses()
    label = request.args.get("class") if request.args.get("class") in groups else next(iter(list(groups)[1:]), "All active students")
    course = next((c for c in courses if c.id == request.args.get("course", type=int)), courses[0] if courses else None)
    day = _day(request.args.get("date"))
    period = request.args.get("period", 1, type=int)
    period = period if period in PERIODS else 1
    roster = []
    if course:
        saved = {a.student_id: a.status for a in db.scalars(select(Attendance).where(
            Attendance.course_id == course.id, Attendance.attendance_date == day).order_by(Attendance.id)).all()}
        history = db.scalars(select(Attendance).where(Attendance.course_id == course.id)).all()
        for s in groups[label]:
            month = rate([a.status for a in history if a.student_id == s.id and a.attendance_date.strftime("%Y%m") == day.strftime("%Y%m")])
            roster.append(dict(student=s, status=saved.get(s.id, "Present"), month=month))
        stored = db.scalar(select(RegisterPeriod).where(RegisterPeriod.course_id == course.id, RegisterPeriod.attendance_date == day))
        if stored and "period" not in request.args:
            period = stored.period
    log = db.execute(select(Attendance.attendance_date, Student.student_no, Student.full_name, Course.code, Attendance.status)
                     .join(Student, Attendance.student_id == Student.id).join(Course, Attendance.course_id == Course.id)
                     .where(Course.id.in_([c.id for c in courses]))
                     .order_by(Attendance.attendance_date.desc(), Student.student_no).limit(300)).all()
    log = [(d, no, name, code, STATUSES.get(s, s)) for d, no, name, code, s in log]
    return render_template("attendance.html", log=log, groups=groups, label=label, courses=courses, course=course, day=day,
                           period=period, periods=PERIODS, statuses=STATUSES, roster=roster)


@bp.post("/attendance")
@page("attendance", STAFF)
def submit():
    db = session()
    course = next((c for c in visible_courses() if c.id == number("course")), None) or abort(403)
    day, period, label = _day(text("date")), number("period", 1), text("class")
    students = _classes().get(label) or abort(400)
    for s in students:
        status = request.form.get(f"status_{s.id}")
        if status not in STATUSES:
            continue
        rows = db.scalars(select(Attendance).where(Attendance.student_id == s.id, Attendance.course_id == course.id,
                                                   Attendance.attendance_date == day)).all()
        for row in rows:
            row.status, row.recorded_by = status, g.user.id
        if not rows:
            db.add(Attendance(student_id=s.id, course_id=course.id, attendance_date=day, status=status, recorded_by=g.user.id))
    stored = db.scalar(select(RegisterPeriod).where(RegisterPeriod.course_id == course.id, RegisterPeriod.attendance_date == day))
    if stored:
        stored.period = period
    else:
        db.add(RegisterPeriod(course_id=course.id, attendance_date=day, period=period))
    audit("attendance_recorded", f"{course.code}, {day}, {len(students)} students")
    db.commit()
    return done("attendance.register", f"Register saved for {len(students)} students.",
                **{"class": label, "course": course.id, "date": day.isoformat(), "period": period})
