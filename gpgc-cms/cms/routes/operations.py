"""Fees, library and hostel."""
from datetime import date

from flask import Blueprint, g, render_template
from sqlalchemy import select

from ..config import today
from ..db import session
from ..models import Book, FeeRecord, HostelRoom, Student
from ..security import ADMINS, audit, page
from ..services import visible_students
from . import done, number, text

bp = Blueprint("operations", __name__)


@bp.get("/fees")
@page("fees")
def fees():
    students = {s.id: s for s in visible_students()}
    rows = [(students[f.student_id].student_no, students[f.student_id].full_name, f.description, f"{f.amount:,.0f}",
             f"{f.paid_amount:,.0f}", f"{f.amount - f.paid_amount:,.0f}", f.status)
            for f in session().scalars(select(FeeRecord).order_by(FeeRecord.created_at.desc())).all() if f.student_id in students]
    return render_template("fees.html", rows=rows, students=students.values())


@bp.post("/fees")
@page("fees", ADMINS)
def add_fee():
    student = session().get(Student, number("student"))
    if not student:
        return done("operations.fees", "Choose a student.", "error")
    amount, paid = number("amount", 0, float), number("paid", 0, float)
    try:
        due = date.fromisoformat(text("due"))
    except ValueError:
        due = today()
    status = "Paid" if paid >= amount else ("Partial" if paid > 0 else "Unpaid")
    session().add(FeeRecord(student_id=student.id, description=text("description"), amount=amount,
                            paid_amount=paid, due_date=due, status=status))
    audit("fee_record_created", student.student_no)
    session().commit()
    return done("operations.fees", "Record saved.")


@bp.get("/library")
@page("library")
def library():
    rows = [(b.accession_no, b.title, b.author, b.category, b.total_copies, b.available_copies)
            for b in session().scalars(select(Book).order_by(Book.title)).all()]
    return render_template("library.html", rows=rows)


@bp.post("/library")
@page("library", ADMINS + ("librarian",))
def add_book():
    accession, title = text("accession"), text("title")
    if not accession or not title:
        return done("operations.library", "Accession number and title are required.", "error")
    if session().scalar(select(Book).where(Book.accession_no == accession)):
        return done("operations.library", "Accession number already exists.", "error")
    copies = max(number("copies", 1), 1)
    session().add(Book(accession_no=accession, title=title, author=text("author"), category=text("category"),
                       total_copies=copies, available_copies=copies))
    audit("book_created", accession)
    session().commit()
    return done("operations.library", "Book added to catalog.")


@bp.get("/hostel")
@page("hostel")
def hostel():
    rows = [(r.hostel_name, r.room_no, r.capacity, r.occupied, r.capacity - r.occupied, r.status)
            for r in session().scalars(select(HostelRoom).order_by(HostelRoom.hostel_name)).all()]
    return render_template("hostel.html", rows=rows)


@bp.post("/hostel")
@page("hostel", ADMINS + ("hostel_warden",))
def add_room():
    name, room = text("hostel"), text("room")
    if not name or not room:
        return done("operations.hostel", "Hostel name and room number are required.", "error")
    session().add(HostelRoom(hostel_name=name, room_no=room, capacity=max(number("capacity", 2), 1), occupied=number("occupied")))
    audit("hostel_room_created", f"{name}/{room}")
    session().commit()
    return done("operations.hostel", "Room registered.")
