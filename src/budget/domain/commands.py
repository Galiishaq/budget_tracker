from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from uuid import UUID


class Command:
    pass


@dataclass
class RegisterUser(Command):
    email: str
    password: str


@dataclass
class AuthenticateUser(Command):
    email: str
    password: str


@dataclass
class RecordTransaction(Command):
    user_id: UUID
    amount: Decimal
    type: str
    category: str
    date: date
    note: str = ""


@dataclass
class CategoriseTransaction(Command):
    transaction_id: UUID
    user_id: UUID
    new_category: str


@dataclass
class UpdateTransaction(Command):
    transaction_id: UUID
    user_id: UUID
    amount: Decimal = None
    category: str = None
    note: str = None


@dataclass
class DeleteTransaction(Command):
    transaction_id: UUID
    user_id: UUID


@dataclass
class SetBudget(Command):
    user_id: UUID
    category: str
    limit_amount: Decimal
    period: str


@dataclass
class AdjustBudget(Command):
    budget_id: UUID
    user_id: UUID
    new_limit: Decimal


@dataclass
class GenerateSpendingSummary(Command):
    user_id: UUID
    from_date: date
    to_date: date
