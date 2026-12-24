"""User accounts and audit log."""
from flask import Blueprint, g, render_template
from sqlalchemy import select

from ..db import session
from ..models import AuditLog, User
from ..security import ADMINS, ROLE_LABELS, ROLES, audit, page, ph
from . import done, text

bp = Blueprint("admin", __name__)


@bp.get("/users")
@page("users", ADMINS)
def users():
    query = select(User).order_by(User.id.desc())
    if g.user.role != "super_admin":
        query = query.where(User.role != "super_admin")
    rows = [(u.id, u.username, u.full_name, u.email, ROLE_LABELS.get(u.role, u.role), u.department,
             "Yes" if u.active else "No", u.created_at.strftime("%d %b %Y")) for u in session().scalars(query).all()]
    return render_template("users.html", rows=rows, roles=ROLES)


@bp.post("/users")
@page("users", ADMINS)
def add_user():
    username, name, role = text("username").lower(), text("full_name"), text("role")
    password = text("password")
    if not username or not name or len(password) < 12 or role not in ROLES:
        return done("admin.users", "Username, full name, and a password of at least 12 characters are required.", "error")
    if role == "super_admin" and g.user.role != "super_admin":
        return done("admin.users", "Only a Super Admin can create another Super Admin.", "error")
    db = session()
    if db.scalar(select(User).where(User.username == username)):
        return done("admin.users", "Username already exists.", "error")
    db.add(User(username=username, full_name=name, email=text("email"), role=role, department=text("department"),
                password_hash=ph.hash(password), active=True))
    audit("user_created", f"Created {username} with role {role}")
    db.commit()
    return done("admin.users", f"Account for {name} created successfully.")


@bp.get("/audit")
@page("audit", ("super_admin",))
def audit_log():
    query = select(AuditLog.created_at, User.username, AuditLog.action, AuditLog.details).outerjoin(
        User, AuditLog.user_id == User.id).order_by(AuditLog.created_at.desc()).limit(250)
    rows = [(t.strftime("%d %b %Y %H:%M"), u or "system", a, d) for t, u, a, d in session().execute(query).all()]
    return render_template("list.html", active="audit", title="System Audit Log", subtitle="Security events and user activity (UTC)",
                           headers=["Time", "User", "Action", "Details"], rows=rows)
