"""Passwords, login throttling, reset tokens and TOTP (authenticator app) MFA."""
import base64, hashlib, hmac, secrets, struct, time
from datetime import timedelta
from urllib.parse import quote

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from sqlalchemy import select, func

from .db import now, get_setting
from .models import User, LoginEvent, PasswordResetToken
from .permissions import audit, require, Denied, Invalid

ph = PasswordHasher()
MAX_FAILURES, LOCK_MINUTES, MIN_PASSWORD = 5, 15, 12
_DUMMY = ph.hash("not-a-real-password")

def check_password_rules(password, username=""):
    if len(password) < MIN_PASSWORD:
        raise Invalid(f"Password must be at least {MIN_PASSWORD} characters.")
    if username and username.lower() in password.lower():
        raise Invalid("Password must not contain the username.")
    if len(set(password)) < 5:
        raise Invalid("Password is too repetitive.")

def verify_hash(stored, password):
    try:
        return ph.verify(stored, password)
    except (VerificationError, InvalidHashError):
        return False

def totp_at(secret, step):
    key = base64.b32decode(secret)
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 15
    code = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return f"{code % 1_000_000:06d}"

def match_totp(secret, code, last_step=0):
    """Return the accepted time step (never one already used), else 0."""
    step = int(time.time() // 30)
    for candidate in (step - 1, step, step + 1):
        if candidate > last_step and hmac.compare_digest(totp_at(secret, candidate), str(code).strip()):
            return candidate
    return 0

def locked_out(db, username):
    since = now() - timedelta(minutes=LOCK_MINUTES)
    last_ok = db.scalar(select(func.max(LoginEvent.created_at)).where(LoginEvent.username == username, LoginEvent.success == True))  # noqa: E712
    if last_ok and last_ok > since:
        since = last_ok
    return db.scalar(select(func.count()).select_from(LoginEvent).where(
        LoginEvent.username == username, LoginEvent.success == False, LoginEvent.created_at > since)) >= MAX_FAILURES  # noqa: E712

def login(db, username, password, code=""):
    """Return (user_or_None, message). Caller commits so failures are recorded."""
    username = username.strip().lower()[:80]
    if locked_out(db, username):
        return None, f"Too many failed attempts. Try again in {LOCK_MINUTES} minutes."
    user = db.scalar(select(User).where(User.username == username))
    valid = verify_hash(user.password_hash if user else _DUMMY, password)
    if not (user and user.active and valid):
        db.add(LoginEvent(username=username, success=False))
        audit(db, user.id if user else None, "login_failed", username, outcome="failed")
        return None, "Authentication failed. Check your username and password."
    if user.mfa_enabled:
        if not str(code).strip():
            return None, "Enter the 6-digit code from your authenticator app."
        step = match_totp(user.totp_secret, code, user.totp_last_step or 0)
        if not step:
            db.add(LoginEvent(username=username, success=False))
            audit(db, user.id, "login_failed", "wrong MFA code", outcome="failed")
            return None, "That authenticator code is not valid. Wait for a new code."
        user.totp_last_step = step
    if ph.check_needs_rehash(user.password_hash):
        user.password_hash = ph.hash(password)
    db.add(LoginEvent(username=username, success=True))
    audit(db, user.id, "login", "Successful login")
    return user, ""

def change_password(db, actor_id, current, new):
    user = db.get(User, actor_id)
    if not user or not user.active or not verify_hash(user.password_hash, current):
        raise Invalid("Current password is incorrect.")
    check_password_rules(new, user.username)
    if new == current:
        raise Invalid("New password must be different.")
    user.password_hash = ph.hash(new)
    user.must_change_password = False
    user.session_version = (user.session_version or 1) + 1
    audit(db, user.id, "password_changed", target=f"user:{user.id}")
    return user.session_version

def issue_reset_token(db, actor_id, user_id):
    actor = require(db, actor_id, "users.manage")
    user = db.get(User, user_id)
    if not user:
        raise Invalid("Account not found.")
    if user.role in ("super_admin", "second_admin") and actor.role != "super_admin":
        raise Denied("Only a Super Admin can reset an administrator.")
    for old in db.scalars(select(PasswordResetToken).where(PasswordResetToken.user_id == user_id)):
        old.used = True
    token = secrets.token_urlsafe(18)
    db.add(PasswordResetToken(user_id=user_id, token_hash=hashlib.sha256(token.encode()).hexdigest(), expires_at=now() + timedelta(minutes=30)))
    audit(db, actor_id, "password_reset_issued", user.username, f"user:{user_id}")
    return token

def redeem_reset_token(db, username, token, new):
    user = db.scalar(select(User).where(User.username == username.strip().lower()))
    row = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hashlib.sha256(token.strip().encode()).hexdigest()))
    if not (user and user.active and row and row.user_id == user.id and not row.used and row.expires_at > now()):
        raise Invalid("That reset code is invalid or has expired.")
    check_password_rules(new, user.username)
    user.password_hash = ph.hash(new)
    user.must_change_password = False
    user.session_version = (user.session_version or 1) + 1
    row.used = True
    db.add(LoginEvent(username=user.username, success=True))  # clears any lockout
    audit(db, user.id, "password_reset_completed", target=f"user:{user.id}")

def start_mfa(db, actor_id):
    user = db.get(User, actor_id)
    if user.mfa_enabled:
        raise Invalid("MFA is already on.")
    if not user.totp_secret:
        user.totp_secret = base64.b32encode(secrets.token_bytes(20)).decode()
    uri = f"otpauth://totp/GPGC%20CMS:{quote(user.username)}?secret={user.totp_secret}&issuer=GPGC%20CMS"
    return user.totp_secret, uri

def confirm_mfa(db, actor_id, code):
    user = db.get(User, actor_id)
    step = match_totp(user.totp_secret, code) if user.totp_secret else 0
    if not step:
        raise Invalid("Code did not match. Check your phone's clock and try again.")
    user.mfa_enabled, user.totp_last_step = True, step
    audit(db, actor_id, "mfa_enabled", target=f"user:{actor_id}")

def bootstrap_admin(db):
    username = str(get_setting("BOOTSTRAP_ADMIN_USERNAME") or "").strip().lower()
    password = get_setting("BOOTSTRAP_ADMIN_PASSWORD")
    if not username or not password:
        return
    user = db.scalar(select(User).where(User.username == username))
    if not user:
        user = User(username=username, full_name="System Super Administrator", role="super_admin",
                    department="Administration", password_hash=ph.hash(password))
        db.add(user); db.flush()
        audit(db, user.id, "bootstrap_admin_created", "Initial administrator created from deployment secrets")
    elif user.role == "super_admin" and user.mfa_enabled and str(get_setting("RESET_ADMIN_MFA", "")).lower() == "true":
        user.mfa_enabled, user.totp_secret = False, ""
        audit(db, user.id, "mfa_reset_from_secrets")
