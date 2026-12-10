import uuid
from typing import Any

from sqlalchemy import select, union_all
from sqlalchemy.orm import Session

from app.models import (
    Appeal,
    ArchiveEntry,
    DailyResponse,
    GuestbookEntry,
    Quote,
    Reply,
    Thread,
    User,
    WallPost,
    WebringSite,
)
from app.services.community import reply_urls

TARGETS = {
    "thread": Thread,
    "reply": Reply,
    "wall": WallPost,
    "profile": User,
    "guestbook": GuestbookEntry,
    "archive": ArchiveEntry,
    "webring": WebringSite,
    "daily": DailyResponse,
    "quote": Quote,
}


def resolve(db: Session, target_type: str, target_id: uuid.UUID):
    model = TARGETS.get(target_type)
    return db.get(model, target_id) if model else None


def owned_ids(user_ids):
    """Ids of everything these members wrote or submitted, as one SELECT (for their moderation history).

    user_ids: a list of ids, or a SELECT of them.
    """
    parts = []
    model: Any
    for model in TARGETS.values():  # every target model has an id column
        col = next(
            (getattr(model, a) for a in ("author_id", "user_id", "submitter_id", "owner_id") if hasattr(model, a)), None
        )
        if col is not None:
            parts.append(select(model.id).where(col.in_(user_ids)))
    parts.append(select(Appeal.id).where(Appeal.user_id.in_(user_ids)))  # decisions on their appeals are history too
    return union_all(*parts)


def owner_of(obj) -> uuid.UUID | None:
    for attr in ("author_id", "user_id", "submitter_id", "owner_id"):
        if hasattr(obj, attr):
            return getattr(obj, attr)
    return obj.id if isinstance(obj, User) else None


def describe(db: Session, target_type: str, obj, urls: dict | None = None) -> dict:
    """urls: reply links computed for a whole list at once (reply_urls), else one query for this reply."""
    """Moderator-facing preview of reported content."""
    if obj is None:
        return {"missing": True}
    if isinstance(obj, Thread):
        return {
            "title": obj.title,
            "body": obj.body_md[:2000],
            "link": f"/meatspace/thread/{obj.slug}",
            "visibility": obj.visibility,
            "locked": obj.locked,
            "pinned": obj.pinned,
        }
    if isinstance(obj, Reply):
        return {
            "title": f"Reply in {obj.thread.title}",
            "body": obj.body_md[:2000],
            "link": (urls if urls is not None else reply_urls(db, [obj]))[obj.id],
            "visibility": obj.visibility,
        }
    if isinstance(obj, WallPost):
        return {
            "title": f"Transmission #{obj.number}",
            "body": obj.body,
            "link": f"/wall/{obj.number}",
            "visibility": obj.visibility,
        }
    if isinstance(obj, User):
        return {
            "title": obj.username,
            "body": (obj.profile.bio or "") if obj.profile else "",
            "link": f"/meat/{obj.username}",
            "status": obj.status,
        }
    if isinstance(obj, GuestbookEntry):
        return {
            "title": f"Guestbook #{obj.number} by {obj.name}",
            "body": obj.message,
            "status": obj.status,
            "website": obj.website,
        }
    if isinstance(obj, ArchiveEntry):
        return {"title": obj.title, "body": obj.description, "url": obj.url, "status": obj.status}
    if isinstance(obj, WebringSite):
        return {"title": obj.name, "body": obj.description, "url": obj.url, "status": obj.status}
    if isinstance(obj, Quote):
        return {
            "title": f"MEATQUOTE #{obj.number}" + (f" ({obj.context})" if obj.context else ""),
            "body": obj.body,
            "link": f"/meatspace/quotes/{obj.number}" if obj.status == "approved" else None,
            "status": obj.status,
        }
    if isinstance(obj, DailyResponse):
        return {"title": f"Daily response {obj.day}", "body": obj.body, "visibility": obj.visibility}
    return {}
