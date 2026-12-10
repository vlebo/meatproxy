from collections.abc import AsyncIterator
from typing import cast

from sqlalchemy import CursorResult, Executable, create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

engine = create_engine(
    get_settings().database_url,
    pool_pre_ping=True,
    hide_parameters=True,  # errors are logged: bound values include emails and token hashes
    pool_size=get_settings().db_pool_size,
    max_overflow=get_settings().db_pool_size,
    pool_timeout=10,  # fail fast (503) instead of piling up requests for 30s
    # Server-side safety nets: a connection can never be stuck in a transaction or a query forever.
    connect_args={"options": "-c idle_in_transaction_session_timeout=30000 -c statement_timeout=15000"},
)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


INT_MAX = 2**31 - 1  # Postgres integer: larger lookups fail in the database instead of "not found"


def affected(db: Session, stmt: Executable) -> int:
    """Rows changed by an UPDATE or DELETE. Session.execute is typed as Result, which has no rowcount."""
    return cast(CursorResult, db.execute(stmt)).rowcount


def xact_lock(db: Session, key: str) -> None:
    """Serialize a check-then-insert on `key` until this transaction ends (call after any commit in the request)."""
    db.execute(select(func.pg_advisory_xact_lock(func.hashtext(key))))


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncIterator[Session]:
    """Async on purpose: setup and teardown run on the event loop, so closing the session (returning the connection)
    never waits for a threadpool slot. With a sync generator, teardown needs a worker thread; under load every thread
    can be blocked waiting for a connection, and cancelled requests skip teardown entirely, leaking connections
    "idle in transaction" until the pool is exhausted for good. Sync endpoints still use the session in their worker
    thread; FastAPI awaits the endpoint before running this teardown (requests are not cancelled on disconnect: see
    app.main.Guard)."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
