from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from uuid import UUID, uuid4

from budget.domain import events


@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str = "GHS"

    def __post_init__(self):
        if self.amount <= 0:
            raise ValueError("Money amount must be greater than zero")

    def __add__(self, other: "Money") -> "Money":
        assert self.currency == other.currency
        return Money(self.amount + other.amount, self.currency)

    def __sub__(self, other: "Money") -> "Money":
        assert self.currency == other.currency
        return Money(self.amount - other.amount, self.currency)

    def __composite_values__(self):
        return self.amount, self.currency


@dataclass(frozen=True)
class Email:
    address: str

    def __post_init__(self):
        if "@" not in self.address:
            raise ValueError(f"Invalid email: {self.address}")


class Category(str, Enum):
    FOOD          = "food"
    TRANSPORT     = "transport"
    HOUSING       = "housing"
    UTILITIES     = "utilities"
    HEALTH        = "health"
    ENTERTAINMENT = "entertainment"
    EDUCATION     = "education"
    SALARY        = "salary"
    BUSINESS      = "business"
    OTHER         = "other"


class TransactionType(str, Enum):
    INCOME  = "income"
    EXPENSE = "expense"


class Period(str, Enum):
    WEEKLY  = "weekly"
    MONTHLY = "monthly"


class User:
    def __init__(self, id: UUID, email: Email, hashed_password: str):
        self.id = id
        self.email = email
        self.hashed_password = hashed_password
        self.events: list = []

    @staticmethod
    def create(email: str, raw_password: str, hasher) -> "User":
        user = User(
            id=uuid4(),
            email=Email(email),
            hashed_password=hasher.hash(raw_password),
        )
        user.events.append(events.UserRegistered(user_id=user.id, email=email))
        return user

    def verify_password(self, raw_password: str, hasher) -> bool:
        return hasher.verify(raw_password, self.hashed_password)


class Transaction:
    def __init__(
        self,
        id: UUID,
        user_id: UUID,
        amount: Money,
        type: TransactionType,
        category: Category,
        date: date,
        note: str = "",
    ):
        self.id = id
        self.user_id = user_id
        self.amount = amount
        self.type = type
        self.category = category
        self.date = date
        self.note = note
        self.events: list = []

    @staticmethod
    def record(
        user_id: UUID,
        amount: Decimal,
        type: str,
        category: str,
        date: date,
        note: str = "",
    ) -> "Transaction":
        tx = Transaction(
            id=uuid4(),
            user_id=user_id,
            amount=Money(amount),
            type=TransactionType(type),
            category=Category(category),
            date=date,
            note=note,
        )
        tx.events.append(events.TransactionRecorded(
            transaction_id=tx.id,
            user_id=user_id,
            amount=amount,
            category=category,
            type=type,
            date=date,
        ))
        return tx

    def recategorise(self, new_category: str):
        self.category = Category(new_category)

    def update(self, amount: Decimal = None, category: str = None, note: str = None):
        if amount is not None:
            self.amount = Money(amount)
        if category is not None:
            self.category = Category(category)
        if note is not None:
            self.note = note


class Budget:
    ALERT_THRESHOLD = Decimal("0.80")

    def __init__(
        self,
        id: UUID,
        user_id: UUID,
        category: Category,
        limit: Money,
        period: Period,
    ):
        self.id = id
        self.user_id = user_id
        self.category = category
        self.limit = limit
        self.period = period
        self.events: list = []

    @staticmethod
    def create(
        user_id: UUID,
        category: str,
        limit_amount: Decimal,
        period: str,
    ) -> "Budget":
        return Budget(
            id=uuid4(),
            user_id=user_id,
            category=Category(category),
            limit=Money(limit_amount),
            period=Period(period),
        )

    def check_threshold(self, total_spent: Money):
        ratio = total_spent.amount / self.limit.amount
        if ratio >= self.ALERT_THRESHOLD:
            self.events.append(events.BudgetThresholdBreached(
                budget_id=self.id,
                user_id=self.user_id,
                category=self.category.value,
                limit=self.limit.amount,
                spent=total_spent.amount,
                percent=ratio * 100,
            ))

    def adjust_limit(self, new_limit: Decimal):
        self.limit = Money(new_limit)
