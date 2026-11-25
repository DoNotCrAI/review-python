from __future__ import annotations

import smtplib
from email.message import EmailMessage

from ..core.config import get_settings


def send_email(*, to: str, subject: str, body: str, html: str | None = None) -> None:
    settings = get_settings()
    message = EmailMessage()
    message["From"] = settings.mail_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    if html is not None:
        message.add_alternative(html, subtype="html")
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        smtp.send_message(message)
