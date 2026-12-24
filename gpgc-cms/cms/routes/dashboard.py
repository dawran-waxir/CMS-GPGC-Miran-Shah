from flask import Blueprint, g, render_template
from sqlalchemy import func, select

from ..db import session
from ..models import Announcement, Course, Student, User
from ..security import STAFF, page
from ..services import my_notices, overview

bp = Blueprint("dashboard", __name__)


@bp.get("/")
@page("dashboard")
def home():
    if g.user.role in STAFF:
        return render_template("dashboard.html", data=overview(), notices=my_notices(5))
    db = session()
    count = lambda model, *where: db.scalar(select(func.count()).select_from(model).where(*where)) or 0
    totals = [("Active Accounts", count(User, User.active.is_(True))), ("Total Students", count(Student)),
              ("Courses Offered", count(Course)), ("Active Notices", count(Announcement, Announcement.published.is_(True)))]
    return render_template("dashboard.html", data=None, totals=totals, notices=my_notices(5))
