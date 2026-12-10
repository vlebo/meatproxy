import faulthandler
import hmac
import json
import logging
import re
import signal
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from psycopg.errors import UniqueViolation
from sqlalchemy import text
from sqlalchemy.exc import DataError, IntegrityError, OperationalError, ProgrammingError
from sqlalchemy.exc import TimeoutError as SQLATimeoutError
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1 import admin, auth, community, discovery, feeds, me, social
from app.auth.deps import CSRF_COOKIE, SESSION_COOKIE
from app.core import ratelimit, security
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.security import HashingBusy, csrf_token_valid
from app.services import mail

settings = get_settings()
# `kill -USR1 <pid>` (or `docker kill -s USR1 <container>`) dumps every thread's stack to stderr: for diagnosing hangs.
faulthandler.register(signal.SIGUSR1, all_threads=True)


class JSONFormatter(logging.Formatter):
    """One JSON object per line, for log shippers: a traceback goes in "exc" instead of spilling over many lines."""

    def format(self, record: logging.LogRecord) -> str:
        line = {"t": self.formatTime(record), "lvl": record.levelname, "msg": record.getMessage()}
        if record.exc_info:
            line["exc"] = self.formatException(record.exc_info)
        return json.dumps(line)


_log_handler = logging.StreamHandler()
_log_handler.setFormatter(JSONFormatter())
logging.basicConfig(level=logging.INFO, handlers=[_log_handler])
for _name in ("uvicorn", "uvicorn.access"):  # uvicorn's own lines (startup, shutdown) too; they don't propagate
    if logging.getLogger(_name).handlers:  # none means turned off (--no-access-log): keep it so
        logging.getLogger(_name).handlers = [_log_handler]
log = logging.getLogger("meatproxy")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    mail.shutdown()


app = FastAPI(
    lifespan=lifespan,
    title="MeatProxy Community API",
    version="0.3.0",
    description="The Biological Internet. Real community API (the HaaS API is fictional and lives elsewhere).",
    docs_url=None if settings.is_prod else "/api/docs",
    redoc_url=None,
    openapi_url=None if settings.is_prod else "/api/v1/openapi.json",  # Caddy blocks it too; this is the backup
)

MAX_BODY = 128 * 1024  # a 20,000-character post in 4-byte characters is ~80 KB; the proxy allows 256 KB
REQUEST_ID = re.compile(r"[A-Za-z0-9-]{1,64}")
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class Guard:
    """Pure ASGI middleware: request ids, body limit, CSRF, security headers, access log.

    Deliberately not @app.middleware("http") (BaseHTTPMiddleware): that cancels the downstream request when the client
    disconnects, which can skip dependency teardown and leak DB connections. Here a disconnect just means the response
    is sent to nobody; the endpoint and its cleanup always run to completion."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request = Request(scope)
        rid = request.headers.get("x-request-id", "")
        if not REQUEST_ID.fullmatch(rid):  # client-supplied: logged and echoed, so only short, plain ids
            rid = uuid.uuid4().hex[:16]
        started = time.perf_counter()
        status = {"code": 500, "sent": False}

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                status["code"], status["sent"] = message["status"], True
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = rid
                headers["X-Content-Type-Options"] = "nosniff"
                if "cache-control" not in headers:
                    headers["Cache-Control"] = "no-store"
                refresh = scope.get("state", {}).get("refresh_session")
                # Skip when the route already set or deleted the session cookie (login, logout, revoke).
                if refresh and not any(c.startswith(f"{SESSION_COOKIE}=") for c in headers.getlist("set-cookie")):
                    fresh = Response()
                    auth.set_session_cookie(fresh, refresh)
                    headers.append("set-cookie", fresh.headers["set-cookie"])
            await send(message)

        early = None
        if int(request.headers.get("content-length") or 0) > MAX_BODY:
            early = JSONResponse({"detail": "Request body too large."}, 413)
        elif request.method not in SAFE_METHODS and request.url.path.startswith("/api/v1/"):
            cookie = request.cookies.get(CSRF_COOKIE)
            header = request.headers.get("x-csrf-token")
            session = request.cookies.get(SESSION_COOKIE)
            if not (cookie and header and cookie == header and csrf_token_valid(header, session)):
                early = JSONResponse({"detail": "CSRF check failed. Reload the page and try again."}, 403)
                if not csrf_token_valid(cookie, session):
                    # A stale cookie (rotated secret, other session) would be reused forever by the client; make it
                    # fetch a new one.
                    early.delete_cookie(CSRF_COOKIE, path="/")
        received = 0

        async def receive_capped():
            # Chunked bodies have no Content-Length, so the check above can't see them. fastapi.HTTPException (not
            # Starlette's): FastAPI re-raises it from body parsing instead of turning it into a 400.
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > MAX_BODY:
                raise HTTPException(413, "Request body too large.")
            return message

        try:
            if early is not None:
                await early(scope, receive, send_wrapper)
            else:
                await self.app(scope, receive_capped, send_wrapper)
        except Exception:
            log.exception("unhandled error rid=%s path=%s", rid, request.url.path)
            if not status["sent"]:
                body = {"detail": "Internal biological error. A human has been notified (eventually)."}
                await JSONResponse(body, 500)(scope, receive, send_wrapper)
        finally:
            ms = (time.perf_counter() - started) * 1000
            # Path only: query strings can carry tokens.
            log.info("rid=%s %s %s %s %.1fms", rid, request.method, request.url.path, status["code"], ms)


app.add_middleware(Guard)


@app.exception_handler(SQLATimeoutError)
async def pool_exhausted(_: Request, __: SQLATimeoutError):
    # The network is busy; tell the client to retry rather than hang or 500.
    return JSONResponse(
        {"detail": "The network is overwhelmed. Please try again in a moment."}, 503, headers={"Retry-After": "5"}
    )


@app.exception_handler(OperationalError)
async def database_unavailable(_: Request, exc: OperationalError):
    # Postgres down or restarting, or a statement over statement_timeout (QueryCanceled is an OperationalError):
    # an outage to retry, not a code bug, so one line instead of a traceback.
    log.warning("database unavailable: %s %s", type(exc.orig).__name__, getattr(exc.orig, "sqlstate", "") or "")
    return JSONResponse(
        {"detail": "The network is overwhelmed. Please try again in a moment."}, 503, headers={"Retry-After": "5"}
    )


@app.exception_handler(HashingBusy)
async def hashing_busy(_: Request, __: HashingBusy):
    # Too many password checks at once (a login burst): shed load instead of exhausting memory or the DB pool.
    return JSONResponse(
        {"detail": "Too many humans logging in at once. Try again in a moment."}, 503, headers={"Retry-After": "5"}
    )


@app.exception_handler(StarletteHTTPException)
async def http_error(_: Request, exc: StarletteHTTPException):
    return JSONResponse({"detail": exc.detail}, exc.status_code, headers=getattr(exc, "headers", None))


@app.exception_handler(DataError)
async def data_error(_: Request, exc: DataError):
    # A NUL character (in a path, query or body) is input Postgres text can't hold: bad input, not a server fault.
    # Every other DataError (a number out of range, say) is a code bug: re-raise, so it is logged and counted.
    if "NUL" not in str(exc.orig):
        raise exc
    log.info("refused a NUL character in input")
    return JSONResponse({"detail": "The request contains characters that cannot be stored."}, 422)


@app.exception_handler(IntegrityError)
async def integrity_error(_: Request, exc: IntegrityError):
    # Two simultaneous requests passed the same "does it exist yet?" check; the database refused the second.
    # NOT NULL / foreign-key violations are code bugs: re-raise so they are logged with a stack trace and counted.
    if not isinstance(exc.orig, UniqueViolation):
        raise exc
    log.info("duplicate insert refused: %s", exc.orig.diag.constraint_name)
    return JSONResponse({"detail": "That was already done. Reload the page to see the current state."}, 409)


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    errors = [
        {"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"].removeprefix("Value error, ")}
        for e in exc.errors()
    ]
    return JSONResponse({"detail": errors[0]["message"] if errors else "Invalid input.", "errors": errors}, 422)


for r in (auth.router, me.router, community.router, social.router, discovery.router, admin.router, feeds.router):
    app.include_router(r, prefix="/api/v1")


@app.get("/api/v1/health/live", tags=["health"])
def live() -> dict:
    return {"status": "operational"}


_ROOT = Path(__file__).parents[1]
_migrations = Config(_ROOT / "alembic.ini")
_migrations.set_main_option("script_location", str(_ROOT / "alembic"))  # not relative to the working directory
_scripts = ScriptDirectory.from_config(_migrations)
SCHEMA_HEAD = _scripts.get_current_head()
OLDER_SCHEMAS = {r.revision for r in _scripts.walk_revisions()} - {SCHEMA_HEAD}


@app.get("/api/v1/health/ready", tags=["health"])
def ready() -> JSONResponse:
    try:
        with SessionLocal() as db:
            version = db.scalar(text("select version_num from alembic_version"))
    except ProgrammingError:  # no alembic_version table: never migrated
        version = None
    except Exception:  # noqa: BLE001
        return JSONResponse({"status": "degraded", "database": "unreachable"}, 503)
    # Behind this image's migrations: every query touching a new table or column would fail. A revision this image
    # doesn't know is newer, and fine: migrations run before the new image starts, while this one keeps serving.
    if version is None or version in OLDER_SCHEMAS:
        return JSONResponse({"status": "degraded", "database": "ok", "schema": "behind"}, 503)
    return JSONResponse({"status": "operational", "database": "ok"})


@app.get("/api/v1/metrics", include_in_schema=False)
def metrics(request: Request) -> PlainTextResponse:
    """Prometheus text format, for a scraper sending `Authorization: Bearer $METRICS_TOKEN` (Caddy also blocks the
    path publicly). Without a token it is 404 in production, open in development.
    Request rates, errors and latency come from Caddy's metrics: per-worker counters here would each show a fraction
    of the traffic. The counters below are per worker too, but only ever read as "went up"."""
    from app.api.v1.admin import queue_counts

    token = settings.metrics_token
    sent = request.headers.get("authorization", "").encode()
    allowed = hmac.compare_digest(sent, f"Bearer {token}".encode()) if token else not settings.is_prod
    if not allowed:  # it runs several COUNT queries: not for anyone who finds the URL
        raise HTTPException(404, "Not found.")

    with SessionLocal() as db:
        q = queue_counts(db)
    pool = SessionLocal.kw["bind"].pool
    lines = [
        f"meatproxy_rate_limited_total {ratelimit.limited_count()}",
        f"meatproxy_mail_failures_total {mail.FAILURES['total']}",
        f"meatproxy_password_check_unavailable_total {security.CHECK_UNAVAILABLE['total']}",
        f"meatproxy_db_pool_checked_out {pool.checkedout()}",
        *[f'meatproxy_moderation_queue{{queue="{k}"}} {v}' for k, v in q.items()],
    ]
    return PlainTextResponse("\n".join(lines) + "\n")
