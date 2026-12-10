"""RSS 2.0 feeds of public content. Only what is visible at generation time is included."""

import re
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from xml.sax.saxutils import escape as _xml_escape

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session as DB

from app.api.route import DBRoute
from app.api.v1.social import questions_for, today
from app.core.config import get_settings
from app.core.db import get_db
from app.models import ArchiveEntry, Channel, DailyResponse, Quote, Thread, WallPost
from app.models._base import VISIBLE
from app.schemas import public

router = APIRouter(prefix="/feeds", tags=["feeds"], route_class=DBRoute)
_XML_INVALID = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def escape(text: str) -> str:
    """XML-escape and drop characters XML 1.0 forbids: one of them in a post would make the whole feed invalid."""
    return _xml_escape(_XML_INVALID.sub("", text))


def rss(title: str, path: str, description: str, items: list[tuple[str, str, str, datetime]]) -> Response:
    base = get_settings().site_url
    body = "".join(
        f"<item><title>{escape(t)}</title><link>{base}{escape(link)}</link><guid>{base}{escape(link)}</guid>"
        f"<description>{escape(desc)}</description><pubDate>{format_datetime(at)}</pubDate></item>"
        for t, link, desc, at in items
    )
    xml = (
        f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{escape(title)}</title>'
        f"<link>{base}{path}</link><description>{escape(description)}</description>{body}</channel></rss>"
    )
    return Response(
        xml, media_type="application/rss+xml; charset=utf-8", headers={"Cache-Control": "public, max-age=300"}
    )


def thread_items(db: DB, channel_slug: str | None = None) -> list:
    q = select(Thread).join(Channel).where(Thread.visibility == VISIBLE, Channel.enabled)
    if channel_slug:
        q = q.where(Channel.slug == channel_slug)
    return [
        (t.title, f"/meatspace/thread/{t.slug}", t.body_md[:500], t.created_at)
        for t in db.scalars(q.order_by(Thread.created_at.desc()).limit(50))
    ]


@router.get("/meatspace.xml")
def meatspace(db: DB = Depends(get_db)) -> Response:
    return rss("MeatProxy // Meatspace", "/meatspace", "New discussion threads.", thread_items(db))


@router.get("/channel/{slug}.xml")
def channel(slug: str, db: DB = Depends(get_db)) -> Response:
    c = db.scalar(select(Channel).where(Channel.slug == slug, Channel.enabled))
    if c is None:
        raise HTTPException(404, "Unknown channel.")
    return rss(f"MeatProxy // {c.name}", f"/meatspace/channel/{slug}", c.description, thread_items(db, slug))


@router.get("/wall.xml")
def wall(db: DB = Depends(get_db)) -> Response:
    rows = db.scalars(
        select(WallPost)
        .where(WallPost.visibility == VISIBLE, WallPost.parent_id.is_(None))
        .order_by(WallPost.created_at.desc())
        .limit(50)
    )
    items = [
        (
            f"Transmission #{w.number} from {public.author(w.author)['username'] or 'Former Human'}",
            f"/wall/{w.number}",
            w.body,
            w.created_at,
        )
        for w in rows
    ]
    return rss("MeatProxy // The Wall", "/wall", "Short human transmissions.", items)


@router.get("/daily.xml")
def daily(db: DB = Depends(get_db)) -> Response:
    days = [today() - timedelta(days=i) for i in range(30)]
    # A past day nobody answered has no fixed question (it moves when the pool grows): leave it out, as history does.
    answered = set(
        db.scalars(select(DailyResponse.day).where(DailyResponse.day.in_(days), DailyResponse.visibility == VISIBLE))
    )
    items = [
        (q.text, f"/daily?day={d.isoformat()}", q.text, datetime.combine(d, datetime.min.time(), UTC))
        for d, q in questions_for(db, days).items()
        if q and (d == days[0] or d in answered)
    ]
    return rss("MeatProxy // Daily Transmission", "/daily", "One curated question per day.", items)


@router.get("/archive.xml")
def archive(db: DB = Depends(get_db)) -> Response:
    rows = db.scalars(
        select(ArchiveEntry).where(ArchiveEntry.status == "approved").order_by(ArchiveEntry.created_at.desc()).limit(50)
    )
    return rss(
        "MeatProxy // Human Archive",
        "/archive",
        "Evidence of humanity's technological decisions.",
        [(e.title, f"/archive/{e.number}", e.description, e.created_at) for e in rows],
    )


@router.get("/quotes.xml")
def quotes(db: DB = Depends(get_db)) -> Response:
    rows = db.scalars(select(Quote).where(Quote.status == "approved").order_by(Quote.number.desc()).limit(50))
    return rss(
        "MeatProxy // MeatQuotes",
        "/meatspace/quotes",
        "Memorable human conversations, preserved.",
        [(f"MEATQUOTE #{q.number}", f"/meatspace/quotes/{q.number}", q.body, q.created_at) for q in rows],
    )
