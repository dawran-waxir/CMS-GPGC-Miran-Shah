"""Notices and the AI assistant."""
import os

from flask import Blueprint, abort, g, render_template, request

from ..db import session
from ..models import Announcement
from ..security import MANAGERS, ROLES, audit, page
from ..services import action_items, my_notices, overview
from . import done, number, text

bp = Blueprint("communications", __name__)


@bp.get("/notices")
@page("notices")
def notices():
    return render_template("notices.html", rows=my_notices(100), audiences=["Everyone"] + ROLES)


@bp.post("/notices")
@page("notices", MANAGERS)
def save_notice():
    db = session()
    notice_id = number("id")
    notice = db.get(Announcement, notice_id) if notice_id else None
    if notice_id and not notice:
        abort(404)
    if request.form.get("delete") and notice:
        audit("announcement_deleted", f"Announcement #{notice.id}: {notice.title}")
        db.delete(notice)
        db.commit()
        return done("communications.notices", "Announcement deleted.")
    title, body = text("title"), text("body")
    if not title or not body:
        return done("communications.notices", "Title and details are required.", "error")
    if not notice:
        notice = Announcement(created_by=g.user.id)
        db.add(notice)
    audience = text("audience", "Everyone")
    notice.title, notice.body = title, body
    notice.audience = audience if audience in ["Everyone"] + ROLES else "Everyone"
    notice.published = bool(request.form.get("published"))
    audit("announcement_updated" if notice_id else "announcement_created", title)
    db.commit()
    return done("communications.notices", "Announcement saved.")


@bp.post("/notices/remind")
@page("notices", MANAGERS)
def remind():
    codes = ", ".join(c.code for c in overview()["pending"])
    if codes:
        session().add(Announcement(title="Attendance register reminder", body=f"Please submit today's attendance for: {codes}",
                                   audience="teacher", created_by=g.user.id, published=True))
        audit("registers_reminder", codes)
        session().commit()
    return done("dashboard.home", "Reminder posted to teachers' notices.")


@bp.route("/assistant", methods=["GET", "POST"])
@page("ai")
def assistant():
    key, prompt, answer, error = os.getenv("GROQ_API_KEY"), "", None, None
    if request.method == "POST" and key:
        prompt = text("prompt")[:4000]
        if not prompt:
            error = "Please enter a question."
        else:
            try:
                from groq import Groq
                result = Groq(api_key=key).chat.completions.create(
                    model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"), temperature=0.4, max_tokens=1000,
                    messages=[{"role": "system", "content": "You are a helpful educational assistant for Government Post Graduate College Miran Shah."},
                              {"role": "user", "content": prompt}])
                answer = result.choices[0].message.content
            except Exception as exc:
                error = f"Error: {str(exc)[:200]}"
    return render_template("assistant.html", ready=bool(key), prompt=prompt, answer=answer, error=error)
