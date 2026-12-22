"""Fictional demonstration data. Loads only into a database without students."""
from datetime import timedelta

from sqlalchemy import select, func

from . import services as sv, assistant
from .db import today
from .models import Student, Department, Programme, AcademicSession
from .permissions import require, Invalid, ROLES

def load(db, actor_id, password):
    require(db, actor_id, "system.manage")
    if db.scalar(select(func.count()).select_from(Student)):
        raise Invalid("Sample data loads only when there are no students.")
    dept = "Computer Science"
    sv.add_structure(db, actor_id, Department, dept)
    sv.add_structure(db, actor_id, Programme, "BS Computer Science", department=dept)
    sv.add_structure(db, actor_id, AcademicSession, "2026-2030")
    u = {}
    for role in ROLES[1:]:
        u[role] = sv.create_user(db, actor_id, f"demo.{role}", f"Demo {role.replace('_', ' ').title()}", role, password, department=dept)
        u[role].must_change_password = False  # fictional accounts for demonstrations only
    db.flush()
    students = [sv.save_student(db, actor_id, student_no=f"DEMO-{i:03d}", full_name=f"Sample Student {i}", program="BS Computer Science",
                                department=dept, academic_session="2026-2030", class_section="A", semester="1", status="Active",
                                user_id=u["student"].id if i == 1 else None) for i in range(1, 6)]
    link = sv.request_parent_link(db, actor_id, u["parent"].id, students[0].id, "Father", "Sample data")
    sv.decide_parent_link(db, actor_id, link.id, "approved")
    course = sv.save_course(db, actor_id, code="CS-101", title="Programming Fundamentals", department=dept,
                            program="BS Computer Science", term="Spring", credits=3, contact_hours=4, teacher_user_id=u["teacher"].id)
    sv.set_enrollment(db, actor_id, course.id, [s.id for s in students])
    for back in range(3):
        sv.record_attendance(db, u["teacher"].id, course.id, today() - timedelta(days=back),
                             {s.id: ("Absent" if (i + back) % 4 == 3 else "Present") for i, s in enumerate(students)})
    exam = sv.create_exam(db, u["teacher"].id, course.id, "Sample Final", today(), [("Midterm", 30), ("Final", 70)])
    mid, fin = sv.components(db, exam.id)
    sv.save_marks(db, u["teacher"].id, exam.id, {**{(s.id, mid.id): 15 + i * 3 for i, s in enumerate(students)},
                                                 **{(s.id, fin.id): 35 + i * 7 for i, s in enumerate(students)}})
    sv.submit_exam(db, u["teacher"].id, exam.id)
    sv.review_exam(db, u["hod"].id, exam.id, True)
    sv.review_exam(db, actor_id, exam.id, True)
    for s in students:
        f = sv.issue_fee(db, actor_id, s.id, "Semester tuition fee (sample)", 12000, today() + timedelta(days=30), "Tuition")
    sv.record_payment(db, actor_id, f.id, 5000, "Cash", today())
    sv.add_book(db, actor_id, "DEMO-B1", "Introduction to Algorithms", "Cormen et al.", "Computer Science", 3)
    room = sv.save_room(db, actor_id, "Sample Hostel", "101", 3)
    sv.allocate(db, actor_id, students[0].id, room.id)
    sv.save_announcement(db, actor_id, "Welcome to the pilot", "This portal currently holds sample data only.", "Everyone")
    doc = assistant.add_document(db, actor_id, "Sample library rules (fictional)",
                                 "Library books are issued for 14 days. A fine applies to each day a library book is overdue. "
                                 "This is fictional text for demonstration.")
    assistant.set_approved(db, actor_id, doc.id, True)
