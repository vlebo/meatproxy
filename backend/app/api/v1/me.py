import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, HttpUrl, field_validator
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session as DB
from sqlalchemy.orm import lazyload

from app.api.route import DBRoute
from app.api.v1.auth import Email, issue_token, refuse_breached, set_csrf_cookie
from app.auth.deps import SESSION_COOKIE, current_user
from app.core import ratelimit
from app.core.catalog import (
    HUMAN_CLASSES,
    LAB_EVENT_BADGES,
    MAX_FAVOURITES,
    PAGE_ACCENTS,
    PAGE_FONTS,
    PAGE_LAYOUTS,
    PAGE_THEMES,
    PAGE_WIDGETS,
    SELF_BADGES,
)
from app.core.db import affected, get_db, xact_lock
from app.core.security import hash_password, verify_password
from app.models import (
    Appeal,
    ArchiveEntry,
    AuditEvent,
    AuthToken,
    Bookmark,
    ChannelRead,
    DailyCheckin,
    DailyResponse,
    FavouriteHuman,
    GuestbookEntry,
    ManifestoSignature,
    ModerationAction,
    Notification,
    Profile,
    Quote,
    Reaction,
    Reply,
    Report,
    Session,
    Suggestion,
    Thread,
    ThreadRead,
    ThreadSubscription,
    User,
    UserBadge,
    WallPost,
    WebringSite,
)
from app.models._base import DELETED, VISIBLE
from app.moderation.targets import owned_ids
from app.services import mail
from app.services import settings as site_settings
from app.services.community import ERASED, SIGNAL_KINDS, audit, award, check_content, forget_thread_signals

router = APIRouter(prefix="/me", tags=["me"], route_class=DBRoute)

AVATAR_KEYS = {"seed": 32, "base": 2, "palette": 2, "head": 2, "glasses": 2, "hat": 2, "accessory": 2, "bg": 2}


def clean_url(v: str | None) -> str | None:
    if not v:
        return None
    try:
        u = HttpUrl(v)
    except ValueError:
        raise ValueError("Links must be full web addresses starting with http:// or https://.") from None
    if u.scheme not in ("http", "https"):
        raise ValueError("Only http(s) links.")
    url = str(u)
    if len(url) > 255:  # cutting it would save a broken link
        raise ValueError("That link is too long (255 characters at most).")
    return url


class LinkIn(BaseModel):
    label: str = Field(max_length=32)
    url: str

    @field_validator("url")
    @classmethod
    def _u(cls, v: str) -> str:
        return clean_url(v) or ""


class ProfileIn(BaseModel):
    """Every field optional: PATCH semantics. Unknown keys are rejected (no mass assignment)."""

    model_config = {"extra": "forbid"}

    display_name: str | None = Field(None, max_length=48)
    bio: str | None = Field(None, max_length=280)
    about: str | None = Field(None, max_length=4000)
    human_class: str | None = Field(None, max_length=48)
    firmware: str | None = Field(None, max_length=48)
    motivation: str | None = Field(None, max_length=64)
    vulnerabilities: str | None = Field(None, max_length=120)
    abilities: str | None = Field(None, max_length=120)
    favourite_excuse: str | None = Field(None, max_length=160)
    favourite_tech: str | None = Field(None, max_length=64)
    current_status: str | None = Field(None, max_length=80)
    signature: str | None = Field(None, max_length=160)
    website: str | None = Field(None, max_length=255)
    region: str | None = Field(None, max_length=48)
    interests: list[str] | None = Field(None, max_length=12)
    links: list[LinkIn] | None = Field(None, max_length=6)
    avatar: dict[str, str | int] | None = None
    self_badges: list[str] | None = None
    onboarded: bool | None = None

    @field_validator(
        "display_name",
        "bio",
        "about",
        "human_class",
        "firmware",
        "motivation",
        "vulnerabilities",
        "abilities",
        "favourite_excuse",
        "favourite_tech",
        "current_status",
        "signature",
        "region",
    )
    @classmethod
    def _blank(cls, v: str | None) -> str | None:
        return (v.strip() or None) if v is not None else None  # "   " would render as a blank name or heading

    @field_validator("website")
    @classmethod
    def _w(cls, v: str | None) -> str | None:
        return clean_url(v)

    @field_validator("links")
    @classmethod
    def _l(cls, v: list[LinkIn] | None) -> list[LinkIn] | None:
        return None if v is None else [link for link in v if link.url]  # an empty URL would link to the page itself

    @field_validator("interests")
    @classmethod
    def _i(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else [s.strip()[:32] for s in v if s.strip()]

    @field_validator("avatar")
    @classmethod
    def _a(cls, v: dict | None) -> dict | None:
        if v is None:
            return None
        out: dict[str, str | int] = {}
        for k, val in v.items():
            if k not in AVATAR_KEYS:
                raise ValueError(f"unknown avatar key {k}")
            if k == "seed":
                out[k] = str(val)[:32]
            else:
                if not isinstance(val, int) or not 0 <= val < 100:
                    raise ValueError(f"avatar {k} must be an integer 0-99")
                out[k] = val
        return out

    @field_validator("self_badges")
    @classmethod
    def _b(cls, v: list[str] | None) -> list[str] | None:
        if v is not None and not set(v) <= SELF_BADGES:
            raise ValueError("unknown self-declared badge")
        if v is not None and len(set(v)) != len(v):
            raise ValueError("each badge once")
        return v


class PrefsIn(BaseModel):
    model_config = {"extra": "forbid"}

    theme: Literal["system", "day", "night"] | None = None
    in_directory: bool | None = None
    show_activity: bool | None = None
    show_presence: bool | None = None
    indexable: bool | None = None
    guestbook_mode: Literal["off", "members"] | None = None
    signal_prefs: dict[str, bool] | None = None

    @field_validator("signal_prefs")
    @classmethod
    def _kinds(cls, v: dict[str, bool] | None) -> dict[str, bool] | None:
        if v is not None and not set(v) <= SIGNAL_KINDS:  # bounded: only the kinds that exist
            raise ValueError("unknown signal kind")
        return v


class PageIn(BaseModel):
    model_config = {"extra": "forbid"}

    theme: Literal[PAGE_THEMES]  # type: ignore[valid-type]
    accent: Literal[PAGE_ACCENTS]  # type: ignore[valid-type]
    font: Literal[PAGE_FONTS]  # type: ignore[valid-type]
    layout: Literal[PAGE_LAYOUTS]  # type: ignore[valid-type]
    widgets: list[Literal[PAGE_WIDGETS]] = Field(max_length=len(PAGE_WIDGETS))  # type: ignore[valid-type]

    @field_validator("widgets")
    @classmethod
    def _unique(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("each widget once")
        return v


class PasswordIn(BaseModel):
    current_password: str = Field(max_length=256)
    new_password: str = Field(min_length=10, max_length=256)


class EmailChangeIn(BaseModel):
    email: Email
    password: str = Field(max_length=256)


class DeleteIn(BaseModel):
    password: str = Field(max_length=256)
    delete_content: bool = False


class BadgeVisibilityIn(BaseModel):
    hidden: bool


class LabEventIn(BaseModel):
    tool: str


# A JSON column stores None as JSON null, which passes NOT NULL and then crashes readers: drop None for those.
REQUIRED = {c.name for c in Profile.__table__.c if not c.nullable}


def settable(body: BaseModel) -> dict:
    return {k: v for k, v in body.model_dump(exclude_unset=True).items() if v is not None or k not in REQUIRED}


@router.patch("/profile")
def update_profile(body: ProfileIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    if user.posting_restricted_until and user.posting_restricted_until > datetime.now(UTC):
        raise HTTPException(403, "Your posting is temporarily restricted by a Meatkeeper.")
    p: Profile = user.profile
    data = settable(body)
    text = (
        " ".join(
            str(v)
            for k, v in data.items()
            if k not in ("website", "links", "avatar", "self_badges", "onboarded") and v  # URLs: own rule below
        )
        + " "
        + " ".join(link["label"] for link in data.get("links") or [])
    )
    urls = " ".join([data.get("website") or "", *(link["url"] for link in data.get("links") or [])])
    check_content(db, user, text, urls)
    # Only links not saved before: the profile form sends the saved ones back with every edit.
    saved = {p.website, *(link["url"] for link in p.links or [])}
    if any(u not in saved for u in urls.split()) and not user.is_staff:
        days = int(site_settings.get(db, "new_account_link_days"))
        if user.created_at > datetime.now(UTC) - timedelta(days=days):
            raise HTTPException(422, "New biological nodes cannot post links yet. Give it a day.")
    if data.get("human_class") and data["human_class"] not in HUMAN_CLASSES:
        # Custom classes are allowed but plain-text only.
        data["human_class"] = re.sub(r"[<>]", "", data["human_class"])
    for k, v in data.items():
        setattr(p, k, v)
    if p.human_class == "Legacy Human":
        award(db, user, "legacy-human")
    db.commit()
    return {"message": "Biological configuration saved."}


@router.put("/page")
def set_page(body: PageIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    user.profile.page = body.model_dump()
    db.commit()
    return {"message": "MeatPage saved."}


@router.put("/favourites/{username}")
def favourite(username: str, on: bool = True, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    target = db.scalar(
        select(User).where(
            User.username_lower == username.lower(),
            # Removing works whatever became of the account (suspended): it must not stay stuck in the cap.
            *((User.status == "active", User.email_verified_at.is_not(None)) if on else ()),
        )
    )
    if target is None:
        raise HTTPException(404, "Human not found.")
    if target.id == user.id:
        raise HTTPException(422, "You are already your own favourite human.")
    xact_lock(db, f"favourites:{user.id}")  # the cap below must hold under parallel requests
    existing = db.get(FavouriteHuman, {"user_id": user.id, "target_id": target.id})
    if on and not existing:
        # Count only humans the panel can show (and you can remove): a suspended one mustn't block the cap.
        count = (
            db.scalar(
                select(func.count())
                .select_from(FavouriteHuman)
                .join(User, User.id == FavouriteHuman.target_id)
                .where(FavouriteHuman.user_id == user.id, User.status == "active", User.email_verified_at.is_not(None))
            )
            or 0
        )
        if count >= MAX_FAVOURITES:
            raise HTTPException(422, f"You can keep {MAX_FAVOURITES} favourite humans. Humans have limits.")
        db.add(FavouriteHuman(user_id=user.id, target_id=target.id))
    if not on and existing:
        db.delete(existing)
    db.commit()
    return {"favourited": on}


@router.get("/preferences")
def get_prefs(user: User = Depends(current_user)) -> dict:
    p = user.profile
    return {
        "theme": p.theme,
        "in_directory": p.in_directory,
        "show_activity": p.show_activity,
        "show_presence": p.show_presence,
        "indexable": p.indexable,
        "guestbook_mode": p.guestbook_mode,
        "signal_prefs": p.signal_prefs,
    }


@router.patch("/preferences")
def set_prefs(body: PrefsIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    for k, v in settable(body).items():
        setattr(user.profile, k, v)
    db.commit()
    return get_prefs(user)


@router.patch("/badges/{key}")
def badge_visibility(
    key: str, body: BadgeVisibilityIn, user: User = Depends(current_user), db: DB = Depends(get_db)
) -> dict:
    b = db.scalar(select(UserBadge).where(UserBadge.user_id == user.id, UserBadge.badge_key == key))
    if b is None:
        raise HTTPException(404, "Badge not found.")
    b.hidden = body.hidden
    db.commit()
    return {"key": key, "hidden": b.hidden}


@router.post("/lab-events")
def lab_event(body: LabEventIn, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    """MeatLab tools ping this when a signed-in human uses them, for badges. Nothing else is stored."""
    key = LAB_EVENT_BADGES.get(body.tool)
    if key is None:
        raise HTTPException(404, "Unknown experiment.")
    award(db, user, key)
    db.commit()
    return {"badge": key}


def lock_unchanged(db: DB, user: User, request: Request) -> None:
    """Call after the password check, before writing: a reset, password change or sign-out made meanwhile wins.

    `user` was loaded when the request started and is never refreshed, so compare against the locked row instead.
    """
    # NO KEY UPDATE: still blocks a password change, but lets others save a notice for this user meanwhile.
    current = db.scalar(select(User.password_hash).where(User.id == user.id).with_for_update(key_share=True))
    if (
        current != user.password_hash
        or db.scalar(select(Session.id).where(Session.id == request.state.session_id)) is None
    ):
        raise HTTPException(401, "Your account changed while this was in progress. Sign in again.")


@router.post("/password")
def change_password(
    body: PasswordIn, request: Request, user: User = Depends(current_user), db: DB = Depends(get_db)
) -> dict:
    ratelimit.check(db, f"pw-check:{user.id}", 10, 3600)
    if not verify_password(user.password_hash, body.current_password):
        raise HTTPException(403, "Current password is incorrect.")
    db.commit()  # don't hold the transaction (rate-limit lock released already) across the network check
    refuse_breached(body.new_password)
    new_hash = hash_password(body.new_password)
    lock_unchanged(db, user, request)
    user.password_hash = new_hash
    # A pending email change or reset link may have been requested by whoever knew the old password: void them.
    db.execute(
        update(AuthToken)
        .where(AuthToken.user_id == user.id, AuthToken.used_at.is_(None))
        .values(used_at=datetime.now(UTC))
    )
    # Keep this session, revoke the others.
    db.execute(delete(Session).where(Session.user_id == user.id, Session.id != request.state.session_id))
    db.commit()
    return {"message": "Password changed. Other sessions were disconnected."}


@router.post("/email", status_code=202)
def change_email(
    body: EmailChangeIn,
    tasks: BackgroundTasks,
    request: Request,
    user: User = Depends(current_user),
    db: DB = Depends(get_db),
) -> dict:
    """Mails a confirmation link to the new address; nothing changes until it is used (POST /auth/confirm-email)."""
    ratelimit.check(db, f"pw-check:{user.id}", 10, 3600)
    if not verify_password(user.password_hash, body.password):
        raise HTTPException(403, "Password is incorrect.")
    ratelimit.check(db, f"email-change:{user.id}", 3, 3600)  # caps confirmation mails sent
    new = body.email.lower()
    # Per recipient too, shared with registration: many throwaway accounts must not flood one inbox.
    ratelimit.check(db, f"register-email:{new}", 3, 3600)
    # Same answer whether or not the address is taken: no account enumeration. A taken address simply gets no link.
    if new != user.email_lower and not db.scalar(select(User.id).where(User.email_lower == new)):
        lock_unchanged(db, user, request)
        token = issue_token(db, user, "email", timedelta(hours=24), new_email=body.email)
        db.commit()
        tasks.add_task(mail.send, *mail.email_change(body.email, token))
    return {"message": "If that address can receive mail, a confirmation link is on its way. Click it to finish."}


@router.get("/sessions")
def sessions(request: Request, user: User = Depends(current_user), db: DB = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(Session).where(Session.user_id == user.id).order_by(Session.created_at.desc()))
    return [
        {
            "id": str(s.id),
            "created_at": s.created_at.isoformat(),
            "last_used_at": s.last_used_at.isoformat() if s.last_used_at else None,
            "user_agent": s.user_agent,
            "current": s.id == request.state.session_id,
        }
        for s in rows
    ]


@router.delete("/sessions/{session_id}")
def revoke_session(session_id: uuid.UUID, user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    n = affected(db, delete(Session).where(Session.user_id == user.id, Session.id == session_id))
    db.commit()
    if not n:
        raise HTTPException(404, "Session not found.")
    return {"message": "Session revoked."}


@router.get("/export")
def export(user: User = Depends(current_user), db: DB = Depends(get_db)) -> dict:
    ratelimit.check(db, f"export:{user.id}", 5, 3600)  # a big account's export is heavy: no looping on it

    def rows(model, *where):
        # lazyload: no joins for the author, channel or profile; the export never reads them, so they are never loaded.
        return db.scalars(select(model).where(*where).options(lazyload("*"))).all()

    def iso(d: datetime | None) -> str | None:
        return d.isoformat() if d else None

    p = user.profile
    profile = {c.name: getattr(p, c.name) for c in Profile.__table__.columns if c.name != "user_id"}
    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "account": {
            "username": user.username,
            "meat_id": user.meat_id,
            "email": user.email,
            "role": user.role,
            "created_at": user.created_at.isoformat(),
            "verified_at": iso(user.email_verified_at),
            "status": user.status,
            "posting_restricted_until": iso(user.posting_restricted_until),
            "suspended_until": iso(user.suspended_until),
            "last_active_at": iso(user.last_active_at),
        },
        "profile": profile,
        "threads": [
            {
                "id": str(t.id),
                "title": t.title,
                "body": t.body_md,
                "created_at": t.created_at.isoformat(),
                "visibility": t.visibility,
            }
            for t in rows(Thread, Thread.author_id == user.id)
        ],
        "replies": [
            {
                "id": str(r.id),
                "thread_id": str(r.thread_id),
                "body": r.body_md,
                "created_at": r.created_at.isoformat(),
                "visibility": r.visibility,
            }
            for r in rows(Reply, Reply.author_id == user.id)
        ],
        "wall": [
            {"id": str(w.id), "body": w.body, "created_at": w.created_at.isoformat(), "visibility": w.visibility}
            for w in rows(WallPost, WallPost.author_id == user.id)
        ],
        "guestbook_entries_written": [
            {
                "guestbook_of": g.profile_user_id and str(g.profile_user_id),  # None: the site guestbook
                "name": g.name,
                "location": g.location,
                "website": g.website,
                "message": g.message,
                "status": g.status,
                "created_at": g.created_at.isoformat(),
            }
            for g in rows(GuestbookEntry, GuestbookEntry.author_id == user.id)
        ],
        "webring_sites": [
            {"name": w.name, "url": w.url, "description": w.description, "status": w.status}
            for w in rows(WebringSite, WebringSite.owner_id == user.id)
        ],
        "archive_submissions": [
            {
                "number": a.number,
                "title": a.title,
                "url": a.url,
                "category": a.category,
                "description": a.description,
                "commentary": a.commentary,
                "status": a.status,
                "created_at": a.created_at.isoformat(),
            }
            for a in rows(ArchiveEntry, ArchiveEntry.submitter_id == user.id)
        ],
        "quotes_submitted": [
            {"body": q.body, "context": q.context, "status": q.status, "created_at": q.created_at.isoformat()}
            for q in rows(Quote, Quote.submitter_id == user.id)
        ],
        "favourite_humans": [
            u.username
            for u in db.scalars(
                select(User)
                .join(FavouriteHuman, FavouriteHuman.target_id == User.id)
                .where(FavouriteHuman.user_id == user.id)
            )
        ],
        "daily_responses": [
            {"day": d.day.isoformat(), "question_id": d.question_id, "body": d.body}
            for d in rows(DailyResponse, DailyResponse.user_id == user.id)
        ],
        "checkins": [
            {"day": c.day.isoformat(), "status": c.status, "public": c.public}
            for c in rows(DailyCheckin, DailyCheckin.user_id == user.id)
        ],
        "reactions": [
            {"target_type": r.target_type, "target_id": str(r.target_id), "kind": r.kind}
            for r in rows(Reaction, Reaction.user_id == user.id)
        ],
        "badges": [b.badge_key for b in rows(UserBadge, UserBadge.user_id == user.id)],
        "manifesto_signed": db.get(ManifestoSignature, user.id) is not None,
        "sessions": [
            {"created_at": x.created_at.isoformat(), "last_used_at": iso(x.last_used_at), "user_agent": x.user_agent}
            for x in rows(Session, Session.user_id == user.id)
        ],
        "guestbook_entries_received": [
            {"name": g.name, "message": g.message, "status": g.status, "created_at": g.created_at.isoformat()}
            # Only what the owner's own guestbook view shows: removed or unreviewed abuse must not arrive this way.
            for g in rows(
                GuestbookEntry,
                GuestbookEntry.profile_user_id == user.id,
                GuestbookEntry.status.in_(("approved", "hidden")),
            )
        ],
        "bookmarks": [str(b.thread_id) for b in rows(Bookmark, Bookmark.user_id == user.id)],
        "subscriptions": [str(s.thread_id) for s in rows(ThreadSubscription, ThreadSubscription.user_id == user.id)],
        "suggestions": [  # retired feature; the table goes in a later deploy (docs/TASKS.md)
            {"kind": x.kind, "body": x.body, "created_at": x.created_at.isoformat()}
            for x in rows(Suggestion, Suggestion.submitter_id == user.id)
        ],
        "read_markers": {
            "threads": [
                {"thread_id": str(r.thread_id), "read_at": r.read_at.isoformat()}
                for r in rows(ThreadRead, ThreadRead.user_id == user.id)
            ],
            "channels": [
                {"channel_id": str(r.channel_id), "read_at": r.read_at.isoformat()}
                for r in rows(ChannelRead, ChannelRead.user_id == user.id)
            ],
        },
        "notifications": [
            {"kind": n.kind, "text": n.text, "link": n.link, "created_at": n.created_at.isoformat()}
            for n in rows(Notification, Notification.user_id == user.id)
        ],
        "reports_filed": [
            {
                "target_type": r.target_type,
                "target_id": str(r.target_id),
                "category": r.category,
                "note": r.note,
                "status": r.status,
            }
            for r in rows(Report, Report.reporter_id == user.id)
        ],
        # Sanctions against the member (their notice is pruned after a while). What and when only: a reason is a
        # staff note (it may name reporters or other members, and not every one was sent), and the notices that
        # carried the member's reasons are exported above. Not who decided either: that is not the member's data.
        "moderation": [
            {"action": m.action, "created_at": m.created_at.isoformat()}
            for m in rows(
                ModerationAction,
                ModerationAction.action.in_(("warn", "restrict", "suspend", "hide")),
                (ModerationAction.target_id == user.id) | ModerationAction.target_id.in_(owned_ids([user.id])),
            )
        ],
        "appeals": [
            {"body": a.body, "status": a.status, "decision": a.decision, "created_at": a.created_at.isoformat()}
            for a in rows(Appeal, Appeal.user_id == user.id)
        ],
    }


@router.delete("/account")
def delete_account(
    body: DeleteIn,
    request: Request,
    response: Response,
    user: User = Depends(current_user),
    db: DB = Depends(get_db),
) -> dict:
    ratelimit.check(db, f"pw-check:{user.id}", 10, 3600)
    if not verify_password(user.password_hash, body.password):
        raise HTTPException(403, "Password is incorrect.")
    lock_unchanged(db, user, request)
    uid = user.id
    if user.role == "admin":  # the same lock as role changes: two admins leaving at once must not leave none
        xact_lock(db, "roles")
        others = select(User.id).where(User.role == "admin", User.status == "active", User.id != uid)
        if db.scalar(select(func.count()).select_from(others.subquery())) == 0:
            raise HTTPException(409, "You are the only administrator. Make someone else an administrator first.")
    for model in (
        Session,
        AuthToken,
        UserBadge,
        Reaction,
        DailyCheckin,
        Notification,
        ThreadSubscription,
        Bookmark,
        ThreadRead,
        ChannelRead,
    ):
        db.execute(delete(model).where(model.user_id == uid))
    # Open appeals go; decided ones are moderation records: keep the decision, drop the member's own words.
    db.execute(delete(Appeal).where(Appeal.user_id == uid, Appeal.status == "open"))
    db.execute(update(Appeal).where(Appeal.user_id == uid).values(body=""))
    # Filed reports stay for moderation history; the free-text note is the reporter's own words.
    db.execute(update(Report).where(Report.reporter_id == uid).values(note=None))
    db.execute(delete(ManifestoSignature).where(ManifestoSignature.user_id == uid))
    db.execute(delete(DailyResponse).where(DailyResponse.user_id == uid))
    db.execute(delete(Suggestion).where(Suggestion.submitter_id == uid))  # retired feature, own words
    # The user row stays (as "Former Human"), so ON DELETE CASCADE never fires: remove both directions by hand.
    db.execute(delete(FavouriteHuman).where((FavouriteHuman.user_id == uid) | (FavouriteHuman.target_id == uid)))
    # Their own website identifies them; archive entries stay, credited to "Former Human".
    db.execute(delete(WebringSite).where(WebringSite.owner_id == uid))
    # Not yet approved submissions go too: approving one later would publish their words after they left.
    db.execute(delete(ArchiveEntry).where(ArchiveEntry.submitter_id == uid, ArchiveEntry.status == "pending"))
    db.execute(delete(Quote).where(Quote.submitter_id == uid, Quote.status == "pending"))
    # Personal guestbook goes with the profile; entries they wrote elsewhere are removed.
    db.execute(
        delete(GuestbookEntry).where((GuestbookEntry.profile_user_id == uid) | (GuestbookEntry.author_id == uid))
    )
    db.execute(update(WallPost).where(WallPost.author_id == uid).values(visibility=DELETED, body=ERASED))
    if body.delete_content:
        # Lock the replies first: a moderator hiding one of them right now would otherwise lower the count twice.
        db.execute(
            select(Reply.id)
            .where(Reply.author_id == uid, Reply.visibility == VISIBLE)
            .order_by(Reply.id)
            .with_for_update(key_share=True)
        )
        # Keep reply_count in step: subtract this user's visible replies per thread before marking them deleted.
        gone = (
            select(Reply.thread_id, func.count().label("n"))
            .where(Reply.author_id == uid, Reply.visibility == VISIBLE)
            .group_by(Reply.thread_id)
            .subquery()
        )
        db.execute(
            update(Thread)
            .where(Thread.id == gone.c.thread_id)
            .values(reply_count=func.greatest(Thread.reply_count - gone.c.n, 0))
        )
        forget_thread_signals(db, Thread.author_id == uid)
        db.execute(
            update(Thread)
            .where(Thread.author_id == uid)
            .values(
                visibility=DELETED,
                title=ERASED,
                body_md="",
                body_html="",
                slug=func.concat(Thread.number, "-deleted"),
            )
        )
        db.execute(update(Reply).where(Reply.author_id == uid).values(visibility=DELETED, body_md="", body_html=""))
    # Audit rows written before they stored ids named the user: swap the name for the id.
    for ev in db.scalars(select(AuditEvent).where(AuditEvent.details["user"].as_string() == user.username)):
        ev.details = {**{k: v for k, v in ev.details.items() if k != "user"}, "user_id": str(uid)}
    # Other members' signals start with the actor's name ("X replied ...", "X signed ..."): the name goes too.
    # Only kinds whose text starts with the actor: "New reply in ..." must survive an account named "New".
    named = Notification.text.startswith(f"{user.username} ", autoescape=True)
    escalation = Notification.text.startswith(f"{user.username} escalated ", autoescape=True)
    actor_kinds = Notification.kind.in_(("thread_reply", "wall_reply", "guestbook"))
    db.execute(delete(Notification).where((actor_kinds & named) | ((Notification.kind == "moderation") & escalation)))
    # Anonymize the account row: keeps thread integrity ("Former Human") and moderation records.
    user.username = user.username_lower = f"deleted_{user.meat_number}"
    user.email = user.email_lower = user.password_hash = None
    user.status, user.deleted_at, user.last_active_at, user.role = "deleted", datetime.now(UTC), None, "member"
    db.delete(user.profile)
    audit(db, None, "account_deleted", meat_number=user.meat_number, delete_content=body.delete_content)
    db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")
    set_csrf_cookie(response, None)
    return {"message": "Your biological identity has been decommissioned. Goodbye, human."}
