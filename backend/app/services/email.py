"""Outbound email — SMTP when configured, otherwise log to console (dev-friendly)."""

from __future__ import annotations

import json
import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def send_email(*, to: str, subject: str, body: str) -> None:
    settings = get_settings()
    if not settings.smtp_host:
        # Development delivery channel: one-time links are read from the API log
        # (`docker compose logs api | grep email_console`), never returned over HTTP.
        logger.info('"email_console","to":"%s","subject":%s,"body":%s', to, json.dumps(subject), json.dumps(body))
        return

    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
        if settings.smtp_use_tls:
            smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(msg)
    logger.info('"email_sent","to":"%s","subject":%s', to, json.dumps(subject))


def send_verification_email(*, to: str, first_name: str, verify_url: str) -> None:
    send_email(
        to=to,
        subject="Potwierdź konto Auto Nexa",
        body=(
            f"Cześć {first_name},\n\n"
            f"Kliknij link, aby potwierdzić rejestrację:\n{verify_url}\n\n"
            f"Link jest ważny przez 24 godziny.\n\n"
            f"— Auto Nexa"
        ),
    )


def send_password_reset_email(*, to: str, first_name: str, reset_url: str) -> None:
    send_email(
        to=to,
        subject="Reset hasła Auto Nexa",
        body=(
            f"Cześć {first_name or 'użytkowniku'},\n\n"
            f"Kliknij link, aby ustawić nowe hasło:\n{reset_url}\n\n"
            f"Link jest ważny przez 1 godzinę. Jeśli nie prosiłeś o reset, zignoruj tę wiadomość.\n\n"
            f"— Auto Nexa"
        ),
    )
