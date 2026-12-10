import hashlib
import hmac
import logging
import secrets
import threading
import urllib.request

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings

_ph = PasswordHasher()  # argon2id with library defaults
# Used to equalize login timing when the account does not exist.
_DUMMY_HASH = _ph.hash("not-a-real-password-just-timing")

# Each hash allocates 64 MiB. Unbounded, a burst of logins exhausted the container's memory (30 parallel = ~1.9 GB).
# Two slots per worker keep hashing under ~130 MiB per process. Parameters stay at the defaults on purpose: changing
# them would make not-yet-rehashed accounts verify slower than unknown identifiers, an email-enumeration timing leak.
_SLOTS = threading.BoundedSemaphore(2)
_SLOT_WAIT_SECONDS = 5.0


class HashingBusy(Exception):
    """Every hashing slot stayed busy for the whole wait: answered as 503 (app.main) instead of queueing further."""


def _bounded(fn, *args):
    # Callers must not hold a DB transaction here: a waiting thread would pin a pooled connection.
    if not _SLOTS.acquire(timeout=_SLOT_WAIT_SECONDS):
        raise HashingBusy
    try:
        return fn(*args)
    finally:
        _SLOTS.release()


def hash_password(password: str) -> str:
    return _bounded(_ph.hash, password)


def verify_password(hash_: str | None, password: str) -> bool:
    try:
        return _bounded(_ph.verify, hash_ or _DUMMY_HASH, password) and hash_ is not None
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(hash_: str) -> bool:
    return _ph.check_needs_rehash(hash_)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Tokens are stored keyed-hashed, so a DB leak does not leak live sessions."""
    key = get_settings().session_secret.encode()
    return hmac.new(key, token.encode(), hashlib.sha256).hexdigest()


def _csrf_sig(raw: str, session: str | None) -> str:
    # Bound to the session cookie (if any): a token minted for another session, or planted by a sibling host that can
    # set cookies, does not validate. The session's keyed hash is used, never the raw cookie value.
    msg = f"{raw}|{hash_token(session) if session else ''}"
    return hmac.new(get_settings().csrf_secret.encode(), msg.encode(), hashlib.sha256).hexdigest()[:32]


def new_csrf_token(session: str | None) -> str:
    raw = secrets.token_urlsafe(24)
    return f"{raw}.{_csrf_sig(raw, session)}"


def csrf_token_valid(token: str | None, session: str | None) -> bool:
    if not token or "." not in token:
        return False
    raw, sig = token.rsplit(".", 1)
    return hmac.compare_digest(sig, _csrf_sig(raw, session))


def ip_hash(ip: str | None) -> str | None:
    """Rotating-free keyed hash so we can rate-limit/moderate without storing raw IPs."""
    if not ip:
        return None
    return hmac.new(get_settings().session_secret.encode(), ip.encode(), hashlib.sha256).hexdigest()[:24]


PWNED_RANGE_URL = "https://api.pwnedpasswords.com/range/"
log = logging.getLogger("meatproxy.security")
CHECK_UNAVAILABLE = {"total": 0}  # per-process count of lookups that failed open, exported in /api/v1/metrics


def password_breached(password: str) -> bool:
    """True if the password appears in a known breach (Have I Been Pwned, k-anonymity range API).

    Only the first 5 hex characters of the SHA-1 leave the server; padding hides the response size. Fails open: if the
    service is slow or down, sign-ups and password changes still work (logged and counted). PWNED_CHECK=false turns
    the lookup off, for installs without internet access (each would otherwise wait out the timeout)."""
    if not get_settings().pwned_check:
        return False
    digest = hashlib.sha1(password.encode()).hexdigest().upper()  # noqa: S324 - the API's format, not for storage
    prefix, suffix = digest[:5], digest[5:]
    req = urllib.request.Request(  # noqa: S310 - fixed https URL
        PWNED_RANGE_URL + prefix, headers={"User-Agent": "MeatProxy-password-check", "Add-Padding": "true"}
    )
    try:
        with urllib.request.urlopen(req, timeout=3) as res:  # noqa: S310 - fixed https URL
            body = res.read().decode()
    except Exception:  # noqa: BLE001
        CHECK_UNAVAILABLE["total"] += 1
        log.warning("breached-password check unavailable; allowing the password")
        return False
    for line in body.splitlines():
        hit, _, count = line.partition(":")
        if hit == suffix and count.strip() not in ("", "0"):  # padding entries have count 0
            return True
    return False
