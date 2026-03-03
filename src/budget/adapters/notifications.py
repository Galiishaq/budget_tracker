import logging
import smtplib
from abc import ABC, abstractmethod
from decimal import Decimal
from email.mime.text import MIMEText

logger = logging.getLogger(__name__)


class AbstractNotifications(ABC):
    @abstractmethod
    def send_welcome(self, to_email: str): ...

    @abstractmethod
    def send_budget_alert(
        self, to_email: str, category: str, percent: Decimal, limit: Decimal
    ): ...


class SmtpNotifications(AbstractNotifications):
    def __init__(self, host: str, port: int, from_addr: str):
        self._host = host
        self._port = port
        self._from = from_addr

    def _send(self, to: str, subject: str, body: str):
        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = self._from
        msg["To"] = to
        try:
            with smtplib.SMTP(self._host, self._port) as server:
                server.sendmail(self._from, [to], msg.as_string())
        except (OSError, smtplib.SMTPException) as exc:
            logger.warning("Email not sent to %s (%s: %s)", to, type(exc).__name__, exc)

    def send_welcome(self, to_email: str):
        self._send(to_email, "Welcome to Budget Tracker", "Your account is ready.")

    def send_budget_alert(
        self, to_email: str, category: str, percent: Decimal, limit: Decimal
    ):
        body = (
            f"You have used {percent:.1f}% of your {category} budget "
            f"(limit: {limit})."
        )
        self._send(to_email, f"Budget alert: {category}", body)


class FakeNotifications(AbstractNotifications):
    def __init__(self):
        self.sent: list[dict] = []

    def send_welcome(self, to_email: str):
        self.sent.append({"type": "welcome", "to": to_email})

    def send_budget_alert(
        self, to_email: str, category: str, percent: Decimal, limit: Decimal
    ):
        self.sent.append({
            "type": "budget_alert",
            "to": to_email,
            "category": category,
            "percent": percent,
        })
