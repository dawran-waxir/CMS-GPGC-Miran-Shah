from flask import flash, redirect, request, url_for


def text(name, default=""):
    return request.form.get(name, default).strip()


def number(name, default=0, kind=int):
    try:
        value = kind(request.form.get(name, default))
    except (TypeError, ValueError):
        return default
    return value if 0 <= value < 10**9 else default


def done(endpoint, message, category="success", **values):
    flash(message, category)
    return redirect(url_for(endpoint, **values))
