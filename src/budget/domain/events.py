from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID


class Event:
    pass


@dataclass
class UserRegistered(Event):
    user_id: UUID
    email: str


@dataclass
class TransactionRecorded(Event):
    transaction_id: UUID
    user_id: UUID
    amount: Decimal
    category: str
    type: str
    date: date


@dataclass
class BudgetThresholdBreached(Event):
    budget_id: UUID
    user_id: UUID
    category: str
    limit: Decimal
    spent: Decimal
    percent: Decimal


@dataclass
class UserNotified(Event):
    user_id: UUID
    message: str
