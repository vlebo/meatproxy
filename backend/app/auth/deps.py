from datetime import UTC, datetime, timedelta

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session as DB

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import hash_token
from app.models import Session, User

SESSION_COOKIE = "mp_session"
CSRF_COOKIE = "mp_csrf"


def optional_user(request: Request, db: DB = Depends(get_db)) -> User | None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    try:
        return _resolve_user(request, db, token)
    finally:
        # End the read transaction now, on every path: this dependency runs in its own worker thread, and the
        # connection must not be held while the request waits for another thread (see app.api.route.DBRoute).
        db.commit()


def _resolve_user(request: Request, db: DB, token: str) -> User | None:
    now = datetime.now(UTC)
    s = get_settings()
    sess = db.scalar(select(Session).where(Session.token_hash == hash_token(token)))
    # The absolute cap holds however often the session is used, so a stolen cookie cannot be kept alive forever.
    if sess is None or now >= min(sess.expires_at, sess.created_at + timedelta(days=s.session_max_days)):
        return None
    user = db.get(User, sess.user_id)
    if user is None or user.status == "deleted":
        return None
    if user.status == "suspended":
        if user.suspended_until and user.suspended_until <= now:
            user.status, user.suspended_until = "active", None
        else:
            return None
    # Throttle write-on-read to once every few minutes.
    if sess.last_used_at is None or sess.last_used_at < now - timedelta(minutes=5):
        sess.last_used_at = now
        user.last_active_at = now
        # Sliding expiry: active members stay signed in; Guard (app.main) re-sends the cookie with a fresh max_age.
        # Never past the absolute cap, so the session list and the hourly prune see the real end.
        sess.expires_at = min(
            now + timedelta(days=s.session_days), sess.created_at + timedelta(days=s.session_max_days)
        )
        request.state.refresh_session = token
    request.state.session_id = sess.id
    return user


def current_user(user: User | None = Depends(optional_user)) -> User:
    if user is None:
        raise HTTPException(401, "Not connected to the biological network.")
    return user


def moderator(user: User = Depends(current_user)) -> User:
    if not user.is_staff:
        raise HTTPException(403, "Not in your job description.")
    return user


def admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Network Operators only.")
    return user
