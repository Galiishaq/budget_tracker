from abc import ABC, abstractmethod
from decimal import Decimal


class AbstractNotifications(ABC):
    @abstractmethod
    def send_welcome(self, to_email: str): ...

    @abstractmethod
    def send_budget_alert(
        self, to_email: str, category: str, percent: Decimal, limit: Decimal
    ): ...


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
