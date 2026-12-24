"""Fill a LOCAL SQLite database with sample data to preview the design. Never runs on a live database."""
import secrets
from datetime import timedelta

from cms import config
from cms.db import SessionLocal, init_db
from cms.models import (Attendance, Course, ExamResult, FeeRecord, Student, StudentProfile, User)
from cms.security import ph

if not config.DATABASE_URL.startswith("sqlite"):
    raise SystemExit("Refusing to add sample data to a live database.")
init_db()
with SessionLocal() as db:
    if db.query(Student).count():
        raise SystemExit("The database already has students; nothing added.")
    demo = User(username="demo", full_name="Demo Admin", role="super_admin", department="Administration",
                password_hash=ph.hash(secrets.token_urlsafe(24)))
    teacher = User(username="demo.teacher", full_name="Prof. Tariq", role="teacher", department="Computer Science",
                   password_hash=ph.hash(secrets.token_urlsafe(24)))
    db.add_all([demo, teacher])
    db.flush()
    subjects = [("CS201", "Data Structures", 4), ("CS202", "Object Oriented Programming", 4),
                ("MT102", "Calculus II", 3), ("CS203", "Digital Logic Design", 3), ("EN103", "Communication Skills", 3)]
    courses = [Course(code=c, title=t, credits=h, department="Computer Science", teacher_user_id=teacher.id) for c, t, h in subjects]
    db.add_all(courses)
    departments = ["Computer Science", "Computer Science", "Computer Science", "Mathematics", "Physics", "English", "Chemistry"]
    for i, department in enumerate(departments):
        s = Student(student_no=f"CS-30{i + 1}", full_name=f"Student {'ABCDEFG'[i]}", program="BS Computer Science",
                    department=department, academic_session="2025-2029")
        db.add(s)
        db.flush()
        db.add(StudentProfile(student_id=s.id, semester=3, fee_status="Paid"))
        for back in range(1, 13):
            absent = (i == 2 and back % 3 == 0) or (i == 6 and back % 4 == 0) or (i == back % 7)
            db.add(Attendance(student_id=s.id, course_id=courses[0].id, attendance_date=config.today() - timedelta(days=back),
                              status="Absent" if absent else "Present", recorded_by=teacher.id))
        for course, marks in zip(courses[1:], (74, 66, 81, 71)):
            db.add(ExamResult(student_id=s.id, course_id=course.id, semester=2, marks=marks, status="Approved", entered_by=teacher.id))
        db.add(FeeRecord(student_id=s.id, description="Semester Tuition Fee", amount=5000,
                         paid_amount=0 if i == 3 else 5000, status="Unpaid" if i == 3 else "Paid"))
    db.commit()
print("Sample data added. Start with DEMO_MODE=1 and use the Demo Mode link.")
