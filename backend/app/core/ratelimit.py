"""Rate limiting stored in Postgres, so it is correct across any number of backend worker processes.

One row per hit. `check()` takes a per-key transaction advisory lock, counts hits inside the window, records the new
hit and commits immediately: the hit counts even if the request later fails (e.g. a wrong password), and the
connection is released right away. Rows older than a day are deleted by
`python -m app.cli prune`, which the server runs hourly (so no hit is kept much past 24 hours).
"""

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import BigInteger, DateTime, Index, String, delete, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.core.db import Base, affected, xact_lock
from app.core.security import ip_hash

# Longest window any caller uses; older hits can never matter.
MAX_WINDOW = 86400
_events = {"limited": 0}  # per-process counter, exported in /api/v1/metrics


class RateLimitHit(Base):
    __tablename__ = "rate_limit_hits"
    __table_args__ = (Index("ix_rate_limit_hits_key_at", "key", "at"),)  # serves the per-key window count

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(200), nullable=False)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


def check(db: Session, key: str, limit: int, window_seconds: int) -> None:
    """Call before making other changes in this request's session: it commits."""
    key = ip_hash(key) or key  # keys contain IPs and emails: store only a keyed hash (privacy page promises this)
    now = datetime.now(UTC)
    xact_lock(db, key)
    count, oldest = db.execute(
        select(func.count(), func.min(RateLimitHit.at)).where(
            RateLimitHit.key == key, RateLimitHit.at > now - timedelta(seconds=window_seconds)
        )
    ).one()
    if count >= limit:
        db.commit()
        _events["limited"] += 1
        # Room opens again once the oldest counted hit leaves the window: say that wait, not the whole window.
        wait = max(1, int(((oldest or now) + timedelta(seconds=window_seconds) - now).total_seconds()) + 1)
        raise HTTPException(
            429, "Human is overwhelmed. Slow down and try again shortly.", headers={"Retry-After": str(wait)}
        )
    db.add(RateLimitHit(key=key, at=now))
    db.commit()  # old hits are deleted by the hourly `app.cli prune`


def clear(db: Session, *keys: str) -> None:
    """Forget every hit on these keys (in the caller's transaction)."""
    db.execute(delete(RateLimitHit).where(RateLimitHit.key.in_([ip_hash(k) or k for k in keys])))


def prune(db: Session, now: datetime | None = None) -> int:
    cutoff = (now or datetime.now(UTC)) - timedelta(seconds=MAX_WINDOW)
    return affected(db, delete(RateLimitHit).where(RateLimitHit.at <= cutoff))


def limited_count() -> int:
    return _events["limited"]
