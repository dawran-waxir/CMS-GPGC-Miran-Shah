import secrets
import time
from functools import wraps

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from flask import abort, g, redirect, request, session as cookie, url_for
from sqlalchemy import select

from .db import close_session, session
from .models import AuditLog, User

ph = PasswordHasher()
_failures = {}

ROLES = ["super_admin", "second_admin", "teacher", "student", "parent", "librarian", "employee", "hod", "hostel_warden"]
ROLE_LABELS = {
    "super_admin": "Super Admin", "second_admin": "Second Admin", "teacher": "Teacher",
    "student": "Student", "parent": "Parent", "librarian": "Librarian",
    "employee": "Employee", "hod": "Head of Department", "hostel_warden": "Hostel Warden",
}
ADMINS = ("super_admin", "second_admin")
MANAGERS = ADMINS + ("hod",)
STAFF = MANAGERS + ("teacher",)

# Which pages each role may open.
PAGES = {
    "super_admin": "dashboard attendance students courses exams fees teachers notices library hostel users ai audit",
    "second_admin": "dashboard attendance students courses exams fees teachers notices library hostel users ai",
    "hod": "dashboard attendance students courses exams teachers notices ai",
    "teacher": "dashboard attendance students courses exams notices ai",
    "student": "dashboard attendance students courses exams fees library notices ai",
    "parent": "dashboard attendance students exams fees notices ai",
    "librarian": "dashboard library notices ai",
    "employee": "dashboard notices ai",
    "hostel_warden": "dashboard hostel notices ai",
}


def can(page):
    return bool(g.user) and page in PAGES.get(g.user.role, "dashboard notices").split()


def page(name, roles=None):
    """Require sign-in, access to the page and, optionally, one of the given roles."""
    def decorate(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if not g.user:
                return redirect(url_for("auth.login"))
            if not can(name) or (roles and g.user.role not in roles):
                abort(403)
            return view(*args, **kwargs)
        return wrapper
    return decorate


def audit(action, details="", user_id=None):
    session().add(AuditLog(user_id=user_id or (g.user.id if g.user else None), action=action, details=details[:4000]))


def authenticate(username, password):
    key = (username, request.remote_addr)
    recent = [t for t in _failures.get(key, []) if time.time() - t < 300]
    if len(recent) >= 8:
        return None
    user = session().scalar(select(User).where(User.username == username))
    valid = False
    if user and user.active:
        try:
            valid = ph.verify(user.password_hash, password)
        except (VerifyMismatchError, InvalidHashError):
            pass
    if not valid:
        _failures[key] = recent + [time.time()]
        return None
    _failures.pop(key, None)
    if ph.check_needs_rehash(user.password_hash):
        user.password_hash = ph.hash(password)
    return user


def csrf_token():
    if "csrf" not in cookie:
        cookie["csrf"] = secrets.token_hex(16)
    return cookie["csrf"]


def init_app(app):
    app.teardown_appcontext(close_session)

    @app.before_request
    def load_user_and_check_csrf():
        g.user = None
        if request.endpoint == "static":
            return
        if request.method == "POST" and not secrets.compare_digest(request.form.get("csrf", ""), cookie.get("csrf", "-")):
            abort(400, "Your form expired. Go back, refresh the page and try again.")
        if cookie.get("uid"):
            user = session().get(User, cookie["uid"])
            if user and user.active:
                g.user = user
            else:
                cookie.clear()
