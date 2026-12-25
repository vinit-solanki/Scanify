"""Transactional email over SMTP (works with free tiers: Gmail app passwords, Brevo, Resend).

Without SMTP settings, emails are written to the log so flows stay testable locally.
"""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

import anyio

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _send_sync(to: str, subject: str, text: str) -> None:
    settings = get_settings()
    msg = EmailMessage()
    msg["From"] = settings.email_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)
    with smtplib.SMTP(settings.smtp_host or "", settings.smtp_port, timeout=15) as smtp:
        if settings.smtp_use_tls:
            smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password or "")
        smtp.send_message(msg)


async def send_email(to: str, subject: str, text: str) -> None:
    settings = get_settings()
    if not settings.email_enabled:
        if settings.is_production:
            # Never log bodies in production: they carry single-use reset links.
            logger.warning("Email not sent (SMTP not configured): subject=%r", subject)
        else:
            logger.info("Email (SMTP not configured) to=%s subject=%r\n%s", to, subject, text)
        return
    try:
        await anyio.to_thread.run_sync(_send_sync, to, subject, text)
    except Exception:  # noqa: BLE001 - never fail a request because email is down
        logger.exception("Failed to send email to %s", to)


async def send_password_reset(to: str, name: str, link: str) -> None:
    await send_email(
        to,
        "Reset your Scanify password",
        f"Hi {name or 'there'},\n\nSomeone asked to reset the password for your Scanify account. "
        f"Use this link within the next hour:\n\n{link}\n\n"
        "If this wasn't you, you can safely ignore this email; your password won't change.\n\n- Scanify",
    )
