import ipaddress
import re
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import AfterValidator, BaseModel, EmailStr, Field, field_validator
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DB

from app.api.route import DBRoute
from app.auth.deps import CSRF_COOKIE, SESSION_COOKIE, current_user, optional_user
from app.core import ratelimit
from app.core.catalog import EARLY_MEAT_UNTIL, RESERVED_USERNAMES, SYSTEM_NAME_PREFIXES
from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import (
    csrf_token_valid,
    hash_password,
    hash_token,
    needs_rehash,
    new_csrf_token,
    new_token,
    password_breached,
    verify_password,
)
from app.models import AuthToken, Notification, Profile, Session, User
from app.services import mail
from app.services import settings as site_settings
from app.services.community import award, blocked

router = APIRouter(prefix="/auth", tags=["auth"], route_class=DBRoute)

USERNAME_RE = re.compile(r"^[A-Za-z0-9_-]{3,24}$")
Password = Annotated[str, Field(min_length=10, max_length=256)]
GENERIC_EMAIL_MSG = "If that address belongs to a biological node, a message is on its way."


def _ascii_email(v: str) -> str:
    if not v.isascii():  # many mail servers refuse non-ASCII addresses, so the account could never be verified
        raise ValueError("Use an email address with plain ASCII characters only.")
    return v


Email = Annotated[EmailStr, AfterValidator(_ascii_email)]
BREACHED_MSG = "That password appears in a known data breach. Choose another one."


def refuse_breached(password: str) -> None:
    if password_breached(password):
        raise HTTPException(422, BREACHED_MSG)


class RegisterIn(BaseModel):
    username: str
    email: Email
    password: Password
    accept_rules: bool
    confirm_adult: bool

    @field_validator("username")
    @classmethod
    def _username(cls, v: str) -> str:
        if not USERNAME_RE.fullmatch(v):
            raise ValueError("3–24 characters: letters, numbers, underscore or hyphen.")
        if v.lower() in RESERVED_USERNAMES or v.lower().startswith((*SYSTEM_NAME_PREFIXES, "admin")):
            raise ValueError("That username is reserved for the network.")
        return v


class LoginIn(BaseModel):
    identifier: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class TokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class EmailIn(BaseModel):
    email: Email


class ResetIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    password: Password


def client_ip(request: Request) -> str:
    # uvicorn sets this from X-Forwarded-For, trusting only the peers in FORWARDED_ALLOW_IPS (backend/Dockerfile).
    host = request.client.host if request.client else "unknown"
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return host
    if ip.version == 4:
        return host
    if ip.ipv4_mapped:  # ::ffff:1.2.3.4 is an IPv4 visitor (some proxies write it so): not one shared /64
        return str(ip.ipv4_mapped)
    # One IPv6 connection owns a whole /64: keyed per address, each request could start a fresh rate-limit count.
    return str(ipaddress.ip_network(f"{ip}/64", strict=False))


def scan_limit(request: Request, db: DB = Depends(get_db)) -> None:
    """Per-IP budget for public reads that scan or sort a whole table (random picks, deep pages). Generous: it only
    stops one client from turning cheap requests into sustained database load."""
    ratelimit.check(db, f"scan:{client_ip(request)}", 60, 60)


DEEP_PAGE = 20


def deep_page_limit(request: Request, db: DB = Depends(get_db)) -> None:
    # OFFSET reads every skipped row. The first pages, which people actually browse, cost nothing extra.
    page = request.query_params.get("page", "")
    if page.isdigit() and int(page) > DEEP_PAGE:
        scan_limit(request, db)


def set_session_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=s.session_days * 86400,
        httponly=True,
        secure=s.secure_cookies,
        samesite="lax",
        path="/",
    )


def create_session(db: DB, user: User, request: Request) -> str:
    token = new_token()
    db.add(
        Session(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=datetime.now(UTC) + timedelta(days=get_settings().session_days),
            user_agent=(request.headers.get("user-agent") or "")[:160],
        )
    )
    return token


def issue_token(
    db: DB, user: User, purpose: str, ttl: timedelta, new_email: str | None = None, replace: bool = True
) -> str:
    # Single live token per purpose (older ones are invalidated), unless replace=False.
    if replace:
        db.execute(delete(AuthToken).where(AuthToken.user_id == user.id, AuthToken.purpose == purpose))
    token = new_token()
    expires_at = datetime.now(UTC) + ttl
    db.add(
        AuthToken(
            user_id=user.id, purpose=purpose, token_hash=hash_token(token), expires_at=expires_at, new_email=new_email
        )
    )
    return token


def consume_token(db: DB, token: str, purpose: str) -> tuple[User, AuthToken]:
    found = (AuthToken.token_hash == hash_token(token), AuthToken.purpose == purpose)
    # Lock the account before the token, the same order as a password change (account, then its tokens):
    # the opposite order lets the two block each other until Postgres cancels one. NO KEY UPDATE, so a resend
    # can still insert this account's new token meanwhile (that insert takes KEY SHARE on the account).
    owner = db.scalar(select(AuthToken.user_id).where(*found))
    if owner is not None:
        db.execute(select(User.id).where(User.id == owner).with_for_update(key_share=True))
    row = db.scalar(select(AuthToken).where(*found).with_for_update())
    if row is None or row.used_at or row.expires_at <= datetime.now(UTC):
        raise HTTPException(400, "This link is invalid or has expired.")
    row.used_at = datetime.now(UTC)
    user = db.get(User, row.user_id)
    if user is None or user.status == "deleted":
        raise HTTPException(400, "This link is invalid or has expired.")
    return user, row


def active_until(until: datetime | None) -> str | None:
    """A restriction's end, or None once it has passed (the column is never cleared when it runs out)."""
    return until.isoformat() if until and until > datetime.now(UTC) else None


def set_csrf_cookie(response: Response, session: str | None) -> str:
    """Issue a CSRF token for this session (None: signed out). Called wherever the session cookie changes."""
    token = new_csrf_token(session)
    # Readable by JS on purpose (double-submit); HMAC-signed and session-bound so it cannot be forged or reused.
    response.set_cookie(
        CSRF_COOKIE,
        token,
        httponly=False,
        secure=get_settings().secure_cookies,
        samesite="strict",
        path="/",
        max_age=7 * 86400,
    )
    return token


@router.get("/csrf")
def csrf(request: Request, response: Response) -> dict:
    session = request.cookies.get(SESSION_COOKIE)
    token = request.cookies.get(CSRF_COOKIE)
    if not csrf_token_valid(token, session):  # rotated CSRF_SECRET, or minted for another session
        token = set_csrf_cookie(response, session)
    return {"csrf_token": token}


@router.post("/register", status_code=201)
def register(
    body: RegisterIn, request: Request, response: Response, tasks: BackgroundTasks, db: DB = Depends(get_db)
) -> dict:
    cfg = site_settings.get_all(db)
    if not cfg["registration_enabled"]:
        raise HTTPException(403, "Registration is currently closed. The network is at capacity (of patience).")
    if not body.accept_rules:
        raise HTTPException(422, "You must accept the community rules and terms.")
    if not body.confirm_adult:
        raise HTTPException(422, "MeatProxy is an 18+ community.")
    # Name checks come before the strict limits (a taken name is a typo to fix), but not for free: looser limit first.
    ratelimit.check(db, f"register-try:{client_ip(request)}", 30, 3600)
    if blocked(cfg, body.username):  # names show on every post, feed and directory entry
        raise HTTPException(422, "That username matches a blocked pattern.")
    if db.scalar(select(User.id).where(User.username_lower == body.username.lower())):
        raise HTTPException(409, "That username is already allocated to another biological node.")
    ratelimit.check(db, f"register:{client_ip(request)}", 5, 3600)
    # Before the existence check, so it answers the same either way; stops mail-flooding one address from many IPs.
    ratelimit.check(db, f"register-email:{body.email.lower()}", 3, 3600)
    email_lower = body.email.lower()
    if db.scalar(select(User.id).where(User.email_lower == email_lower)):
        # Same body as success; tell the real owner by email. Note: only a real sign-up gets a session cookie, so a
        # determined caller can still tell the two apart (rate-limited above).
        tasks.add_task(mail.send, *mail.already_registered(body.email))
        return {"message": GENERIC_EMAIL_MSG}
    db.commit()  # end the read transaction before hashing (see login); the unique indexes still catch a racing sign-up
    refuse_breached(body.password)
    password_hash = hash_password(body.password)
    user = User(
        username=body.username,
        username_lower=body.username.lower(),
        email=body.email,
        email_lower=email_lower,
        password_hash=password_hash,
    )
    user.profile = Profile(avatar={"seed": body.username.lower()})
    db.add(user)
    db.flush()
    if datetime.now(UTC).date() <= EARLY_MEAT_UNTIL:
        award(db, user, "early-meat")
    token = issue_token(db, user, "verify", timedelta(hours=48))
    session_token = create_session(db, user, request)
    db.commit()
    set_session_cookie(response, session_token)
    set_csrf_cookie(response, session_token)
    tasks.add_task(mail.send, *mail.verification(body.email, token))
    return {"message": GENERIC_EMAIL_MSG}


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: DB = Depends(get_db)) -> dict:
    ident = body.identifier.strip().lower()
    ratelimit.check(db, f"login-ip:{client_ip(request)}", 30, 900)
    # Per account *and* IP: a stranger must not be able to lock someone else out. Argon2 + the IP limit slow guessing.
    ratelimit.check(db, f"login-id:{ident}:{client_ip(request)}", 10, 900)
    # Loose cap across all IPs so many addresses can't multiply the per-IP budget. A stranger can burn it to lock the
    # owner out for up to an hour; signed-in sessions keep working, and a password reset clears it (reset_password).
    ratelimit.check(db, f"login-acct:{ident}", 200, 3600)
    user = db.scalar(select(User).where((User.username_lower == ident) | (User.email_lower == ident)))
    db.commit()  # end the read transaction: hashing may wait for a slot and must not pin a pooled connection meanwhile
    checked = user.password_hash if user else None
    ok = verify_password(checked, body.password)
    if not ok or user is None or user.status == "deleted":
        raise HTTPException(401, "Those credentials do not match any biological node.")
    if user.status == "suspended" and (user.suspended_until is None or user.suspended_until > datetime.now(UTC)):
        raise HTTPException(
            403, "This account is in network quarantine. To appeal, write to the contact address on the privacy page."
        )
    # Slow hashing happens before the row lock below, so other requests on this account don't wait for it.
    rehashed = hash_password(body.password) if checked and needs_rehash(checked) else None
    # The hash was checked without a lock: a reset or password change that committed meanwhile wins (it also dropped
    # every session), so this login must not create a fresh one.
    if db.scalar(select(User.password_hash).where(User.id == user.id).with_for_update()) != checked:
        raise HTTPException(401, "Those credentials do not match any biological node.")
    if rehashed:
        user.password_hash = rehashed
    # Session rotation: drop whatever session this browser carried before.
    old = request.cookies.get(SESSION_COOKIE)
    if old:
        db.execute(delete(Session).where(Session.token_hash == hash_token(old)))
    token = create_session(db, user, request)
    user.last_active_at = datetime.now(UTC)
    db.commit()
    set_session_cookie(response, token)
    set_csrf_cookie(response, token)
    return {"username": user.username, "meat_id": user.meat_id}


@router.post("/logout")
def logout(request: Request, response: Response, db: DB = Depends(get_db)) -> dict:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        db.execute(delete(Session).where(Session.token_hash == hash_token(token)))
        db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")
    set_csrf_cookie(response, None)
    return {"message": "Disconnected. Go touch some grass."}


@router.post("/verify-email")
def verify_email(body: TokenIn, db: DB = Depends(get_db)) -> dict:
    try:
        user, _ = consume_token(db, body.token, "verify")
    except HTTPException as invalid:
        # The same mail link opened again (another device, a second click): it worked the first time, so say so.
        row = db.scalar(
            select(AuthToken).where(AuthToken.token_hash == hash_token(body.token), AuthToken.purpose == "verify")
        )
        done = db.get(User, row.user_id) if row and row.used_at else None
        if done is not None and done.is_verified and done.status != "deleted":
            return {"message": "Already verified. Welcome back.", "username": done.username}
        msg = "This link is invalid or has expired. Log in and resend it from Settings → Security."
        raise HTTPException(400, msg) from invalid
    if not user.email_verified_at:
        user.email_verified_at = datetime.now(UTC)
        award(db, user, "biological-node")
    db.commit()
    return {"message": "Welcome to the network.", "username": user.username}


@router.post("/resend-verification", status_code=202)
def resend(tasks: BackgroundTasks, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    if user.is_verified:
        return {"message": "Already verified."}
    ratelimit.check(db, f"resend:{user.id}", 3, 3600)
    token = issue_token(db, user, "verify", timedelta(hours=48))
    db.commit()
    tasks.add_task(mail.send, *mail.verification(user.email or "", token))
    return {"message": "Verification email sent."}


@router.post("/forgot-password", status_code=202)
def forgot(body: EmailIn, request: Request, tasks: BackgroundTasks, db: DB = Depends(get_db)) -> dict:
    ratelimit.check(db, f"forgot-ip:{client_ip(request)}", 10, 3600)
    ratelimit.check(db, f"forgot:{body.email.lower()}", 3, 3600)
    user = db.scalar(select(User).where(User.email_lower == body.email.lower(), User.status != "deleted"))
    if user:
        # Earlier links stay valid: a stranger asking for a reset must not kill the owner's link, and a lost email can
        # still be re-sent. The per-address limit above caps live links at 3; a successful reset spends them all.
        token = issue_token(db, user, "reset", timedelta(hours=1), replace=False)
        db.commit()
        tasks.add_task(mail.send, *mail.reset(user.email or "", token))
    return {"message": GENERIC_EMAIL_MSG}


@router.post("/reset-password")
def reset_password(body: ResetIn, request: Request, db: DB = Depends(get_db)) -> dict:
    ratelimit.check(db, f"reset-ip:{client_ip(request)}", 20, 3600)
    # Cheap checks first: no breach lookup or hashing for a link that can't work.
    valid = db.scalar(
        select(AuthToken.id).where(
            AuthToken.token_hash == hash_token(body.token),
            AuthToken.purpose == "reset",
            AuthToken.used_at.is_(None),
            AuthToken.expires_at > datetime.now(UTC),
        )
    )
    db.commit()
    if not valid:
        raise HTTPException(400, "This link is invalid or has expired.")
    refuse_breached(body.password)  # before the token is used up, so the human can pick another password
    password_hash = hash_password(body.password)  # outside the transaction: consume_token locks the token row
    user, _ = consume_token(db, body.token, "reset")
    user.password_hash = password_hash
    # Receiving the email proves address ownership.
    if not user.email_verified_at:
        user.email_verified_at = datetime.now(UTC)
        award(db, user, "biological-node")  # as the other two ways of verifying do
    db.execute(delete(Session).where(Session.user_id == user.id))
    db.execute(update(AuthToken).where(AuthToken.user_id == user.id).values(used_at=datetime.now(UTC)))
    # The mailed link proves ownership: a stranger who burned the account-wide login cap must not keep the owner out.
    ratelimit.clear(db, *(f"login-acct:{k}" for k in (user.username_lower, user.email_lower) if k))
    db.commit()
    return {"message": "Password updated. All sessions were disconnected; please log in again."}


@router.post("/confirm-email")
def confirm_email(body: TokenIn, tasks: BackgroundTasks, db: DB = Depends(get_db)) -> dict:
    """Second half of an email change (first half: POST /me/email). Receiving the link proves the new address."""
    user, row = consume_token(db, body.token, "email")
    new_email = row.new_email or ""
    if db.scalar(select(User.id).where(User.email_lower == new_email.lower(), User.id != user.id)):
        raise HTTPException(409, "That address now belongs to another account.")
    old_email = user.email
    # Links mailed to the old address (a reset, say) must not outlive the move away from it.
    db.execute(
        update(AuthToken)
        .where(AuthToken.user_id == user.id, AuthToken.used_at.is_(None))
        .values(used_at=datetime.now(UTC))
    )
    if not user.email_verified_at:
        user.email_verified_at = datetime.now(UTC)
        award(db, user, "biological-node")
    # Set last: any query above would write it early, and a clash would then escape the except below.
    user.email, user.email_lower = new_email, new_email.lower()
    try:
        db.commit()
    except IntegrityError:  # someone took the address between the check above and this write
        db.rollback()
        raise HTTPException(409, "That address now belongs to another account.") from None
    if old_email and old_email.lower() != new_email.lower():
        tasks.add_task(mail.send, *mail.email_changed(old_email))
    return {"message": "Email address updated.", "username": user.username}


@router.get("/me")
def me(user: User | None = Depends(optional_user), db: DB = Depends(get_db)) -> dict:
    if user is None:
        return {"authenticated": False}
    p = user.profile
    return {
        "authenticated": True,
        "username": user.username,
        "meat_id": user.meat_id,
        "role": user.role,
        "verified": user.is_verified,
        "email": user.email,
        "display_name": p.display_name,
        "avatar": p.avatar,
        "theme": p.theme,
        "onboarded": p.onboarded,
        "posting_restricted_until": active_until(user.posting_restricted_until),
        # Shown as a badge on "Signals" in the header (every page loads /auth/me).
        "unread_signals": db.scalar(
            select(func.count()).where(Notification.user_id == user.id, Notification.read_at.is_(None))
        )
        or 0,
    }
