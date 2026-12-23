"""Outbound email — SMTP when configured, otherwise log to console (dev-friendly)."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage

from app.core.config import get_settings
from app.core.logging import get_logger
from app.rag.languages import Language

logger = get_logger(__name__)


def send_email(*, to: str, subject: str, body: str) -> None:
    settings = get_settings()
    if not settings.smtp_host:
        # Development delivery channel: one-time links are read from the API log
        # (`docker compose logs api | grep email_console`), never returned over HTTP.
        logger.info("email_console", to=to, subject=subject, body=body)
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
    logger.info("email_sent", to=to, subject=subject)


# Emails go out in the language of the request that sends them: the UI's language at the
# moment the user asked for the link (ADR 0013).
_VERIFICATION: dict[Language, tuple[str, str]] = {
    "pl": (
        "Potwierdź konto Auto Nexa",
        "Cześć {name},\n\nKliknij link, aby potwierdzić rejestrację:\n{url}\n\n"
        "Link jest ważny przez 24 godziny.\n\n— Auto Nexa",
    ),
    "en": (
        "Confirm your Auto Nexa account",
        "Hi {name},\n\nClick the link to confirm your registration:\n{url}\n\n"
        "The link is valid for 24 hours.\n\n— Auto Nexa",
    ),
}

_PASSWORD_RESET: dict[Language, tuple[str, str]] = {
    "pl": (
        "Reset hasła Auto Nexa",
        "Cześć {name},\n\nKliknij link, aby ustawić nowe hasło:\n{url}\n\n"
        "Link jest ważny przez 1 godzinę. Jeśli nie prosiłeś o reset, zignoruj tę wiadomość.\n\n— Auto Nexa",
    ),
    "en": (
        "Reset your Auto Nexa password",
        "Hi {name},\n\nClick the link to set a new password:\n{url}\n\n"
        "The link is valid for 1 hour. If you did not ask for a reset, ignore this message.\n\n— Auto Nexa",
    ),
}

_ANONYMOUS: dict[Language, str] = {"pl": "użytkowniku", "en": "there"}


def _send_template(
    template: dict[Language, tuple[str, str]], *, to: str, first_name: str, url: str, language: Language
) -> None:
    subject, body = template[language]
    send_email(to=to, subject=subject, body=body.format(name=first_name or _ANONYMOUS[language], url=url))


def send_verification_email(*, to: str, first_name: str, verify_url: str, language: Language) -> None:
    _send_template(_VERIFICATION, to=to, first_name=first_name, url=verify_url, language=language)


def send_password_reset_email(*, to: str, first_name: str, reset_url: str, language: Language) -> None:
    _send_template(_PASSWORD_RESET, to=to, first_name=first_name, url=reset_url, language=language)
