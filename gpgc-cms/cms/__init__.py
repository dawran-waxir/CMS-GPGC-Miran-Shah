import secrets
from datetime import timedelta

from flask import Flask, render_template
from werkzeug.middleware.proxy_fix import ProxyFix

from . import config, db, security, services
from .routes import academics, admin, attendance, auth, communications, dashboard, operations, students


def create_app():
    app = Flask(__name__, template_folder="../templates", static_folder="../static")
    if not config.SECRET_KEY and not config.DATABASE_URL.startswith("sqlite"):
        raise RuntimeError("Set the SECRET_KEY environment variable before running with a live database.")
    app.config.update(
        SECRET_KEY=config.SECRET_KEY or secrets.token_hex(32),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=config.SECURE_COOKIES,
        PERMANENT_SESSION_LIFETIME=timedelta(days=30),
    )
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)  # real visitor address behind the host's proxy
    db.init_db()
    security.init_app(app)
    services.bootstrap_admin()
    services.init_app(app)
    for module in (auth, dashboard, students, attendance, academics, operations, communications, admin):
        app.register_blueprint(module.bp)
    for code in (400, 403, 404):
        app.register_error_handler(code, lambda e: (render_template("error.html", error=e), e.code))
    return app
