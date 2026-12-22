"""Central permission matrix. Deny by default; every service calls require()."""
from sqlalchemy import select
from .models import User, RolePermission, Student, ParentLink, Course, Enrollment, AuditLog

ROLE_LABELS = {
    "super_admin": "Super Admin", "second_admin": "Second Admin", "teacher": "Teacher",
    "student": "Student", "parent": "Parent", "librarian": "Librarian",
    "employee": "Employee", "hod": "Head of Department", "hostel_warden": "Hostel Warden",
}
ROLES = list(ROLE_LABELS)
ALL = tuple(ROLES)
SA, ADM = ("super_admin",), ("super_admin", "second_admin")

# permission -> (description, roles allowed by default)
PERMISSIONS = {
    "users.manage": ("Create, activate and edit accounts", ADM),
    "roles.manage": ("Change the permission matrix", SA),
    "audit.view": ("Search the audit log", SA),
    "system.manage": ("Settings, backup and export", SA),
    "structure.manage": ("Departments, programmes and sessions", ADM),
    "students.view": ("View student profiles (scoped)", ADM + ("teacher", "student", "parent", "hod")),
    "students.manage": ("Create, edit and archive students", ADM),
    "parents.link": ("Verify parent-student links", ADM),
    "staff.manage": ("Manage staff records", ADM),
    "staff.self": ("View and update own staff profile", tuple(r for r in ALL if r not in ("student", "parent"))),
    "courses.view": ("View courses", ADM + ("teacher", "student", "hod")),
    "courses.manage": ("Create courses and enrol students", ADM + ("hod",)),
    "attendance.view": ("View attendance (scoped)", ADM + ("teacher", "student", "parent", "hod")),
    "attendance.record": ("Record attendance for assigned classes", ("teacher",) + ADM),
    "attendance.approve": ("Decide attendance corrections", ADM + ("hod",)),
    "results.view": ("View published results (scoped)", ADM + ("teacher", "student", "parent", "hod")),
    "results.enter": ("Create exams, enter and submit marks", ("teacher",)),
    "results.recommend": ("HOD review of results", ("hod",)),
    "results.approve": ("Final approval and publication", ADM),
    "fees.view": ("View fee records (scoped)", ADM + ("student", "parent")),
    "fees.manage": ("Issue fees and record payments", ADM),
    "fees.adjust": ("Concessions and voiding receipts", SA),
    "library.view": ("Browse catalogue and own loans", ALL),
    "library.manage": ("Catalogue, issue and return", ADM + ("librarian",)),
    "hostel.view": ("View own hostel allocation", ("student", "parent")),
    "hostel.manage": ("Rooms, allocation and transfers", ADM + ("hostel_warden",)),
    "announce.view": ("Read notices", ALL),
    "announce.manage": ("Publish notices", ADM + ("hod",)),
    "reports.view": ("Operational reports and export", ADM + ("teacher", "hod", "librarian", "hostel_warden")),
    "ai.use": ("Ask the information assistant", ALL),
    "ai.manage": ("Approve assistant documents", ADM),
}
# These can never be granted to another role through the screen.
LOCKED = {"roles.manage", "system.manage", "audit.view", "fees.adjust"}
# Record entry and approval steps tied to the job itself; not reassignable.
FIXED = LOCKED | {"results.enter", "results.recommend"}

class Denied(Exception):
    pass

class Invalid(ValueError):
    pass

def permissions_for(db, role):
    perms = {p for p, (_, roles) in PERMISSIONS.items() if role in roles}
    for o in db.scalars(select(RolePermission).where(RolePermission.role == role)):
        if o.permission in FIXED or o.permission not in PERMISSIONS:
            continue
        perms.add(o.permission) if o.allowed else perms.discard(o.permission)
    return perms

def require(db, actor_id, permission):
    """Re-read the account on every action so deactivation and role changes apply at once."""
    user = db.get(User, actor_id) if actor_id else None
    if not user or not user.active or user.must_change_password or permission not in permissions_for(db, user.role):
        raise Denied(f"You do not have permission for this action ({permission}).")
    return user

def can(db, user, permission):
    return permission in permissions_for(db, user.role)

def audit(db, user_id, action, details="", target="", outcome="success"):
    db.add(AuditLog(user_id=user_id, action=action, details=str(details)[:4000], target=str(target)[:80], outcome=outcome))

# ---------- record-level data scope ----------
def student_ids(db, user):
    """IDs of the students whose records this user may see."""
    q = select(Student.id)
    if user.role in ADM:
        pass
    elif user.role == "student":
        q = q.where(Student.user_id == user.id)
    elif user.role == "parent":
        q = q.join(ParentLink, ParentLink.student_id == Student.id).where(
            ParentLink.parent_user_id == user.id, ParentLink.status == "approved")
    elif user.role == "teacher":
        q = q.join(Enrollment, Enrollment.student_id == Student.id).join(Course, Course.id == Enrollment.course_id).where(
            Course.teacher_user_id == user.id, Course.archived == False)  # noqa: E712
    elif user.role == "hod" and user.department:
        q = q.where(Student.department == user.department)
    elif user.role in ("hostel_warden", "librarian"):
        return set()
    else:
        return set()
    return set(db.scalars(q).all())

def course_ids(db, user):
    q = select(Course.id)
    if user.role in ADM:
        pass
    elif user.role == "teacher":
        q = q.where(Course.teacher_user_id == user.id)
    elif user.role == "hod" and user.department:
        q = q.where(Course.department == user.department)
    elif user.role in ("student", "parent"):
        q = q.join(Enrollment, Enrollment.course_id == Course.id).where(Enrollment.student_id.in_(student_ids(db, user)))
    else:
        return set()
    return set(db.scalars(q).all())

def require_student(db, user, sid):
    if sid not in student_ids(db, user):
        raise Denied("That student is outside your data scope.")

def require_course(db, user, cid):
    if cid not in course_ids(db, user):
        raise Denied("That course is outside your data scope.")
