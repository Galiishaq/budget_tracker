from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal
from typing import Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from budget.domain import model
from budget.domain.model import TransactionType
from budget.adapters.orm import transactions_table, budgets_table, users_table


class AbstractUserRepository(ABC):
    def __init__(self):
        self.seen: set = set()

    def add(self, user: model.User):
        self.seen.add(user)
        self._add(user)

    def get_by_id(self, user_id: UUID) -> Optional[model.User]:
        user = self._get_by_id(user_id)
        if user:
            self.seen.add(user)
        return user

    @abstractmethod
    def _add(self, user: model.User): ...

    @abstractmethod
    def _get_by_id(self, user_id: UUID) -> Optional[model.User]: ...

    @abstractmethod
    def get_by_email(self, email: str) -> Optional[model.User]: ...


class AbstractTransactionRepository(ABC):
    def __init__(self):
        self.seen: set = set()

    def add(self, tx: model.Transaction):
        self.seen.add(tx)
        self._add(tx)

    def get_by_id(self, tx_id: UUID) -> Optional[model.Transaction]:
        tx = self._get_by_id(tx_id)
        if tx:
            self.seen.add(tx)
        return tx

    @abstractmethod
    def _add(self, tx: model.Transaction): ...

    @abstractmethod
    def _get_by_id(self, tx_id: UUID) -> Optional[model.Transaction]: ...

    @abstractmethod
    def list_by_user(self, user_id: UUID, **filters) -> list: ...

    @abstractmethod
    def sum_by_category(
        self, user_id: UUID, category: str, from_date: date, to_date: date
    ) -> Decimal: ...

    @abstractmethod
    def remove(self, tx: model.Transaction): ...


class AbstractBudgetRepository(ABC):
    def __init__(self):
        self.seen: set = set()

    def add(self, budget: model.Budget):
        self.seen.add(budget)
        self._add(budget)

    def get_by_id(self, budget_id: UUID) -> Optional[model.Budget]:
        budget = self._get_by_id(budget_id)
        if budget:
            self.seen.add(budget)
        return budget

    @abstractmethod
    def _add(self, budget: model.Budget): ...

    @abstractmethod
    def _get_by_id(self, budget_id: UUID) -> Optional[model.Budget]: ...

    @abstractmethod
    def list_by_user(self, user_id: UUID) -> list: ...

    @abstractmethod
    def find_by_category(
        self, user_id: UUID, category: str, period: str
    ) -> Optional[model.Budget]: ...


# ── Fake in-memory implementations ───────────────────────────────────────────

class FakeUserRepository(AbstractUserRepository):
    def __init__(self, users=None):
        super().__init__()
        self._users: list[model.User] = list(users or [])

    def _add(self, user: model.User):
        self._users.append(user)

    def _get_by_id(self, user_id: UUID) -> Optional[model.User]:
        return next((u for u in self._users if u.id == user_id), None)

    def get_by_email(self, email: str) -> Optional[model.User]:
        user = next((u for u in self._users if u.email.address == email), None)
        if user:
            self.seen.add(user)
        return user


class FakeTransactionRepository(AbstractTransactionRepository):
    def __init__(self, transactions=None):
        super().__init__()
        self._transactions: list[model.Transaction] = list(transactions or [])

    def _add(self, tx: model.Transaction):
        self._transactions.append(tx)

    def _get_by_id(self, tx_id: UUID) -> Optional[model.Transaction]:
        return next((t for t in self._transactions if t.id == tx_id), None)

    def list_by_user(self, user_id: UUID, **filters) -> list:
        return [t for t in self._transactions if t.user_id == user_id]

    def sum_by_category(
        self, user_id: UUID, category: str, from_date: date, to_date: date
    ) -> Decimal:
        return sum(
            (
                tx.amount.amount
                for tx in self._transactions
                if tx.user_id == user_id
                and tx.category.value == category
                and tx.type == TransactionType.EXPENSE
                and from_date <= tx.date <= to_date
            ),
            Decimal("0"),
        )

    def remove(self, tx: model.Transaction):
        self._transactions.remove(tx)


class FakeBudgetRepository(AbstractBudgetRepository):
    def __init__(self, budgets=None):
        super().__init__()
        self._budgets: list[model.Budget] = list(budgets or [])

    def _add(self, budget: model.Budget):
        self._budgets.append(budget)

    def _get_by_id(self, budget_id: UUID) -> Optional[model.Budget]:
        return next((b for b in self._budgets if b.id == budget_id), None)

    def list_by_user(self, user_id: UUID) -> list:
        return [b for b in self._budgets if b.user_id == user_id]

    def find_by_category(
        self, user_id: UUID, category: str, period: str
    ) -> Optional[model.Budget]:
        budget = next(
            (
                b for b in self._budgets
                if b.user_id == user_id
                and b.category.value == category
                and b.period.value == period
            ),
            None,
        )
        if budget:
            self.seen.add(budget)
        return budget


# ── SQLAlchemy implementations ────────────────────────────────────────────────

class SqlAlchemyUserRepository(AbstractUserRepository):
    def __init__(self, session: Session):
        super().__init__()
        self.session = session

    def _add(self, user: model.User):
        self.session.add(user)

    def _get_by_id(self, user_id: UUID) -> Optional[model.User]:
        return self.session.get(model.User, user_id)

    def get_by_email(self, email: str) -> Optional[model.User]:
        user = self.session.execute(
            select(model.User).where(users_table.c.email == email)
        ).scalar_one_or_none()
        if user:
            self.seen.add(user)
        return user


class SqlAlchemyTransactionRepository(AbstractTransactionRepository):
    def __init__(self, session: Session):
        super().__init__()
        self.session = session

    def _add(self, tx: model.Transaction):
        self.session.add(tx)

    def _get_by_id(self, tx_id: UUID) -> Optional[model.Transaction]:
        return self.session.get(model.Transaction, tx_id)

    def list_by_user(self, user_id: UUID, **filters) -> list:
        stmt = select(model.Transaction).where(
            transactions_table.c.user_id == user_id
        )
        if filters.get("category"):
            stmt = stmt.where(transactions_table.c.category == filters["category"])
        if filters.get("type"):
            stmt = stmt.where(transactions_table.c.type == filters["type"])
        if filters.get("from_date"):
            stmt = stmt.where(transactions_table.c.date >= filters["from_date"])
        if filters.get("to_date"):
            stmt = stmt.where(transactions_table.c.date <= filters["to_date"])
        return list(self.session.execute(stmt).scalars())

    def sum_by_category(
        self, user_id: UUID, category: str, from_date: date, to_date: date
    ) -> Decimal:
        result = self.session.execute(
            select(func.sum(transactions_table.c.raw_amount)).where(
                transactions_table.c.user_id == user_id,
                transactions_table.c.category == category,
                transactions_table.c.type == "expense",
                transactions_table.c.date >= from_date,
                transactions_table.c.date <= to_date,
            )
        ).scalar()
        return result or Decimal("0")

    def remove(self, tx: model.Transaction):
        self.session.delete(tx)


class SqlAlchemyBudgetRepository(AbstractBudgetRepository):
    def __init__(self, session: Session):
        super().__init__()
        self.session = session

    def _add(self, budget: model.Budget):
        self.session.add(budget)

    def _get_by_id(self, budget_id: UUID) -> Optional[model.Budget]:
        return self.session.get(model.Budget, budget_id)

    def list_by_user(self, user_id: UUID) -> list:
        return list(
            self.session.execute(
                select(model.Budget).where(budgets_table.c.user_id == user_id)
            ).scalars()
        )

    def find_by_category(
        self, user_id: UUID, category: str, period: str
    ) -> Optional[model.Budget]:
        budget = self.session.execute(
            select(model.Budget).where(
                budgets_table.c.user_id == user_id,
                budgets_table.c.category == category,
                budgets_table.c.period == period,
            )
        ).scalar_one_or_none()
        if budget:
            self.seen.add(budget)
        return budget
