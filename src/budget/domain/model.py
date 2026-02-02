from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from uuid import UUID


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
