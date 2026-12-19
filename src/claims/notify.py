"""Best-effort email notifications (Gmail SMTP by default). Never raises into the worker."""
from __future__ import annotations

import logging
import os
import smtplib
from email.message import EmailMessage
from typing import Protocol

log = logging.getLogger("claims.notify")


class Notifier(Protocol):
    def send(self, subject: str, body: str) -> None: ...


class SmtpNotifier:
    def __init__(self, host: str, port: int, user: str, password: str, to: str, sender: str | None = None):
        self.host, self.port, self.user, self.password = host, port, user, password
        self.to, self.sender = to, sender or user

    def send(self, subject: str, body: str) -> None:
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = subject, self.sender, self.to
        msg.set_content(body)
        with smtplib.SMTP(self.host, self.port, timeout=15) as smtp:
            smtp.starttls()
            smtp.login(self.user, self.password)
            smtp.send_message(msg)


def get_notifier() -> Notifier | None:
    """Enabled only when NOTIFY_TO, SMTP_USER and SMTP_PASSWORD are set."""
    to, user, pwd = (os.environ.get(k) for k in ("NOTIFY_TO", "SMTP_USER", "SMTP_PASSWORD"))
    if not (to and user and pwd):
        return None
    return SmtpNotifier(
        os.environ.get("SMTP_HOST", "smtp.gmail.com"), int(os.environ.get("SMTP_PORT", "587")), user, pwd, to
    )


def notify_status(
    notifier: Notifier | None, document_id: str, status: str, detail: str = "", always: bool = False
) -> str | None:
    """Send a PHI-free email for statuses in NOTIFY_ON (or always). Returns an error string, or None."""
    wanted = {s.strip() for s in os.environ.get("NOTIFY_ON", "NEEDS_REVIEW,FAILED").split(",")}
    if notifier is None or not (always or status in wanted):
        return None
    try:
        notifier.send(
            f"Claim {document_id[:8]} is {status}",
            f"Claim {document_id} finished with status {status}.\n{detail}\nOpen the console to review.",
        )
        return None
    except Exception as exc:  # noqa: BLE001
        log.warning("notification failed: %s", exc)
        return f"{type(exc).__name__}: {exc}"
