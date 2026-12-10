import logging
import smtplib
import ssl
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from email.message import EmailMessage

from app.core.config import get_settings

log = logging.getLogger("meatproxy.mail")
# Seconds to wait before each retry: about 2.5 minutes in all, so a short SMTP outage doesn't lose a reset link.
# Runs on the mail pool, never in a request.
RETRY_DELAYS = (2.0, 30.0, 120.0)
# shortcut: the queue lives in memory, so a restart drops queued mail (logged and counted at shutdown, but lost).
# Move to a mail table sent by the hourly job if that starts to matter.
# Own threads: a mail outage (4 tries x 15 s timeout, plus waits) must not tie up the threads that serve requests.
_POOL = ThreadPoolExecutor(2, thread_name_prefix="mail")
# Per-process count of mails not delivered (given up on, dropped from a full queue, or lost at shutdown), exported in
# /api/v1/metrics (alert on > 0).
FAILURES = {"total": 0}
# A long SMTP outage must not grow the queue without bound: past this many queued or in-flight mails, new ones drop.
MAX_QUEUED = 500
_queued = {"n": 0}
_lock = threading.Lock()


def send(to: str, subject: str, body: str) -> None:
    """Queue a mail on the mail pool (called from BackgroundTasks, after the response)."""
    with _lock:
        if _queued["n"] >= MAX_QUEUED:
            FAILURES["total"] += 1
            log.error("mail queue full (%d); dropped email '%s'", MAX_QUEUED, subject)
            return
        _queued["n"] += 1
    _POOL.submit(_deliver_queued, to, subject, body)


def _deliver_queued(to: str, subject: str, body: str) -> None:
    try:
        deliver(to, subject, body)
    finally:
        with _lock:
            _queued["n"] -= 1


def shutdown() -> None:
    """At process exit (app.main lifespan): mail still queued or retrying is lost, so say how much."""
    with _lock:
        lost = _queued["n"]
    if lost:
        FAILURES["total"] += lost
        log.error("shutting down with %d email(s) queued or retrying; they will not be sent", lost)
    _POOL.shutdown(wait=False, cancel_futures=True)  # don't start queued ones: the stop timeout would cut them off


def deliver(to: str, subject: str, body: str) -> None:
    """Never raises."""
    s = get_settings()
    if not s.smtp_host:
        # Never log the body: it contains single-use tokens.
        log.warning("SMTP_HOST not configured; email '%s' was not sent", subject)
        return
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = s.smtp_from, to, subject
    msg.set_content(body)
    sent, tries = False, 0
    for delay in (*RETRY_DELAYS, None):
        tries += 1
        try:
            with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as smtp:
                if s.smtp_starttls:
                    smtp.starttls(context=ssl.create_default_context())  # verify the server certificate
                if s.smtp_username:
                    smtp.login(s.smtp_username, s.smtp_password)
                smtp.send_message(msg)
                sent = True
            return
        except Exception as e:  # noqa: BLE001
            if sent:  # only the goodbye (QUIT) failed: the mail went out, and sending again would duplicate it
                return
            # Type and SMTP code only: the exception text can carry the recipient's address (logs are kept 14 days).
            why = f"{type(e).__name__} {getattr(e, 'smtp_code', '')}".strip()
            # A 5xx answer is permanent: retrying only ties up one of the 2 mail threads. A refused recipient has
            # a code per address: 4xx there (greylisting) means "try later", so only all-5xx stops.
            refused = e.recipients if isinstance(e, smtplib.SMTPRecipientsRefused) else {}
            permanent = refused and all(code >= 500 for code, _ in refused.values())
            if permanent or 500 <= getattr(e, "smtp_code", 0) < 600:
                break
            if delay is not None:
                log.warning("email delivery failed for subject '%s' (%s); retrying", subject, why)
                time.sleep(delay)
    FAILURES["total"] += 1
    log.error("email delivery failed %d times for subject '%s' (%s); giving up", tries, subject, why)


def verification(to: str, token: str) -> tuple[str, str, str]:
    url = f"{get_settings().site_url}/verify-email?token={token}"
    return (
        to,
        "Verify your biological identity",
        (
            "Hello, biological node.\n\n"
            "Email verification required. Unfortunately, trust is not a protocol.\n\n"
            f"Verify your account (valid 48 hours):\n{url}\n\n"
            "If you did not join MeatProxy, ignore this message. Some other human mistyped.\n\n"
            "— MeatProxy, the Biological Internet\n"
        ),
    )


def reset(to: str, token: str) -> tuple[str, str, str]:
    url = f"{get_settings().site_url}/reset-password?token={token}"
    return (
        to,
        "Reset your MeatProxy password",
        (
            "Someone (hopefully you) asked to reset your MeatProxy password.\n\n"
            f"Choose a new password (valid 1 hour, single use):\n{url}\n\n"
            "If this wasn't you, ignore this message. Your password is unchanged.\n"
        ),
    )


def email_change(to: str, token: str) -> tuple[str, str, str]:
    url = f"{get_settings().site_url}/confirm-email?token={token}"
    return (
        to,
        "Confirm your new MeatProxy email address",
        (
            "Someone (hopefully you) asked to move a MeatProxy account to this address.\n\n"
            f"Confirm it (valid 24 hours, single use):\n{url}\n\n"
            "If this wasn't you, ignore this message. Nothing changes until the link is used.\n"
        ),
    )


def email_changed(to: str) -> tuple[str, str, str]:
    return (
        to,
        "Your MeatProxy email address was changed",
        (
            "The email address on your MeatProxy account was just changed, so mail will no longer come here.\n\n"
            "If this wasn't you, reply to the site contact address as soon as possible.\n"
        ),
    )


def already_registered(to: str) -> tuple[str, str, str]:
    url = f"{get_settings().site_url}/forgot-password"
    return (
        to,
        "You already have a MeatProxy account",
        (
            "Someone tried to register a new MeatProxy account with this address, but it already has one.\n\n"
            f"If you forgot your password: {url}\n"
        ),
    )
