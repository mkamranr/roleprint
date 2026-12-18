"""Transactional email via SMTP. Falls back to logging links in development."""
from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

log = logging.getLogger("roleprint.email")


def send_email(to: str, subject: str, body: str, *, dev_link: str | None = None) -> None:
    s = get_settings()
    if not s.smtp_host:
        if s.is_production:
            log.warning("SMTP not configured; email '%s' was not sent", subject)
        else:
            # Development convenience: print the action link so flows can be completed locally.
            log.info("[dev email] %s -> link: %s", subject, dev_link or "(none)")
        return
    msg = EmailMessage()
    msg["From"] = s.smtp_from_address or s.smtp_username
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
            smtp.starttls()
            if s.smtp_username:
                smtp.login(s.smtp_username, s.smtp_password)
            smtp.send_message(msg)
    except Exception:  # never let mail failures break auth flows
        log.exception("Failed to send email '%s'", subject)
