import uuid
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal, cast

import regex
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session as DB

from app.api.route import DBRoute
from app.api.v1.auth import active_until
from app.auth.deps import admin, moderator
from app.core.catalog import DEFAULT_SETTINGS, REACTIONS
from app.core.db import get_db, xact_lock
from app.models import (
    Appeal,
    ArchiveEntry,
    AuditEvent,
    Channel,
    DailyQuestion,
    GuestbookEntry,
    ModerationAction,
    Quote,
    Reply,
    Report,
    Session,
    Thread,
    User,
    WallPost,
    WebringSite,
)
from app.models._base import DELETED, HIDDEN, VISIBLE
from app.moderation.targets import TARGETS, describe, owned_ids, owner_of, resolve
from app.schemas import public
from app.services import settings as site_settings
from app.services import unread
from app.services.community import (
    audit,
    award,
    count_reply,
    forget_thread_signals,
    forget_wall_reply_signal,
    reply_urls,
    signal,
)

router = APIRouter(prefix="/admin", tags=["admin"], route_class=DBRoute)

REVIEWABLE = (GuestbookEntry, ArchiveEntry, WebringSite, Quote)
REASON_REQUIRED = {"hide", "reject", "warn", "restrict", "suspend", "lock", "move", "uphold_appeal"}


class ActionIn(BaseModel):
    action: Literal[
        "approve",
        "reject",
        "hide",
        "restore",
        "lock",
        "unlock",
        "pin",
        "unpin",
        "move",
        "warn",
        "restrict",
        "suspend",
        "unsuspend",
        "escalate",
        "resolve_report",
        "dismiss_report",
        "uphold_appeal",
        "overturn_appeal",
    ]
    target_type: str
    target_id: uuid.UUID
    reason: str | None = Field(None, max_length=1000)
    report_id: uuid.UUID | None = None
    days: int | None = Field(None, ge=1, le=3650)
    channel: str | None = None


def queue_counts(db: DB) -> dict:
    return {
        "reports": db.scalar(select(func.count()).where(Report.status == "open")) or 0,
        "guestbook": db.scalar(select(func.count()).where(GuestbookEntry.status == "pending")) or 0,
        "archive": db.scalar(select(func.count()).where(ArchiveEntry.status == "pending")) or 0,
        "webring": db.scalar(select(func.count()).where(WebringSite.status == "pending")) or 0,
        "quotes": db.scalar(select(func.count()).where(Quote.status == "pending")) or 0,
        "appeals": db.scalar(select(func.count()).where(Appeal.status == "open")) or 0,
    }


@router.get("/overview")
def overview(_: User = Depends(moderator), db: DB = Depends(get_db)) -> dict:
    week = datetime.now(UTC) - timedelta(days=7)
    recent = db.scalars(select(ModerationAction).order_by(ModerationAction.created_at.desc()).limit(10)).all()
    return {
        "accounts": db.scalar(select(func.count()).where(User.status != "deleted")) or 0,
        "verified": db.scalar(select(func.count()).where(User.email_verified_at.is_not(None), User.status != "deleted"))
        or 0,
        "new_registrations_7d": db.scalar(select(func.count()).where(User.created_at >= week)) or 0,
        "public_threads": db.scalar(select(func.count()).where(Thread.visibility == VISIBLE)) or 0,
        "public_transmissions": db.scalar(select(func.count()).where(WallPost.visibility == VISIBLE)) or 0,
        "queues": queue_counts(db),
        "recent_actions": [action_out(a) for a in recent],
    }


def action_out(a: ModerationAction) -> dict:
    return {
        "id": str(a.id),
        "action": a.action,
        "target_type": a.target_type,
        "target_id": str(a.target_id),
        "reason": a.reason,
        "moderator": a.moderator.username if a.moderator else None,
        "created_at": a.created_at.isoformat(),
    }


def load_targets(db: DB, refs: Sequence[tuple[str, uuid.UUID]]) -> dict[tuple[str, uuid.UUID], Any]:
    """Moderation targets by (type, id): one query per target type, not one per row."""
    targets: dict[tuple[str, uuid.UUID], Any] = {}
    for kind in {k for k, _ in refs}:
        model: Any = TARGETS.get(kind)  # every target model has an id column
        ids = [i for k, i in refs if k == kind]
        if model is not None:
            targets.update({(kind, o.id): o for o in db.scalars(select(model).where(model.id.in_(ids))).unique()})
    return targets


def restorable_states(obj: Any) -> tuple[str, ...]:
    """States a moderator's restore may undo. Never a pending submission or an owner-hidden guestbook entry."""
    if isinstance(obj, REVIEWABLE):
        return ("rejected",) if isinstance(obj, GuestbookEntry) else ("hidden", "rejected")
    return (HIDDEN,)


def can_restore(obj: Any) -> bool:
    state = getattr(obj, "status", None) if isinstance(obj, REVIEWABLE) else getattr(obj, "visibility", None)
    return obj is not None and state in restorable_states(obj)


@router.get("/reports")
def reports(
    status: str = "open",
    page: int = Query(1, ge=1, le=1000),
    per_page: int = Query(25, ge=1, le=50),
    _: User = Depends(moderator),
    db: DB = Depends(get_db),
) -> dict:
    q = select(Report).where(Report.status == status)
    rows, total = public.paginate(db, q, page, per_page, Report.created_at)
    targets = load_targets(db, [(r.target_type, r.target_id) for r in rows])
    urls = reply_urls(db, [o for o in targets.values() if isinstance(o, Reply)])
    items = [
        {
            "id": str(r.id),
            "target_type": r.target_type,
            "target_id": str(r.target_id),
            "category": r.category,
            "note": r.note,
            "created_at": r.created_at.isoformat(),
            "target": describe(db, r.target_type, targets.get((r.target_type, r.target_id)), urls),
            "restorable": can_restore(targets.get((r.target_type, r.target_id))),
        }
        for r in rows
    ]
    return public.page(items, page, per_page, total)


Queued = GuestbookEntry | ArchiveEntry | WebringSite | Quote
QUEUE_MODELS: dict[str, type[Queued]] = {
    "guestbook": GuestbookEntry,
    "archive": ArchiveEntry,
    "webring": WebringSite,
    "quotes": Quote,
}


@router.get("/queue/{kind}")
def queue(
    kind: Literal["guestbook", "archive", "webring", "quotes", "appeals"],
    mod: User = Depends(moderator),
    db: DB = Depends(get_db),
) -> list[dict]:
    if kind == "appeals":
        if mod.role != "admin":  # appeals are decided by admins, and may be about this moderator's own decision
            raise HTTPException(403, "Appeals are for administrators.")
        rows = db.scalars(select(Appeal).where(Appeal.status == "open").order_by(Appeal.created_at).limit(200)).all()
        return [
            {
                "id": str(a.id),
                "user": a.user.username,
                "user_id": str(a.user_id),
                "body": a.body,
                "created_at": a.created_at.isoformat(),
                "user_status": a.user.status,
            }
            for a in rows
        ]
    model = QUEUE_MODELS[kind]
    stmt = select(model).where(model.status == "pending").order_by(model.created_at).limit(200)
    items = cast(Sequence[Queued], db.scalars(stmt).all())
    return [{"id": str(o.id), "created_at": o.created_at.isoformat(), **describe(db, kind, o)} for o in items]


def may_close(db: DB, mod: User, rep: Report) -> bool:
    """Closing a report about staff (yourself included) is for administrators, like acting on the content."""
    if mod.role == "admin":
        return True
    about = resolve(db, rep.target_type, rep.target_id)
    owner = db.get(User, owner_of(about)) if about is not None and owner_of(about) else None
    return owner is None or not owner.is_staff


# Who may do what. Every action needs a moderator (the route dependency); these are the extra rules.
# - Another staff member's content is for administrators. Your own you may hide or move, but not
#   restore, approve, unlock or unpin: that would overrule an administrator's decision, or skip review.
STAFF_CONTENT_ACTIONS = {"hide", "restore", "reject", "move", "approve", "lock", "unlock", "pin", "unpin"}
NOT_ON_OWN_CONTENT = {"restore", "approve", "unlock", "unpin"}
# - Staff accounts, lifting a suspension, and changing a running restriction or suspension: administrators
#   (in sanction_account, since they depend on the account's current state).
# - Closing a report about staff: administrators (may_close).
# - Appeals: administrators, never their own (decide_appeal).


def load_action_target(db: DB, body: ActionIn) -> Any:
    obj: Any
    if body.target_type == "appeal":
        obj = db.get(Appeal, body.target_id)
    elif body.target_type == "report":
        obj = db.get(Report, body.target_id)
    elif body.target_type in TARGETS:
        obj = resolve(db, body.target_type, body.target_id)
    else:
        raise HTTPException(422, "Unknown target type.")
    if obj is None:
        raise HTTPException(404, "Target not found.")
    return obj


def check_staff_content(db: DB, mod: User, a: str, obj: Any) -> None:
    if a not in STAFF_CONTENT_ACTIONS or mod.role == "admin":
        return
    owner = db.get(User, owner_of(obj)) if owner_of(obj) else None
    if owner is not None and owner.is_staff and (owner.id != mod.id or a in NOT_ON_OWN_CONTENT):
        raise HTTPException(403, "Only administrators can act on staff content.")


def sanction_account(db: DB, mod: User, body: ActionIn, obj: Any, now: datetime) -> None:
    a = body.action
    uid = obj.id if isinstance(obj, User) else owner_of(obj)
    affected_user = db.get(User, uid) if uid else None
    if affected_user is None:
        raise HTTPException(422, "No account attached to this target.")
    # Two moderators acting on one member at once must not undo each other's "never shorten" checks.
    db.refresh(affected_user, with_for_update={"of": User, "key_share": True})
    if affected_user.status == "deleted":
        raise HTTPException(422, "That account was deleted by its owner.")
    if affected_user.is_staff and mod.role != "admin":
        raise HTTPException(403, "Only administrators can act on staff accounts.")
    if affected_user.id == mod.id:
        raise HTTPException(422, "You cannot moderate yourself. Nice try.")
    if a == "unsuspend" and mod.role != "admin":
        raise HTTPException(403, "Lifting a suspension is decided by administrators.")
    apply_sanction(db, mod, body, affected_user, now)


def apply_sanction(db: DB, mod: User, body: ActionIn, affected_user: User, now: datetime) -> None:
    a = body.action
    if a == "warn":
        signal(db, affected_user.id, "moderation", f"A Meatkeeper sent you a warning: {body.reason}")
    elif a == "restrict":
        # Never shortens an existing restriction: that would lift it, which is for administrators.
        until = now + timedelta(days=body.days or 1)
        current = affected_user.posting_restricted_until
        if current and current > until and mod.role != "admin":
            raise HTTPException(403, "A longer restriction is already in place; changing it is for administrators.")
        affected_user.posting_restricted_until = until
        signal(
            db,
            affected_user.id,
            "moderation",
            f"Posting restricted for {body.days or 1} day(s). Reason: {body.reason}",
            "/settings/security",
        )
    elif a == "suspend":
        running = affected_user.status == "suspended" and (
            affected_user.suspended_until is None or affected_user.suspended_until > now
        )
        if running and mod.role != "admin":  # re-suspending shorter would lift it
            raise HTTPException(403, "Already suspended; changing a suspension is for administrators.")
        affected_user.status = "suspended"
        affected_user.suspended_until = now + timedelta(days=body.days) if body.days else None
        db.query(Session).filter(Session.user_id == affected_user.id).delete()
    else:
        affected_user.status, affected_user.suspended_until = "active", None
        affected_user.posting_restricted_until = None


def review_submission(db: DB, mod: User, body: ActionIn, obj: Any, now: datetime) -> None:
    a = body.action
    if not isinstance(obj, REVIEWABLE):
        raise HTTPException(422, "Only queued submissions can be approved or rejected.")
    db.refresh(obj, with_for_update={"of": type(obj), "key_share": True})  # two moderators deciding at once
    if a == "approve" and obj.status != "pending":  # never republish what an owner hid or approve twice
        raise HTTPException(422, "Only pending submissions can be approved.")
    obj.status = "approved" if a == "approve" else "rejected"
    if a == "approve":
        on_approved(db, obj)


def on_approved(db: DB, obj: Any) -> None:
    uid = owner_of(obj)
    if isinstance(obj, WebringSite) and obj.owner:
        award(db, obj.owner, "independent-web")
        signal(
            db, uid, "submission", f"Your website “{obj.name}” joined the webring. Your slug: {obj.slug}", "/webring"
        )
    if isinstance(obj, GuestbookEntry) and obj.author:
        award(db, obj.author, "evidence-of-existence")
    if isinstance(obj, ArchiveEntry):
        signal(db, uid, "submission", f"Your archive submission “{obj.title}” was approved.", f"/archive/{obj.number}")
    if isinstance(obj, Quote):
        link = f"/meatspace/quotes/{obj.number}"
        signal(db, uid, "submission", f"Your quote went live as MEATQUOTE #{obj.number}.", link)


def set_review_status(db: DB, a: str, obj: Any) -> bool:
    # Owners toggle approved/hidden on their own guestbook: moderator removal needs a state they can't undo.
    removed = "rejected" if isinstance(obj, GuestbookEntry) else "hidden"
    db.refresh(obj, with_for_update={"of": type(obj), "key_share": True})  # a second moderator waits here
    if a == "restore" and obj.status not in restorable_states(obj):
        raise HTTPException(422, "Only removed items can be restored; approve pending ones from the queue.")
    # A restored guestbook entry goes back to hidden: the owner may have hidden it before the report.
    # They can make it public again in one click; a moderator must never publish it for them.
    restored = "hidden" if isinstance(obj, GuestbookEntry) and obj.profile_user_id else "approved"
    changed = obj.status != (removed if a == "hide" else restored)
    obj.status = removed if a == "hide" else restored
    return changed


def set_visibility(db: DB, a: str, obj: Any) -> bool:
    # Serialize with an author deleting the same reply/post (OF: author/profile are outer-joined).
    db.refresh(obj, with_for_update={"of": type(obj), "key_share": True})
    # Hide too: hiding a deleted post would make it hidden, which restore would then make public again.
    if obj.visibility == DELETED:
        raise HTTPException(422, "Author-deleted content cannot be hidden or restored by moderators.")
    new_visibility = HIDDEN if a == "hide" else VISIBLE
    if isinstance(obj, Reply) and obj.visibility != new_visibility and VISIBLE in (obj.visibility, new_visibility):
        count_reply(obj.thread, +1 if new_visibility == VISIBLE else -1)
    changed = obj.visibility != new_visibility
    obj.visibility = new_visibility
    return changed


def hide_or_restore(db: DB, mod: User, body: ActionIn, obj: Any, now: datetime) -> None:
    a = body.action
    if isinstance(obj, REVIEWABLE):
        changed = set_review_status(db, a, obj)
    elif hasattr(obj, "visibility"):
        changed = set_visibility(db, a, obj)
    else:
        raise HTTPException(422, "This target cannot be hidden.")
    if a == "hide" and isinstance(obj, Thread):  # members' reply notices would link to a thread they can't open
        forget_thread_signals(db, Thread.id == obj.id)
    if a == "hide" and isinstance(obj, WallPost):  # same for a hidden wall reply's notice
        forget_wall_reply_signal(db, obj)
    if a == "hide" and changed:  # already hidden (a second moderator on the same report): no second notice
        signal(
            db,
            owner_of(obj),
            "moderation",
            f"Your content was hidden by a Meatkeeper. Reason: {body.reason}",
            "/settings/security",
        )


def thread_admin(db: DB, mod: User, body: ActionIn, obj: Any, now: datetime) -> None:
    a = body.action
    if not isinstance(obj, Thread):
        raise HTTPException(422, "Thread actions apply to threads only.")
    if a in ("lock", "unlock"):
        obj.locked = a == "lock"
    elif a in ("pin", "unpin"):
        obj.pinned = a == "pin"
    else:
        ch = db.scalar(select(Channel).where(Channel.slug == body.channel))
        if ch is None:
            raise HTTPException(422, "Unknown channel.")
        if ch.id != obj.channel_id:
            unread.keep_on_move(db, obj.id, obj.channel_id)
            obj.channel_id, obj.moved_at = ch.id, datetime.now(UTC)


def report_action(db: DB, mod: User, body: ActionIn, obj: Any, now: datetime) -> None:
    if not isinstance(obj, Report):
        raise HTTPException(422, "Report actions apply to reports only.")
    if body.action == "escalate":
        if obj.status != "open":
            raise HTTPException(409, "That report is already closed.")
        for adm in db.scalars(select(User).where(User.role == "admin")):
            signal(
                db,
                adm.id,
                "moderation",
                f"{mod.username} escalated a report: {body.reason or ''}",
                "/admin?tab=reports",
            )
    else:
        if not may_close(db, mod, obj):
            raise HTTPException(403, "Only administrators can close reports about staff.")
        obj.status = "resolved" if body.action == "resolve_report" else "dismissed"
        obj.resolved_by, obj.resolved_at = mod.id, now


def decide_appeal(db: DB, mod: User, body: ActionIn, obj: Any, now: datetime) -> None:
    a = body.action
    if not isinstance(obj, Appeal):
        raise HTTPException(422, "Appeal actions apply to appeals only.")
    if mod.role != "admin":
        raise HTTPException(403, "Appeals are decided by administrators.")
    db.refresh(obj, with_for_update={"of": Appeal, "key_share": True})  # two admins deciding at once
    if obj.status != "open":  # overturning an old appeal would lift whatever restriction applies now
        raise HTTPException(409, "That appeal is already decided.")
    if obj.user_id == mod.id:
        raise HTTPException(403, "You cannot decide your own appeal.")
    if obj.user.status == "deleted":
        raise HTTPException(422, "That account was deleted by its owner.")
    obj.status = "upheld" if a == "uphold_appeal" else "overturned"
    outcome = (
        "was rejected: the decision stands."
        if a == "uphold_appeal"
        else "was accepted: the decision is reversed. Removed posts are restored separately by a Meatkeeper."
    )
    obj.decision, obj.decided_by, obj.decided_at = body.reason, mod.id, now
    if a == "overturn_appeal":
        u = obj.user
        u.status, u.suspended_until, u.posting_restricted_until = "active", None, None
    signal(db, obj.user_id, "moderation", f"Your appeal {outcome} {body.reason or ''}".strip())


Handler = Callable[[DB, User, ActionIn, Any, datetime], None]
HANDLERS: dict[str, Handler] = {
    **dict.fromkeys(("warn", "restrict", "suspend", "unsuspend"), sanction_account),
    **dict.fromkeys(("approve", "reject"), review_submission),
    **dict.fromkeys(("hide", "restore"), hide_or_restore),
    **dict.fromkeys(("lock", "unlock", "pin", "unpin", "move"), thread_admin),
    **dict.fromkeys(("resolve_report", "dismiss_report", "escalate"), report_action),
    **dict.fromkeys(("uphold_appeal", "overturn_appeal"), decide_appeal),
}


def close_linked_report(db: DB, mod: User, body: ActionIn, now: datetime) -> None:
    # The action log links the report: one deleted meanwhile is a clear 404, not a failed commit. Nothing is
    # committed yet, so this undoes the action too.
    rep = db.get(Report, body.report_id) if body.report_id else None
    if body.report_id and rep is None:
        raise HTTPException(404, "Report not found.")
    # Acting with a report_id closes that report as resolved.
    if not rep or body.action in ("resolve_report", "dismiss_report", "escalate"):
        return
    # Only an action on the reported content closes its report: not, say, pinning your own thread.
    if (rep.target_type, rep.target_id) != (body.target_type, body.target_id):
        raise HTTPException(422, "That report is about something else.")
    if rep.status == "open" and may_close(db, mod, rep):  # else it stays open for an administrator
        rep.status, rep.resolved_by, rep.resolved_at = "resolved", mod.id, now
        if body.action in ("hide", "reject"):  # the item is gone: every other open report about it is handled too
            # A warning or restriction leaves it up: other reports (maybe for a worse reason) still need a reader.
            db.execute(
                update(Report)
                .where(
                    Report.target_type == rep.target_type,
                    Report.target_id == rep.target_id,
                    Report.status == "open",
                )
                .values(status="resolved", resolved_by=mod.id, resolved_at=now)
            )


@router.post("/moderation/actions")
def act(body: ActionIn, mod: User = Depends(moderator), db: DB = Depends(get_db)) -> dict:
    if body.action in REASON_REQUIRED and not (body.reason and body.reason.strip()):
        raise HTTPException(422, "A reason is required for this action.")
    obj = load_action_target(db, body)
    now = datetime.now(UTC)
    check_staff_content(db, mod, body.action, obj)
    HANDLERS[body.action](db, mod, body, obj, now)
    close_linked_report(db, mod, body, now)
    db.add(
        ModerationAction(
            moderator_id=mod.id,
            action=body.action,
            target_type=body.target_type,
            target_id=body.target_id,
            reason=body.reason,
            report_id=body.report_id,
        )
    )
    db.commit()
    return {"message": f"Action '{body.action}' applied."}


@router.get("/moderation/history")
def history(
    target_id: uuid.UUID | None = None,
    page: int = Query(1, ge=1, le=1000),
    per_page: int = Query(50, ge=1, le=100),
    _: User = Depends(moderator),
    db: DB = Depends(get_db),
) -> dict:
    q = select(ModerationAction)
    if target_id:  # an item, or a member: then also everything they wrote (an appeal links here with the user's id)
        q = q.where((ModerationAction.target_id == target_id) | ModerationAction.target_id.in_(owned_ids([target_id])))
    rows, total = public.paginate(db, q, page, per_page, ModerationAction.created_at.desc())
    targets = load_targets(db, [(a.target_type, a.target_id) for a in rows if a.action == "hide"])
    items = [
        {**action_out(a), "restorable": a.action == "hide" and can_restore(targets.get((a.target_type, a.target_id)))}
        for a in rows
    ]
    return public.page(items, page, per_page, total)


# ---------------------------------------------------------------- Members
# Moderators too, on purpose: they look accounts up to act on them (no emails here). Changing roles is admin-only.
@router.get("/members")
def members(
    q: str | None = None,
    page: int = Query(1, ge=1, le=1000),
    per_page: int = Query(50, ge=1, le=100),
    _: User = Depends(moderator),
    db: DB = Depends(get_db),
) -> dict:
    stmt = select(User).where(User.status != "deleted")
    if q:
        stmt = stmt.where(User.username_lower.contains(q.lower(), autoescape=True))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(User.created_at.desc()).offset((page - 1) * per_page).limit(per_page))
    items = [
        {
            "id": str(u.id),
            "username": u.username,
            "meat_id": u.meat_id,
            "role": u.role,
            "status": u.status,
            "verified": u.is_verified,
            "created_at": u.created_at.isoformat(),
            "posting_restricted_until": active_until(u.posting_restricted_until),
        }
        for u in rows
    ]
    return public.page(items, page, per_page, total)


# ---------------------------------------------------------------- Admin-only
class RoleIn(BaseModel):
    role: Literal["member", "moderator", "admin"]


@router.put("/members/{user_id}/role")
def set_role(user_id: uuid.UUID, body: RoleIn, actor: User = Depends(admin), db: DB = Depends(get_db)) -> dict:
    u = db.get(User, user_id)
    if u is None or u.status == "deleted":
        raise HTTPException(404, "Not found.")
    if u.id == actor.id and body.role != "admin":
        raise HTTPException(422, "Administrators cannot demote themselves.")
    # Two admins demoting each other at once must not leave none: one change at a time, then count.
    xact_lock(db, "roles")
    db.refresh(actor)
    if actor.role != "admin":
        raise HTTPException(403, "You are no longer an administrator.")
    # The id, not the username: the audit log must not keep a deleted account's name.
    audit(db, actor, "role_changed", user_id=str(u.id), old=u.role, new=body.role)
    u.role = body.role
    db.commit()
    return {"role": u.role}


class ChannelIn(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9-]{2,40}$")
    name: str = Field(min_length=2, max_length=60)
    description: str = Field("", max_length=240)
    position: int = Field(100, ge=0, le=10_000)
    enabled: bool = True


@router.get("/channels")
def all_channels(_: User = Depends(admin), db: DB = Depends(get_db)) -> list[dict]:
    return [
        {"slug": c.slug, "name": c.name, "description": c.description, "position": c.position, "enabled": c.enabled}
        for c in db.scalars(select(Channel).order_by(Channel.position))
    ]


@router.put("/channels")
def upsert_channel(body: ChannelIn, actor: User = Depends(admin), db: DB = Depends(get_db)) -> dict:
    c = db.scalar(select(Channel).where(Channel.slug == body.slug))
    if c is None:
        db.add(Channel(**body.model_dump()))
    else:
        for k, v in body.model_dump().items():
            setattr(c, k, v)
    audit(db, actor, "channel_saved", slug=body.slug, enabled=body.enabled)
    db.commit()
    return {"message": "Channel saved."}


class QuestionIn(BaseModel):
    text: str = Field(min_length=5, max_length=240)
    scheduled_for: date | None = None


@router.get("/daily-questions")
def questions(_: User = Depends(admin), db: DB = Depends(get_db)) -> list[dict]:
    return [
        {
            "id": q.id,
            "text": q.text,
            "scheduled_for": q.scheduled_for.isoformat() if q.scheduled_for else None,
            "active": q.active,
        }
        for q in db.scalars(select(DailyQuestion).order_by(DailyQuestion.id))
    ]


@router.post("/daily-questions", status_code=201)
def add_question(body: QuestionIn, actor: User = Depends(admin), db: DB = Depends(get_db)) -> dict:
    if body.scheduled_for and db.scalar(
        select(DailyQuestion.id).where(DailyQuestion.scheduled_for == body.scheduled_for)
    ):
        raise HTTPException(409, "A question is already scheduled for that day.")
    if db.scalar(select(DailyQuestion.id).where(DailyQuestion.text == body.text)):
        raise HTTPException(409, "That question already exists.")
    db.add(DailyQuestion(text=body.text, scheduled_for=body.scheduled_for))
    audit(db, actor, "daily_question_added", text=body.text)
    db.commit()
    return {"message": "Question added."}


@router.get("/settings")
def get_settings_(_: User = Depends(admin), db: DB = Depends(get_db)) -> dict:
    return site_settings.get_all(db)


def check_patterns(patterns: list) -> None:
    """Blocked patterns run against every post, so a bad one stalls posting for everyone."""
    if len(patterns) > 50:
        raise HTTPException(422, "At most 50 blocked patterns.")
    for p in patterns:
        if not isinstance(p, str) or not p or len(p) > 200:
            raise HTTPException(422, "Each blocked pattern must be text of 1-200 characters.")
        try:
            regex.compile(p)  # the engine check_content uses (with a time limit, so slow patterns can't hang posts)
        except regex.error as e:
            raise HTTPException(422, f"Pattern {p!r} is not a valid regular expression: {e}.") from e


@router.patch("/settings")
def patch_settings(body: dict[str, Any], actor: User = Depends(admin), db: DB = Depends(get_db)) -> dict:
    for k, v in body.items():
        if k not in DEFAULT_SETTINGS:
            raise HTTPException(422, f"Unknown setting {k}.")
        if type(v) is not type(DEFAULT_SETTINGS[k]):
            raise HTTPException(422, f"Setting {k} must be {type(DEFAULT_SETTINGS[k]).__name__}.")
        low = 1 if k.endswith("_per_hour") else 0  # 0 per hour would block every post, staff's too
        if type(v) is int and not low <= v <= 10_000:
            raise HTTPException(422, f"Setting {k} must be between {low} and 10000.")
        if type(v) is list and not all(type(x) is str for x in v):  # readers hash and match these
            raise HTTPException(422, f"Setting {k} must be a list of strings.")
    if not set(body.get("disabled_reactions", [])) <= set(REACTIONS):
        raise HTTPException(422, "disabled_reactions: unknown reaction.")
    if "blocked_patterns" in body:
        check_patterns(body["blocked_patterns"])
    site_settings.set_many(db, body)
    audit(db, actor, "settings_changed", keys=sorted(body))
    db.commit()
    return site_settings.get_all(db)


@router.get("/audit")
def audit_log(
    page: int = Query(1, ge=1, le=1000),
    per_page: int = Query(50, ge=1, le=100),
    _: User = Depends(admin),
    db: DB = Depends(get_db),
) -> dict:
    q = select(AuditEvent)
    rows, total = public.paginate(db, q, page, per_page, AuditEvent.created_at.desc())
    return public.page(
        [
            {
                "event": e.event,
                "details": e.details,
                "created_at": e.created_at.isoformat(),
                "actor_id": str(e.actor_id) if e.actor_id else None,
            }
            for e in rows
        ],
        page,
        per_page,
        total,
    )
