"""Business rules. Every function takes (db, actor_id, ...) and checks permission and data scope itself."""
import csv, io, json, re
from datetime import date, datetime, timedelta
from html import escape

from sqlalchemy import select, func, delete

from .db import now, today, local
from .models import *  # noqa: F401,F403
from .permissions import (ADM, ROLES, ROLE_LABELS, PERMISSIONS, FIXED, Denied, Invalid, require, require_student,
                          require_course, student_ids, course_ids, permissions_for, audit)
from .auth import ph, check_password_rules

ATT_STATUSES = ["Present", "Absent", "Late", "Excused"]
DEFAULTS = {"loan_days": "14", "fine_per_day": "5", "max_loans": "3", "attendance_back_days": "3",
            "attendance_threshold": "75", "pass_percent": "40"}

def setting(db, key):
    row = db.get(Setting, key)
    return float(row.value if row else DEFAULTS[key])

def save_settings(db, actor_id, values):
    require(db, actor_id, "system.manage")
    for key, value in values.items():
        if key not in DEFAULTS or float(value) < 0:
            raise Invalid("Invalid setting.")
        db.merge(Setting(key=key, value=str(value)))
    audit(db, actor_id, "settings_changed", values)

def need(*values):
    if not all(str(v or "").strip() for v in values):
        raise Invalid("Please fill in all required fields.")

def money(x):
    return round(float(x or 0), 2)

def get(db, model, ident):
    row = db.get(model, ident) if ident is not None else None
    if row is None:
        raise Invalid("Record not found.")
    return row

# ================= accounts and permissions =================
def _guard_account(actor, role, target=None):
    privileged = ("super_admin", "second_admin")
    if actor.role != "super_admin" and (role in privileged or (target and target.role in privileged)):
        raise Denied("Only a Super Admin can manage administrator accounts.")

def create_user(db, actor_id, username, full_name, role, password, email="", department=""):
    actor = require(db, actor_id, "users.manage")
    username = username.strip().lower()
    need(username, full_name)
    if role not in ROLES:
        raise Invalid("Unknown role.")
    _guard_account(actor, role)
    if not re.fullmatch(r"[a-z0-9._-]{3,80}", username):
        raise Invalid("Username: 3 or more letters, numbers, dot, dash or underscore.")
    check_password_rules(password, username)
    if db.scalar(select(User).where(User.username == username)):
        raise Invalid("Username already exists.")
    user = User(username=username, full_name=full_name.strip(), email=email.strip(), role=role,
                department=department.strip(), password_hash=ph.hash(password), must_change_password=True)
    db.add(user); db.flush()
    audit(db, actor_id, "user_created", f"{username} as {role}", f"user:{user.id}")
    return user

def update_user(db, actor_id, user_id, full_name, role, department, email, active, reset_mfa=False):
    actor = require(db, actor_id, "users.manage")
    user = get(db, User, user_id)
    _guard_account(actor, role, user)
    need(full_name)
    if role not in ROLES:
        raise Invalid("Unknown role.")
    if user.id == actor_id and (role != user.role or not active):
        raise Invalid("You cannot change your own role or deactivate yourself.")
    before = f"{user.role}/{'active' if user.active else 'inactive'}"
    if (role, active) != (user.role, user.active):
        user.session_version = (user.session_version or 1) + 1
    user.full_name, user.role, user.department, user.email, user.active = full_name.strip(), role, department.strip(), email.strip(), active
    if reset_mfa:
        user.mfa_enabled, user.totp_secret = False, ""
    audit(db, actor_id, "user_updated", f"{user.username}: {before} -> {role}/{'active' if active else 'inactive'}{' (MFA reset)' if reset_mfa else ''}", f"user:{user.id}")

def set_permission(db, actor_id, role, permission, allowed):
    require(db, actor_id, "roles.manage")
    if permission in FIXED or permission not in PERMISSIONS or role not in ROLES or role == "super_admin":
        raise Invalid("That permission cannot be changed.")
    if allowed and role != "second_admin" and role not in PERMISSIONS[permission][1]:
        raise Invalid("Only the Second Admin can be given extra permissions. Other roles can only have defaults removed or restored.")
    row = db.scalar(select(RolePermission).where(RolePermission.role == role, RolePermission.permission == permission))
    if row:
        row.allowed = allowed
    else:
        db.add(RolePermission(role=role, permission=permission, allowed=allowed))
    audit(db, actor_id, "permission_changed", f"{role}: {permission} = {allowed}", f"role:{role}")

# ================= structure, students, staff, parents =================
def add_structure(db, actor_id, model, name, **extra):
    require(db, actor_id, "structure.manage")
    name = name.strip(); need(name)
    if db.scalar(select(model).where(model.name == name)):
        raise Invalid("That name already exists.")
    db.add(model(name=name, **extra))
    audit(db, actor_id, "structure_added", f"{model.__tablename__}: {name}")

STUDENT_FIELDS = ["student_no", "full_name", "program", "department", "academic_session", "class_section", "semester",
                  "guardian_name", "guardian_phone", "admission_date", "document_notes", "status", "user_id"]
STUDENT_STATUSES = ["Active", "On Leave", "Graduated", "Withdrawn", "Archived"]

def save_student(db, actor_id, student_id=None, **data):
    require(db, actor_id, "students.manage")
    data = {k: (v.strip() if isinstance(v, str) else v) for k, v in data.items() if k in STUDENT_FIELDS}
    student = get(db, Student, student_id) if student_id else Student()
    for k, v in data.items():
        setattr(student, k, v)
    need(student.student_no, student.full_name)
    dup = db.scalar(select(Student).where(Student.student_no == student.student_no, Student.id != (student_id or 0)))
    if dup:
        raise Invalid("Roll number already exists.")
    if student.user_id:
        account = get(db, User, student.user_id)
        if account.role != "student":
            raise Invalid("Only a student account can be linked to a student profile.")
        other = db.scalar(select(Student).where(Student.user_id == student.user_id, Student.id != (student_id or 0)))
        if other:
            raise Invalid("That login is already linked to another student.")
    db.add(student); db.flush()
    audit(db, actor_id, "student_updated" if student_id else "student_created", student.student_no, f"student:{student.id}")
    return student

def list_students(db, actor_id):
    user = require(db, actor_id, "students.view")
    return db.scalars(select(Student).where(Student.id.in_(student_ids(db, user))).order_by(Student.full_name)).all()

def request_parent_link(db, actor_id, parent_id, student_id, relationship_type, evidence):
    require(db, actor_id, "parents.link")
    parent = get(db, User, parent_id); get(db, Student, student_id)
    if parent.role != "parent":
        raise Invalid("Choose an account with the Parent role.")
    need(relationship_type, evidence)
    link = db.scalar(select(ParentLink).where(ParentLink.parent_user_id == parent_id, ParentLink.student_id == student_id))
    if link and link.status == "approved":
        raise Invalid("This link is already approved.")
    link = link or ParentLink(parent_user_id=parent_id, student_id=student_id)
    link.relationship_type, link.evidence, link.status = relationship_type.strip(), evidence.strip(), "pending"
    db.add(link); db.flush()
    audit(db, actor_id, "parent_link_requested", f"parent {parent_id}, student {student_id}", f"link:{link.id}")
    return link

def decide_parent_link(db, actor_id, link_id, status):
    require(db, actor_id, "parents.link")
    link = get(db, ParentLink, link_id)
    if status not in ("approved", "suspended", "revoked"):
        raise Invalid("Unknown status.")
    link.status, link.decided_by = status, actor_id
    audit(db, actor_id, f"parent_link_{status}", target=f"link:{link.id}")

def migrate_legacy_parent_links(db):
    """Carry over parent_user_id links set directly in the old MVP, once."""
    for st_ in db.scalars(select(Student).where(Student.parent_user_id.is_not(None))):
        parent = db.get(User, st_.parent_user_id)
        if parent and parent.role == "parent":
            if not db.scalar(select(ParentLink).where(ParentLink.parent_user_id == parent.id, ParentLink.student_id == st_.id)):
                db.add(ParentLink(parent_user_id=parent.id, student_id=st_.id, relationship_type="Guardian",
                                  evidence="Carried over from MVP; please verify", status="approved"))
        st_.parent_user_id = None

def save_staff(db, actor_id, user_id, **data):
    require(db, actor_id, "staff.manage")
    account = get(db, User, user_id)
    if account.role in ("student", "parent"):
        raise Invalid("Students and parents do not have staff records.")
    row = db.scalar(select(StaffProfile).where(StaffProfile.user_id == user_id)) or StaffProfile(user_id=user_id)
    for k in ("designation", "employment_status", "phone", "address", "joining_date", "responsibilities", "hr_notes"):
        if k in data:
            setattr(row, k, data[k])
    db.add(row)
    audit(db, actor_id, "staff_record_saved", account.username, f"user:{user_id}")

def update_own_contact(db, actor_id, phone, address):
    require(db, actor_id, "staff.self")
    row = db.scalar(select(StaffProfile).where(StaffProfile.user_id == actor_id)) or StaffProfile(user_id=actor_id)
    row.phone, row.address = phone.strip(), address.strip()
    db.add(row)
    audit(db, actor_id, "own_contact_updated", target=f"user:{actor_id}")

# ================= courses and attendance =================
def save_course(db, actor_id, course_id=None, **data):
    user = require(db, actor_id, "courses.manage")
    course = get(db, Course, course_id) if course_id else Course()
    if user.role == "hod":
        if not user.department or (course_id and course.department != user.department):
            raise Denied("HODs manage courses of their own department only.")
        data["department"] = user.department
    for k in ("code", "title", "department", "program", "term", "credits", "contact_hours", "teacher_user_id", "archived"):
        if k in data:
            setattr(course, k, data[k])
    course.code = (course.code or "").strip().upper()
    need(course.code, course.title)
    if db.scalar(select(Course).where(Course.code == course.code, Course.id != (course_id or 0))):
        raise Invalid("Course code already exists.")
    if course.teacher_user_id and get(db, User, course.teacher_user_id).role != "teacher":
        raise Invalid("The instructor must be a Teacher account.")
    db.add(course); db.flush()
    audit(db, actor_id, "course_saved", course.code, f"course:{course.id}")
    return course

def set_enrollment(db, actor_id, course_id, chosen):
    user = require(db, actor_id, "courses.manage")
    require_course(db, user, course_id)
    current = {e.student_id: e for e in db.scalars(select(Enrollment).where(Enrollment.course_id == course_id))}
    chosen = set(chosen)
    for sid in chosen - set(current):
        student = get(db, Student, sid)
        if user.role == "hod" and student.department != user.department:
            raise Denied("That student is outside your department.")
        db.add(Enrollment(course_id=course_id, student_id=sid))
    for sid in set(current) - chosen:
        db.delete(current[sid])
    audit(db, actor_id, "enrolment_updated", f"+{len(chosen - set(current))} -{len(set(current) - chosen)}", f"course:{course_id}")

def enrolled(db, course_id):
    return db.scalars(select(Student).join(Enrollment, Enrollment.student_id == Student.id)
                      .where(Enrollment.course_id == course_id).order_by(Student.full_name)).all()

def record_attendance(db, actor_id, course_id, day, statuses):
    """Class-wise register. statuses = {student_id: status}. Saved marks change only by correction."""
    user = require(db, actor_id, "attendance.record")
    require_course(db, user, course_id)
    if day > today():
        raise Invalid("Attendance cannot be recorded for a future date.")
    if user.role == "teacher" and day < today() - timedelta(days=int(setting(db, "attendance_back_days"))):
        raise Invalid("That date is too old. Ask your HOD or an administrator.")
    allowed = {x.id for x in enrolled(db, course_id) if x.status == "Active"}
    done = set(db.scalars(select(Attendance.student_id).where(Attendance.course_id == course_id, Attendance.attendance_date == day)))
    saved = 0
    for sid, status in statuses.items():
        if sid not in allowed or status not in ATT_STATUSES:
            raise Invalid("Register contains a student or status that is not allowed for this course.")
        if sid not in done:
            db.add(Attendance(student_id=sid, course_id=course_id, attendance_date=day, status=status, recorded_by=actor_id))
            saved += 1
    if not saved:
        raise Invalid("Attendance for this date is already saved. Use a correction request to change it.")
    audit(db, actor_id, "attendance_recorded", f"{saved} students on {day}", f"course:{course_id}")
    return saved

def list_attendance(db, actor_id, start=None, end=None, course_id=None):
    user = require(db, actor_id, "attendance.view")
    q = (select(Attendance, Student, Course).join(Student, Attendance.student_id == Student.id)
         .join(Course, Attendance.course_id == Course.id)
         .where(Attendance.student_id.in_(student_ids(db, user))).order_by(Attendance.attendance_date.desc(), Student.full_name))
    if user.role == "teacher":
        q = q.where(Attendance.course_id.in_(course_ids(db, user)))
    if start: q = q.where(Attendance.attendance_date >= start)
    if end: q = q.where(Attendance.attendance_date <= end)
    if course_id: q = q.where(Attendance.course_id == course_id)
    return db.execute(q).all()

def attendance_summary(db, actor_id, start=None, end=None):
    limit = setting(db, "attendance_threshold")
    totals = {}
    for a, stu, c in list_attendance(db, actor_id, start, end):
        t = totals.setdefault((stu.student_no, stu.full_name, c.code), dict.fromkeys(ATT_STATUSES, 0))
        t[a.status] = t.get(a.status, 0) + 1
    out = []
    for (no, name, code), t in sorted(totals.items()):
        counted = t["Present"] + t["Late"] + t["Absent"]  # Excused classes are not counted
        pct = round(100 * (t["Present"] + t["Late"]) / counted, 1) if counted else None
        out.append({"Roll No": no, "Student": name, "Course": code, **t, "Attendance %": pct,
                    "Alert": "Below threshold" if pct is not None and pct < limit else ""})
    return out

def request_correction(db, actor_id, attendance_id, new_status, reason):
    user = require(db, actor_id, "attendance.view")
    row = get(db, Attendance, attendance_id)
    require_student(db, user, row.student_id)
    if user.role == "teacher":
        require_course(db, user, row.course_id)
    if user.role == "parent":
        raise Denied("Parents have view-only access.")
    need(reason)
    if new_status not in ATT_STATUSES or new_status == row.status:
        raise Invalid("Choose a different status.")
    if db.scalar(select(AttendanceCorrection).where(AttendanceCorrection.attendance_id == row.id, AttendanceCorrection.status == "pending")):
        raise Invalid("A correction is already waiting for this entry.")
    db.add(AttendanceCorrection(attendance_id=row.id, requested_by=actor_id, new_status=new_status, reason=reason.strip()))
    audit(db, actor_id, "correction_requested", f"{row.status} -> {new_status}", f"attendance:{row.id}")

def pending_corrections(db, actor_id):
    user = require(db, actor_id, "attendance.approve")
    return db.execute(select(AttendanceCorrection, Attendance, Student, Course)
                      .join(Attendance, AttendanceCorrection.attendance_id == Attendance.id)
                      .join(Student, Attendance.student_id == Student.id).join(Course, Attendance.course_id == Course.id)
                      .where(AttendanceCorrection.status == "pending", Course.id.in_(course_ids(db, user)))).all()

def decide_correction(db, actor_id, correction_id, approve):
    user = require(db, actor_id, "attendance.approve")
    corr = get(db, AttendanceCorrection, correction_id)
    row = get(db, Attendance, corr.attendance_id)
    require_course(db, user, row.course_id)
    if corr.status != "pending":
        raise Invalid("Already decided.")
    if corr.requested_by == actor_id:
        raise Denied("Someone else must decide your own request.")
    old = row.status
    corr.status, corr.decided_by = ("approved" if approve else "rejected"), actor_id
    if approve:
        row.status = corr.new_status
    audit(db, actor_id, f"correction_{corr.status}", f"{old} -> {corr.new_status}", f"attendance:{row.id}")

# ================= examinations and results =================
def _event(db, exam, actor_id, action, note=""):
    db.add(ResultEvent(exam_id=exam.id, actor_id=actor_id, action=action, note=note))
    audit(db, actor_id, f"result_{action}", note[:300], f"exam:{exam.id}")

def create_exam(db, actor_id, course_id, title, exam_date, components):
    user = require(db, actor_id, "results.enter")
    require_course(db, user, course_id)
    need(title)
    clean = [(str(n).strip(), float(m)) for n, m in components if str(n or "").strip()]
    if not clean or any(not (0 < m <= 1000) for _, m in clean) or len({n for n, _ in clean}) != len(clean):
        raise Invalid("Add at least one component with a unique name and maximum marks above 0.")
    exam = Exam(course_id=course_id, title=title.strip(), exam_date=exam_date)
    db.add(exam); db.flush()
    db.add_all([ExamComponent(exam_id=exam.id, name=n, max_marks=m) for n, m in clean])
    _event(db, exam, actor_id, "created")
    return exam

def components(db, exam_id):
    return db.scalars(select(ExamComponent).where(ExamComponent.exam_id == exam_id).order_by(ExamComponent.id)).all()

def marks_map(db, exam_id):
    rows = db.scalars(select(MarkEntry).join(ExamComponent, MarkEntry.component_id == ExamComponent.id).where(ExamComponent.exam_id == exam_id))
    return {(m.student_id, m.component_id): m.marks for m in rows}

def list_exams(db, actor_id, statuses=None):
    user = require(db, actor_id, "results.view")
    q = select(Exam, Course).join(Course, Exam.course_id == Course.id).where(Course.id.in_(course_ids(db, user))).order_by(Exam.id.desc())
    if user.role in ("student", "parent"):
        q = q.where(Exam.status == "published")
    if statuses:
        q = q.where(Exam.status.in_(statuses))
    return db.execute(q).all()

def save_marks(db, actor_id, exam_id, entries):
    user = require(db, actor_id, "results.enter")
    exam = get(db, Exam, exam_id)
    require_course(db, user, exam.course_id)
    if exam.status != "draft":
        raise Invalid("Marks are locked after submission.")
    comps = {c.id: c for c in components(db, exam_id)}
    students = {x.id for x in enrolled(db, exam.course_id)}
    existing = {(m.student_id, m.component_id): m for m in db.scalars(select(MarkEntry).where(MarkEntry.component_id.in_(comps)))}
    for (sid, cid), value in entries.items():
        if sid not in students or cid not in comps:
            raise Invalid("Unknown student or component.")
        row = existing.get((sid, cid))
        if value is None or value != value:  # blank
            if row: db.delete(row)
            continue
        if not 0 <= float(value) <= comps[cid].max_marks:
            raise Invalid(f"{comps[cid].name}: marks must be between 0 and {comps[cid].max_marks:g}.")
        row = row or MarkEntry(student_id=sid, component_id=cid)
        row.marks = float(value)
        db.add(row)
    _event(db, exam, actor_id, "marks_saved", f"{len(entries)} entries")

def submit_exam(db, actor_id, exam_id):
    user = require(db, actor_id, "results.enter")
    exam = get(db, Exam, exam_id)
    require_course(db, user, exam.course_id)
    if exam.status != "draft":
        raise Invalid("Only a draft can be submitted.")
    have = marks_map(db, exam_id)
    missing = [1 for s_ in enrolled(db, exam.course_id) for c in components(db, exam_id) if (s_.id, c.id) not in have]
    if not have or missing:
        raise Invalid(f"Enter marks for every enrolled student first ({len(missing)} missing).")
    exam.status, exam.submitted_by = "submitted", actor_id
    _event(db, exam, actor_id, "submitted")

def review_exam(db, actor_id, exam_id, approve, note=""):
    """submitted -> HOD recommends -> approver publishes. Either stage can return it."""
    exam = get(db, Exam, exam_id)
    if exam.status == "submitted":
        user = require(db, actor_id, "results.recommend")
        next_status, action = "recommended", "recommended"
    elif exam.status == "recommended":
        user = require(db, actor_id, "results.approve")
        next_status, action = "published", "published"
    else:
        raise Invalid("This result is not waiting for review.")
    require_course(db, user, exam.course_id)
    if actor_id == exam.submitted_by or (next_status == "published" and actor_id == exam.recommended_by):
        raise Denied("A different person must complete each approval stage.")
    if not approve:
        need(note)
        exam.status, exam.recommended_by = "draft", None
        _event(db, exam, actor_id, "returned", note)
        return
    exam.status = next_status
    if next_status == "recommended":
        exam.recommended_by = actor_id
    _event(db, exam, actor_id, action, note)

def reopen_exam(db, actor_id, exam_id, reason):
    """Controlled correction of a published result, keeping the old marks in history."""
    user = require(db, actor_id, "results.approve")
    exam = get(db, Exam, exam_id)
    require_course(db, user, exam.course_id)
    need(reason)
    if exam.status != "published":
        raise Invalid("Only published results can be reopened.")
    snapshot = [[s_, c, m] for (s_, c), m in marks_map(db, exam_id).items()]
    exam.status, exam.recommended_by = "draft", None
    _event(db, exam, actor_id, "reopened", json.dumps({"reason": reason, "published_marks": snapshot}))

def result_rows(db, actor_id, exam_id):
    user = require(db, actor_id, "results.view")
    exam = get(db, Exam, exam_id)
    require_course(db, user, exam.course_id)
    if user.role in ("student", "parent") and exam.status != "published":
        raise Denied("This result is not published.")
    comps, have = components(db, exam_id), marks_map(db, exam_id)
    visible, total_max = student_ids(db, user), sum(c.max_marks for c in comps)
    out = []
    for stu in enrolled(db, exam.course_id):
        if stu.id not in visible or not any((stu.id, c.id) in have for c in comps):
            continue
        total = sum(have.get((stu.id, c.id), 0) for c in comps)
        pct = round(100 * total / total_max, 1) if total_max else 0
        out.append({"Roll No": stu.student_no, "Student": stu.full_name, **{c.name: have.get((stu.id, c.id)) for c in comps},
                    "Total": total, "Out of": total_max, "Percent": pct,
                    "Result": "Pass" if pct >= setting(db, "pass_percent") else "Fail"})
    return out

# ================= fees =================
def fee_balance(f):
    return money(f.amount - (f.concession or 0) - f.paid_amount)

def _fee_status(f):
    f.status = "Paid" if fee_balance(f) <= 0 else ("Partial" if f.paid_amount > 0 else "Unpaid")

def issue_fee(db, actor_id, student_id, description, amount, due_date, category=""):
    require(db, actor_id, "fees.manage")
    get(db, Student, student_id); need(description)
    if money(amount) <= 0:
        raise Invalid("Amount must be above zero.")
    f = FeeRecord(student_id=student_id, description=description.strip(), amount=money(amount), paid_amount=0, concession=0,
                  due_date=due_date, category=category, status="Unpaid")
    db.add(f); db.flush()
    audit(db, actor_id, "fee_issued", f"PKR {f.amount}", f"fee:{f.id}")
    return f

def _lock_fee(db, fee_id):
    f = db.scalar(select(FeeRecord).where(FeeRecord.id == fee_id).with_for_update())
    if not f:
        raise Invalid("Fee record not found.")
    return f

def record_payment(db, actor_id, fee_id, amount, method, paid_on):
    require(db, actor_id, "fees.manage")
    f = _lock_fee(db, fee_id)
    amount = money(amount)
    if not 0 < amount <= fee_balance(f):
        raise Invalid(f"Payment must be above 0 and no more than the balance (PKR {fee_balance(f):,.2f}).")
    if paid_on > today():
        raise Invalid("Payment date cannot be in the future.")
    p = Payment(fee_id=f.id, amount=amount, method=method, paid_on=paid_on, received_by=actor_id)
    db.add(p); db.flush()
    p.receipt_no = f"GPGC-{paid_on.year}-{p.id:06d}"
    f.paid_amount = money(f.paid_amount + amount); _fee_status(f)
    audit(db, actor_id, "payment_recorded", f"{p.receipt_no} PKR {amount}", f"fee:{f.id}")
    return p

def void_payment(db, actor_id, payment_id, reason):
    require(db, actor_id, "fees.adjust")
    p = get(db, Payment, payment_id); need(reason)
    if p.voided:
        raise Invalid("Receipt is already void.")
    f = _lock_fee(db, p.fee_id)
    p.voided, p.void_reason = True, reason.strip()
    f.paid_amount = money(f.paid_amount - p.amount); _fee_status(f)
    audit(db, actor_id, "payment_voided", f"{p.receipt_no}: {reason}", f"fee:{f.id}")

def grant_concession(db, actor_id, fee_id, amount, reason):
    require(db, actor_id, "fees.adjust")
    f = _lock_fee(db, fee_id); need(reason)
    amount = money(amount)
    if not 0 < amount <= fee_balance(f):
        raise Invalid("Concession must be above 0 and no more than the balance.")
    f.concession = money((f.concession or 0) + amount); _fee_status(f)
    db.add(FeeAdjustment(fee_id=f.id, amount=amount, reason=reason.strip(), authorised_by=actor_id))
    audit(db, actor_id, "fee_concession", f"PKR {amount}: {reason}", f"fee:{f.id}")

def list_fees(db, actor_id):
    user = require(db, actor_id, "fees.view")
    return db.execute(select(FeeRecord, Student).join(Student, FeeRecord.student_id == Student.id)
                      .where(Student.id.in_(student_ids(db, user))).order_by(FeeRecord.id.desc())).all()

def list_payments(db, actor_id):
    ids = [f.id for f, _ in list_fees(db, actor_id)]
    return db.scalars(select(Payment).where(Payment.fee_id.in_(ids)).order_by(Payment.id.desc())).all()

def receipt_html(db, actor_id, payment_id):
    user = require(db, actor_id, "fees.view")
    p = get(db, Payment, payment_id)
    f = get(db, FeeRecord, p.fee_id)
    require_student(db, user, f.student_id)
    stu = get(db, Student, f.student_id)
    return printable("Fee Receipt" + (" (VOID)" if p.voided else ""), [
        ("Receipt No", p.receipt_no), ("Date", p.paid_on), ("Student", f"{stu.full_name} ({stu.student_no})"),
        ("Description", f.description), ("Amount received (PKR)", f"{p.amount:,.2f}"), ("Method", p.method),
        ("Current balance (PKR)", f"{fee_balance(f):,.2f}")])

def printable(title, pairs=(), rows=()):
    head = "".join(f"<tr><th>{escape(str(k))}</th><td>{escape(str(v))}</td></tr>" for k, v in pairs)
    table = ""
    if rows:
        table = "<table><tr>" + "".join(f"<th>{escape(str(k))}</th>" for k in rows[0]) + "</tr>" + "".join(
            "<tr>" + "".join(f"<td>{escape('' if v is None else str(v))}</td>" for v in r.values()) + "</tr>" for r in rows) + "</table>"
    return (f"<!doctype html><meta charset='utf-8'><title>{escape(title)}</title><style>body{{font-family:Arial;margin:32px;color:#111}}"
            "h1{font-size:18px;color:#6b1519;margin-bottom:0}table{border-collapse:collapse;margin-top:16px;width:100%}"
            "th,td{border:1px solid #999;padding:6px 10px;text-align:left;font-size:13px}</style>"
            f"<h1>Government Post Graduate College Miran Shah</h1><h2>{escape(title)}</h2><table>{head}</table>{table}"
            f"<p>Generated {local(now())} PKT. Sample system output; verify with the college office.</p>")

# ================= library =================
def ensure_copies(db):
    """Give books from the old MVP individual tracked copies."""
    for b in db.scalars(select(Book)):
        if not db.scalar(select(func.count()).select_from(BookCopy).where(BookCopy.book_id == b.id)):
            db.add_all([BookCopy(book_id=b.id, copy_no=f"{b.accession_no}-{i}") for i in range(1, (b.total_copies or 1) + 1)])

def _recount(db, book_id):
    db.flush()
    rows = db.scalars(select(BookCopy.status).where(BookCopy.book_id == book_id)).all()
    book = db.get(Book, book_id)
    book.total_copies = sum(1 for x in rows if x not in ("lost", "withdrawn"))
    book.available_copies = rows.count("available")

def add_book(db, actor_id, accession, title, author, category, copies):
    require(db, actor_id, "library.manage")
    accession = accession.strip(); need(accession, title)
    if db.scalar(select(Book).where(Book.accession_no == accession)):
        raise Invalid("Accession number already exists.")
    if not 1 <= int(copies) <= 500:
        raise Invalid("Copies must be between 1 and 500.")
    book = Book(accession_no=accession, title=title.strip(), author=author.strip(), category=category.strip())
    db.add(book); db.flush()
    db.add_all([BookCopy(book_id=book.id, copy_no=f"{accession}-{i}") for i in range(1, int(copies) + 1)])
    _recount(db, book.id)
    audit(db, actor_id, "book_added", accession, f"book:{book.id}")

def set_copy_status(db, actor_id, copy_id, status):
    require(db, actor_id, "library.manage")
    copy = get(db, BookCopy, copy_id)
    if copy.status == "issued" or status not in ("available", "lost", "withdrawn"):
        raise Invalid("Return an issued copy before changing its status.")
    copy.status = status
    _recount(db, copy.book_id)
    audit(db, actor_id, "copy_status", status, f"copy:{copy.id}")

def fine_for(db, loan, on):
    return money(max(0, (on - loan.due_on).days) * setting(db, "fine_per_day"))

def issue_book(db, actor_id, copy_id, borrower_id):
    require(db, actor_id, "library.manage")
    copy = db.scalar(select(BookCopy).where(BookCopy.id == copy_id).with_for_update())
    borrower = get(db, User, borrower_id)
    if not copy or copy.status != "available":
        raise Invalid("That copy is not available.")
    if not borrower.active or borrower.role == "parent":
        raise Invalid("This account is not eligible to borrow.")
    open_loans = db.scalars(select(Loan).where(Loan.borrower_id == borrower_id, Loan.returned_on.is_(None))).all()
    if len(open_loans) >= setting(db, "max_loans"):
        raise Invalid("Borrowing limit reached.")
    if any(l.due_on < today() for l in open_loans):
        raise Invalid("Borrower has an overdue book.")
    if db.scalar(select(Loan).where(Loan.borrower_id == borrower_id, Loan.fine > 0, Loan.fine_paid == False)):  # noqa: E712
        raise Invalid("Borrower has an unpaid fine.")
    loan = Loan(copy_id=copy.id, borrower_id=borrower_id, issued_on=today(), due_on=today() + timedelta(days=int(setting(db, "loan_days"))))
    copy.status = "issued"
    db.add(loan); _recount(db, copy.book_id)
    audit(db, actor_id, "book_issued", f"{copy.copy_no} to {borrower.username}", f"loan:{loan.id}")
    return loan

def return_book(db, actor_id, loan_id):
    require(db, actor_id, "library.manage")
    loan = get(db, Loan, loan_id)
    if loan.returned_on:
        raise Invalid("Already returned.")
    loan.returned_on, loan.fine = today(), fine_for(db, loan, today())
    copy = get(db, BookCopy, loan.copy_id)
    copy.status = "available"
    _recount(db, copy.book_id)
    audit(db, actor_id, "book_returned", f"{copy.copy_no}, fine PKR {loan.fine}", f"loan:{loan.id}")
    return loan.fine

def pay_fine(db, actor_id, loan_id):
    require(db, actor_id, "library.manage")
    loan = get(db, Loan, loan_id)
    loan.fine_paid = True
    audit(db, actor_id, "fine_paid", f"PKR {loan.fine}", f"loan:{loan.id}")

def list_loans(db, actor_id, open_only=False):
    """Librarians see all loans; a parent sees linked students'; everyone else only their own."""
    user = require(db, actor_id, "library.view")
    q = (select(Loan, BookCopy, Book, User).join(BookCopy, Loan.copy_id == BookCopy.id).join(Book, BookCopy.book_id == Book.id)
         .join(User, Loan.borrower_id == User.id).order_by(Loan.id.desc()))
    if "library.manage" not in permissions_for(db, user.role):
        ids = {user.id}
        if user.role == "parent":
            ids |= set(db.scalars(select(Student.user_id).where(Student.id.in_(student_ids(db, user)), Student.user_id.is_not(None))))
        q = q.where(Loan.borrower_id.in_(ids))
    if open_only:
        q = q.where(Loan.returned_on.is_(None))
    return db.execute(q).all()

# ================= hostel =================
def _room_status(room):
    room.status = "Full" if room.occupied >= room.capacity else "Available"

def save_room(db, actor_id, hostel, room_no, capacity, room_id=None):
    require(db, actor_id, "hostel.manage")
    need(hostel, room_no)
    room = get(db, HostelRoom, room_id) if room_id else HostelRoom(occupied=0)
    if db.scalar(select(HostelRoom).where(HostelRoom.hostel_name == hostel.strip(), HostelRoom.room_no == room_no.strip(), HostelRoom.id != (room_id or 0))):
        raise Invalid("That room already exists.")
    highest_bed = db.scalar(select(func.max(Allocation.bed_no)).where(Allocation.room_id == room_id, Allocation.check_out.is_(None))) or 0
    if int(capacity) < max(1, room.occupied, highest_bed):
        raise Invalid("Capacity cannot be below current occupancy or an occupied bed number.")
    room.hostel_name, room.room_no, room.capacity = hostel.strip(), room_no.strip(), int(capacity)
    _room_status(room)
    db.add(room); db.flush()
    audit(db, actor_id, "room_saved", f"{room.hostel_name}/{room.room_no}", f"room:{room.id}")
    return room

def allocate(db, actor_id, student_id, room_id, check_in=None):
    require(db, actor_id, "hostel.manage")
    student = get(db, Student, student_id)
    room = db.scalar(select(HostelRoom).where(HostelRoom.id == room_id).with_for_update())
    if student.status != "Active":
        raise Invalid("Only active students are eligible.")
    if db.scalar(select(Allocation).where(Allocation.student_id == student_id, Allocation.check_out.is_(None))):
        raise Invalid("Student already has a room. Use transfer.")
    if not room or room.occupied >= room.capacity:
        raise Invalid("That room is full.")
    taken = set(db.scalars(select(Allocation.bed_no).where(Allocation.room_id == room_id, Allocation.check_out.is_(None))))
    bed = next(n for n in range(1, room.capacity + 1) if n not in taken)
    row = Allocation(student_id=student_id, room_id=room_id, bed_no=bed, check_in=check_in or today())
    room.occupied += 1; _room_status(room)
    db.add(row); db.flush()
    audit(db, actor_id, "hostel_allocated", f"{student.student_no} to {room.room_no} bed {bed}", f"allocation:{row.id}")
    return row

def check_out(db, actor_id, allocation_id, reason="Checked out"):
    require(db, actor_id, "hostel.manage")
    row = get(db, Allocation, allocation_id)
    if row.check_out:
        raise Invalid("Already closed.")
    room = get(db, HostelRoom, row.room_id)
    row.check_out, row.end_reason = today(), reason
    room.occupied = max(0, room.occupied - 1); _room_status(room)
    audit(db, actor_id, "hostel_checkout", reason, f"allocation:{row.id}")

def transfer(db, actor_id, allocation_id, new_room_id):
    require(db, actor_id, "hostel.manage")
    row = get(db, Allocation, allocation_id)
    if row.room_id == new_room_id:
        raise Invalid("Choose a different room.")
    check_out(db, actor_id, allocation_id, "Transferred")
    db.flush()
    return allocate(db, actor_id, row.student_id, new_room_id)  # any failure rolls back both steps

def list_allocations(db, actor_id, current_only=True):
    user = db.get(User, actor_id)
    perms = permissions_for(db, user.role) if user else set()
    user = require(db, actor_id, "hostel.manage" if "hostel.manage" in perms else "hostel.view")
    q = (select(Allocation, Student, HostelRoom).join(Student, Allocation.student_id == Student.id)
         .join(HostelRoom, Allocation.room_id == HostelRoom.id).order_by(Allocation.id.desc()))
    if "hostel.manage" not in perms:
        q = q.where(Student.id.in_(student_ids(db, user)))
    if current_only:
        q = q.where(Allocation.check_out.is_(None))
    return db.execute(q).all()

# ================= announcements =================
def save_announcement(db, actor_id, title, body, audience, department="", category="General", publish_on=None, published=True, ann_id=None):
    user = require(db, actor_id, "announce.manage")
    need(title, body)
    if audience != "Everyone" and audience not in ROLES:
        raise Invalid("Unknown audience.")
    row = get(db, Announcement, ann_id) if ann_id else Announcement(created_by=actor_id)
    if user.role == "hod":
        if not user.department or (ann_id and row.department != user.department):
            raise Denied("HODs publish notices for their own department only.")
        department = user.department
    row.title, row.body, row.audience = title.strip(), body.strip(), audience
    row.department, row.category, row.publish_on, row.published = department, category, publish_on, published
    db.add(row); db.flush()
    audit(db, actor_id, "announcement_saved", row.title, f"announcement:{row.id}")
    return row

def delete_announcement(db, actor_id, ann_id):
    user = require(db, actor_id, "announce.manage")
    row = get(db, Announcement, ann_id)
    if user.role == "hod" and (not user.department or row.department != user.department):
        raise Denied("HODs manage their own department's notices only.")
    db.execute(delete(AnnouncementRead).where(AnnouncementRead.announcement_id == ann_id))
    audit(db, actor_id, "announcement_deleted", row.title, f"announcement:{ann_id}")
    db.delete(row)

def visible_announcements(db, actor_id):
    user = require(db, actor_id, "announce.view")
    departments = {user.department}
    if user.role in ("student", "parent"):
        departments = set(db.scalars(select(Student.department).where(Student.id.in_(student_ids(db, user)))))
    rows = db.scalars(select(Announcement).where(Announcement.published == True).order_by(Announcement.id.desc()).limit(200)).all()  # noqa: E712
    return [r for r in rows
            if (r.audience in ("Everyone", user.role))
            and (not r.department or user.role in ADM or r.department in departments)
            and (not r.publish_on or r.publish_on <= today())]

def mark_read(db, actor_id, ann_id):
    if ann_id not in {a.id for a in visible_announcements(db, actor_id)}:
        raise Denied("Notice not available.")
    if not db.scalar(select(AnnouncementRead).where(AnnouncementRead.announcement_id == ann_id, AnnouncementRead.user_id == actor_id)):
        db.add(AnnouncementRead(announcement_id=ann_id, user_id=actor_id))

def read_ids(db, actor_id):
    return set(db.scalars(select(AnnouncementRead.announcement_id).where(AnnouncementRead.user_id == actor_id)))

# ================= reports, audit, export =================
def to_csv(rows):
    """CSV with spreadsheet formula injection neutralised."""
    if not rows:
        return ""
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]))
    w.writeheader()
    for r in rows:
        w.writerow({k: ("'" + v if isinstance(v, str) and v[:1] in "=+-@\t\r" else v) for k, v in r.items()})
    return buf.getvalue()

REPORTS = {
    "Attendance summary": "attendance.view", "Published results": "results.view", "Fee balances": "fees.view",
    "Library circulation": "library.manage", "Hostel occupancy": "hostel.manage",
}

def build_report(db, actor_id, name, start=None, end=None):
    require(db, actor_id, "reports.view")
    user = require(db, actor_id, REPORTS[name])
    if name == "Attendance summary":
        return attendance_summary(db, actor_id, start, end)
    if name == "Published results":
        out = []
        for exam, course in list_exams(db, actor_id, ["published"]):
            if (start and exam.exam_date and exam.exam_date < start) or (end and exam.exam_date and exam.exam_date > end):
                continue
            for r in result_rows(db, actor_id, exam.id):
                out.append({"Course": course.code, "Exam": exam.title, **{k: r[k] for k in ("Roll No", "Student", "Total", "Out of", "Percent", "Result")}})
        return out
    if name == "Fee balances":
        return [{"Roll No": s_.student_no, "Student": s_.full_name, "Description": f.description, "Amount": f.amount,
                 "Concession": f.concession or 0, "Paid": f.paid_amount, "Balance": fee_balance(f), "Due": str(f.due_date or ""), "Status": f.status}
                for f, s_ in list_fees(db, actor_id)
                if not (start and f.due_date and f.due_date < start) and not (end and f.due_date and f.due_date > end)]
    if name == "Library circulation":
        return [{"Copy": c.copy_no, "Title": b.title, "Borrower": u.full_name, "Issued": str(l.issued_on), "Due": str(l.due_on),
                 "Returned": str(l.returned_on or ""), "Overdue days": max(0, ((l.returned_on or today()) - l.due_on).days),
                 "Fine": l.fine if l.returned_on else fine_for(db, l, today())}
                for l, c, b, u in list_loans(db, actor_id)
                if not (start and l.issued_on < start) and not (end and l.issued_on > end)]
    return [{"Hostel": r.hostel_name, "Room": r.room_no, "Capacity": r.capacity, "Occupied": r.occupied, "Vacant": r.capacity - r.occupied}
            for r in db.scalars(select(HostelRoom).order_by(HostelRoom.hostel_name, HostelRoom.room_no))]

def log_export(db, actor_id, what):
    require(db, actor_id, "reports.view")
    audit(db, actor_id, "report_exported", what)

def search_audit(db, actor_id, text="", start=None, end=None, outcome=""):
    require(db, actor_id, "audit.view")
    q = select(AuditLog, User.username).outerjoin(User, AuditLog.user_id == User.id).order_by(AuditLog.id.desc())
    if text:
        like = f"%{text}%"
        q = q.where(AuditLog.action.ilike(like) | AuditLog.details.ilike(like) | AuditLog.target.ilike(like) | User.username.ilike(like))
    if start: q = q.where(AuditLog.created_at >= datetime.combine(start, datetime.min.time()) - timedelta(hours=5))
    if end: q = q.where(AuditLog.created_at < datetime.combine(end, datetime.min.time()) + timedelta(hours=19))
    if outcome: q = q.where(AuditLog.outcome == outcome)
    return [{"Time (PKT)": local(a.created_at), "User": u or "system", "Action": a.action, "Target": a.target,
             "Outcome": a.outcome, "Details": a.details} for a, u in db.execute(q.limit(500)).all()]
