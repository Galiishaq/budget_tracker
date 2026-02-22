from decimal import Decimal
from uuid import UUID

from sqlalchemy import Column, Date, MetaData, Numeric, String, Table, event
from sqlalchemy.orm import composite, registry
from sqlalchemy.types import TypeDecorator

from budget.domain.model import Category, Email, Money, Period, TransactionType

mapper_registry = registry()
metadata = mapper_registry.metadata


# ── Type decorators ───────────────────────────────────────────────────────────

class UUIDType(TypeDecorator):
    impl = String(36)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return str(value) if value is not None else None

    def process_result_value(self, value, dialect):
        return UUID(value) if value is not None else None


class EmailType(TypeDecorator):
    impl = String(255)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value.address if isinstance(value, Email) else value

    def process_result_value(self, value, dialect):
        return Email(value) if value is not None else None


class CategoryType(TypeDecorator):
    impl = String(50)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value.value if isinstance(value, Category) else value

    def process_result_value(self, value, dialect):
        return Category(value) if value is not None else None


class TransactionTypeCol(TypeDecorator):
    impl = String(10)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value.value if isinstance(value, TransactionType) else value

    def process_result_value(self, value, dialect):
        return TransactionType(value) if value is not None else None


class PeriodType(TypeDecorator):
    impl = String(10)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value.value if isinstance(value, Period) else value

    def process_result_value(self, value, dialect):
        return Period(value) if value is not None else None


# ── Table definitions ─────────────────────────────────────────────────────────

users_table = Table(
    "users",
    metadata,
    Column("id", UUIDType, primary_key=True),
    Column("email", EmailType, unique=True, nullable=False),
    Column("hashed_password", String(255), nullable=False),
)

transactions_table = Table(
    "transactions",
    metadata,
    Column("id", UUIDType, primary_key=True),
    Column("user_id", UUIDType, nullable=False),
    Column("amount", Numeric(12, 2), key="raw_amount", nullable=False),
    Column("currency", String(10), key="raw_currency", default="GHS"),
    Column("type", TransactionTypeCol, nullable=False),
    Column("category", CategoryType, nullable=False),
    Column("date", Date, nullable=False),
    Column("note", String(500), default=""),
)

budgets_table = Table(
    "budgets",
    metadata,
    Column("id", UUIDType, primary_key=True),
    Column("user_id", UUIDType, nullable=False),
    Column("category", CategoryType, nullable=False),
    Column("limit_amount", Numeric(12, 2), nullable=False),
    Column("currency", String(10), default="GHS"),
    Column("period", PeriodType, nullable=False),
)


# ── Mapper ────────────────────────────────────────────────────────────────────

def start_mappers():
    if mapper_registry.mappers:
        return

    from budget.domain import model

    mapper_registry.map_imperatively(model.User, users_table)

    mapper_registry.map_imperatively(
        model.Transaction,
        transactions_table,
        properties={
            "amount": composite(
                model.Money,
                transactions_table.c.raw_amount,
                transactions_table.c.raw_currency,
            ),
        },
    )

    mapper_registry.map_imperatively(
        model.Budget,
        budgets_table,
        properties={
            "limit": composite(
                model.Money,
                budgets_table.c.limit_amount,
                budgets_table.c.currency,
            ),
        },
    )

    @event.listens_for(model.User, "load")
    def user_load(user, _):
        user.events = []

    @event.listens_for(model.Transaction, "load")
    def transaction_load(transaction, _):
        transaction.events = []

    @event.listens_for(model.Budget, "load")
    def budget_load(budget, _):
        budget.events = []
