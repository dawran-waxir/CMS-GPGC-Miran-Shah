"""Database tables. Original MVP tables keep their names and columns."""
from datetime import date, datetime
from sqlalchemy import String, Integer, Boolean, Date, DateTime, ForeignKey, Text, Float, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    pass

def pk():
    return mapped_column(Integer, primary_key=True)

def fk(target, **kw):
    return mapped_column(ForeignKey(target), index=True, **kw)

def s(length, default=""):
    return mapped_column(String(length), default=default)

def stamp():
    return mapped_column(DateTime, default=datetime.utcnow)

# ---------- identity ----------
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = pk()
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    full_name: Mapped[str] = s(160)
    email: Mapped[str] = s(180)
    role: Mapped[str] = mapped_column(String(30), index=True)
    department: Mapped[str] = s(120)
    password_hash: Mapped[str] = s(255)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = stamp()
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)
    session_version: Mapped[int] = mapped_column(Integer, default=1)
    totp_secret: Mapped[str] = s(64)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    totp_last_step: Mapped[int] = mapped_column(Integer, default=0)

class RolePermission(Base):
    """Super Admin overrides of the default permission matrix."""
    __tablename__ = "role_permissions"
    __table_args__ = (UniqueConstraint("role", "permission"),)
    id: Mapped[int] = pk()
    role: Mapped[str] = s(30)
    permission: Mapped[str] = s(60)
    allowed: Mapped[bool] = mapped_column(Boolean, default=True)

class LoginEvent(Base):
    __tablename__ = "login_events"
    id: Mapped[int] = pk()
    username: Mapped[str] = mapped_column(String(80), index=True)
    success: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = stamp()

class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"
    id: Mapped[int] = pk()
    user_id: Mapped[int] = fk("users.id")
    token_hash: Mapped[str] = s(64)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used: Mapped[bool] = mapped_column(Boolean, default=False)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = pk()
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = s(120)
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = stamp()
    target: Mapped[str] = s(80)
    outcome: Mapped[str] = s(20, "success")

class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = s(200)

# ---------- institution and people ----------
class Department(Base):
    __tablename__ = "departments"
    id: Mapped[int] = pk()
    name: Mapped[str] = mapped_column(String(120), unique=True)

class Programme(Base):
    __tablename__ = "programmes"
    id: Mapped[int] = pk()
    name: Mapped[str] = mapped_column(String(120), unique=True)
    department: Mapped[str] = s(120)

class AcademicSession(Base):
    __tablename__ = "academic_sessions"
    id: Mapped[int] = pk()
    name: Mapped[str] = mapped_column(String(60), unique=True)

class StaffProfile(Base):
    __tablename__ = "staff_profiles"
    id: Mapped[int] = pk()
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    designation: Mapped[str] = s(120)
    employment_status: Mapped[str] = s(30, "Active")
    phone: Mapped[str] = s(40)
    address: Mapped[str] = s(200)
    joining_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    responsibilities: Mapped[str] = mapped_column(Text, default="")
    hr_notes: Mapped[str] = mapped_column(Text, default="")

class Student(Base):
    __tablename__ = "students"
    id: Mapped[int] = pk()
    student_no: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    full_name: Mapped[str] = s(160)
    program: Mapped[str] = s(120)
    department: Mapped[str] = mapped_column(String(120), default="", index=True)
    academic_session: Mapped[str] = s(60)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    parent_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)  # legacy
    status: Mapped[str] = s(30, "Active")
    created_at: Mapped[datetime] = stamp()
    class_section: Mapped[str] = s(60)
    semester: Mapped[str] = s(30)
    guardian_name: Mapped[str] = s(160)
    guardian_phone: Mapped[str] = s(40)
    admission_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    document_notes: Mapped[str] = s(300)

class ParentLink(Base):
    __tablename__ = "student_guardian_links"
    __table_args__ = (UniqueConstraint("parent_user_id", "student_id"),)
    id: Mapped[int] = pk()
    parent_user_id: Mapped[int] = fk("users.id")
    student_id: Mapped[int] = fk("students.id")
    relationship_type: Mapped[str] = s(40)
    evidence: Mapped[str] = s(300)
    status: Mapped[str] = s(20, "pending")  # pending, approved, suspended, revoked
    decided_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = stamp()

# ---------- academics ----------
class Course(Base):
    __tablename__ = "courses"
    id: Mapped[int] = pk()
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    title: Mapped[str] = s(180)
    department: Mapped[str] = s(120)
    program: Mapped[str] = s(120)
    teacher_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    term: Mapped[str] = s(60)
    credits: Mapped[int] = mapped_column(Integer, default=3)
    contact_hours: Mapped[int] = mapped_column(Integer, default=3)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)

class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("student_id", "course_id"),)
    id: Mapped[int] = pk()
    student_id: Mapped[int] = fk("students.id")
    course_id: Mapped[int] = fk("courses.id")

class Attendance(Base):
    __tablename__ = "attendance"
    id: Mapped[int] = pk()
    student_id: Mapped[int] = fk("students.id")
    course_id: Mapped[int] = fk("courses.id")
    attendance_date: Mapped[date] = mapped_column(Date, default=date.today)
    status: Mapped[str] = s(20, "Present")
    recorded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = stamp()

class AttendanceCorrection(Base):
    __tablename__ = "attendance_corrections"
    id: Mapped[int] = pk()
    attendance_id: Mapped[int] = fk("attendance.id")
    requested_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    new_status: Mapped[str] = s(20)
    reason: Mapped[str] = s(300)
    status: Mapped[str] = s(20, "pending")
    decided_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = stamp()

class Exam(Base):
    __tablename__ = "exams"
    id: Mapped[int] = pk()
    course_id: Mapped[int] = fk("courses.id")
    title: Mapped[str] = s(160)
    exam_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = s(20, "draft")  # draft, submitted, recommended, published
    submitted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    recommended_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)

class ExamComponent(Base):
    __tablename__ = "assessment_components"
    id: Mapped[int] = pk()
    exam_id: Mapped[int] = fk("exams.id")
    name: Mapped[str] = s(80)
    max_marks: Mapped[float] = mapped_column(Float, default=100)

class MarkEntry(Base):
    __tablename__ = "mark_entries"
    __table_args__ = (UniqueConstraint("component_id", "student_id"),)
    id: Mapped[int] = pk()
    component_id: Mapped[int] = fk("assessment_components.id")
    student_id: Mapped[int] = fk("students.id")
    marks: Mapped[float] = mapped_column(Float)

class ResultEvent(Base):
    __tablename__ = "result_approvals"
    id: Mapped[int] = pk()
    exam_id: Mapped[int] = fk("exams.id")
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = s(30)
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = stamp()

# ---------- finance ----------
class FeeCategory(Base):
    __tablename__ = "fee_categories"
    id: Mapped[int] = pk()
    name: Mapped[str] = mapped_column(String(80), unique=True)

class FeeRecord(Base):
    __tablename__ = "fee_records"
    id: Mapped[int] = pk()
    student_id: Mapped[int] = fk("students.id")
    description: Mapped[str] = s(160)
    amount: Mapped[float] = mapped_column(Float, default=0)
    paid_amount: Mapped[float] = mapped_column(Float, default=0)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = s(30, "Unpaid")
    created_at: Mapped[datetime] = stamp()
    category: Mapped[str] = s(80)
    concession: Mapped[float] = mapped_column(Float, default=0)

class Payment(Base):
    __tablename__ = "payment_records"
    id: Mapped[int] = pk()
    fee_id: Mapped[int] = fk("fee_records.id")
    receipt_no: Mapped[str | None] = mapped_column(String(40), unique=True, nullable=True)
    amount: Mapped[float] = mapped_column(Float)
    method: Mapped[str] = s(30, "Cash")
    paid_on: Mapped[date] = mapped_column(Date)
    received_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    voided: Mapped[bool] = mapped_column(Boolean, default=False)
    void_reason: Mapped[str] = s(200)
    created_at: Mapped[datetime] = stamp()

class FeeAdjustment(Base):
    __tablename__ = "fee_adjustments"
    id: Mapped[int] = pk()
    fee_id: Mapped[int] = fk("fee_records.id")
    amount: Mapped[float] = mapped_column(Float)
    reason: Mapped[str] = s(300)
    authorised_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = stamp()

# ---------- library ----------
class Book(Base):
    __tablename__ = "books"
    id: Mapped[int] = pk()
    accession_no: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    title: Mapped[str] = s(200)
    author: Mapped[str] = s(160)
    category: Mapped[str] = s(100)
    total_copies: Mapped[int] = mapped_column(Integer, default=1)
    available_copies: Mapped[int] = mapped_column(Integer, default=1)

class BookCopy(Base):
    __tablename__ = "book_copies"
    id: Mapped[int] = pk()
    book_id: Mapped[int] = fk("books.id")
    copy_no: Mapped[str] = mapped_column(String(80), unique=True)
    status: Mapped[str] = s(20, "available")  # available, issued, lost, withdrawn

class Loan(Base):
    __tablename__ = "library_loans"
    id: Mapped[int] = pk()
    copy_id: Mapped[int] = fk("book_copies.id")
    borrower_id: Mapped[int] = fk("users.id")
    issued_on: Mapped[date] = mapped_column(Date)
    due_on: Mapped[date] = mapped_column(Date)
    returned_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    fine: Mapped[float] = mapped_column(Float, default=0)
    fine_paid: Mapped[bool] = mapped_column(Boolean, default=False)

# ---------- hostel ----------
class HostelRoom(Base):
    __tablename__ = "hostel_rooms"
    id: Mapped[int] = pk()
    hostel_name: Mapped[str] = s(120)
    room_no: Mapped[str] = s(40)
    capacity: Mapped[int] = mapped_column(Integer, default=1)
    occupied: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = s(30, "Available")

class Allocation(Base):
    __tablename__ = "hostel_allocations"
    id: Mapped[int] = pk()
    student_id: Mapped[int] = fk("students.id")
    room_id: Mapped[int] = fk("hostel_rooms.id")
    bed_no: Mapped[int] = mapped_column(Integer)
    check_in: Mapped[date] = mapped_column(Date)
    check_out: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_reason: Mapped[str] = s(60)

# ---------- communication and AI ----------
class Announcement(Base):
    __tablename__ = "announcements"
    id: Mapped[int] = pk()
    title: Mapped[str] = s(180)
    body: Mapped[str] = mapped_column(Text)
    audience: Mapped[str] = s(40, "Everyone")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = stamp()
    published: Mapped[bool] = mapped_column(Boolean, default=True)
    department: Mapped[str] = s(120)
    category: Mapped[str] = s(40, "General")
    publish_on: Mapped[date | None] = mapped_column(Date, nullable=True)

class AnnouncementRead(Base):
    __tablename__ = "notification_reads"
    __table_args__ = (UniqueConstraint("announcement_id", "user_id"),)
    id: Mapped[int] = pk()
    announcement_id: Mapped[int] = fk("announcements.id")
    user_id: Mapped[int] = fk("users.id")

class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"
    id: Mapped[int] = pk()
    title: Mapped[str] = s(200)
    content: Mapped[str] = mapped_column(Text)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = stamp()

class AssistantQueryLog(Base):
    """Deliberately stores no question or answer text."""
    __tablename__ = "assistant_query_logs"
    id: Mapped[int] = pk()
    user_id: Mapped[int] = fk("users.id")
    outcome: Mapped[str] = s(30)
    sources: Mapped[str] = s(300)
    created_at: Mapped[datetime] = stamp()
