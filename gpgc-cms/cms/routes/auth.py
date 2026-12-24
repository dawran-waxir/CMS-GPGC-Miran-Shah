from flask import Blueprint, abort, g, redirect, render_template, request, session as cookie, url_for
from sqlalchemy import select

from .. import config
from ..db import session
from ..models import User
from ..security import audit, authenticate
from ..services import public_counts
from . import text

bp = Blueprint("auth", __name__)


def _sign_in(user, keep):
    cookie.clear()
    cookie["uid"] = user.id
    cookie.permanent = keep
    audit("login", "Successful login", user_id=user.id)
    session().commit()
    return redirect(url_for("dashboard.home"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("dashboard.home"))
    error = None
    if request.method == "POST":
        user = authenticate(text("username").lower(), request.form.get("password", ""))
        if user:
            return _sign_in(user, bool(request.form.get("keep")))
        error = "Authentication failed. Check your user ID and password, or try again in a few minutes."
    return render_template("login.html", error=error, counts=public_counts(), demo=config.DEMO_MODE)


@bp.post("/demo")
def demo():
    if not config.DEMO_MODE:
        abort(404)
    user = session().scalar(select(User).where(User.username == "demo"))
    if not user:
        abort(404, "Run seed_demo.py first.")
    return _sign_in(user, False)


@bp.post("/logout")
def logout():
    if g.user:
        audit("logout", "User logged out")
        session().commit()
    cookie.clear()
    return redirect(url_for("auth.login"))
