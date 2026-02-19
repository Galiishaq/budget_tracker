from datetime import date
from decimal import Decimal
from uuid import uuid4

from budget.domain.model import Budget, Category, Money, Period, Transaction, TransactionType, User
from budget.adapters.repository import (
    SqlAlchemyBudgetRepository,
    SqlAlchemyTransactionRepository,
    SqlAlchemyUserRepository,
)


class FakeHasher:
    def hash(self, raw): return f"hashed:{raw}"
    def verify(self, raw, hashed): return hashed == f"hashed:{raw}"


# ── User repository ───────────────────────────────────────────────────────────

def test_user_repository_add_and_get_by_id(sqlite_session):
    repo = SqlAlchemyUserRepository(sqlite_session)
    user = User.create("a@b.com", "secret", FakeHasher())
    user.events.clear()
    repo.add(user)
    sqlite_session.commit()

    retrieved = repo.get_by_id(user.id)
    assert retrieved is not None
    assert retrieved.email.address == "a@b.com"


def test_user_repository_get_by_email(sqlite_session):
    repo = SqlAlchemyUserRepository(sqlite_session)
    user = User.create("find@b.com", "secret", FakeHasher())
    user.events.clear()
    repo.add(user)
    sqlite_session.commit()

    found = repo.get_by_email("find@b.com")
    assert found is not None
    assert found.id == user.id


def test_user_repository_get_by_email_missing_returns_none(sqlite_session):
    repo = SqlAlchemyUserRepository(sqlite_session)
    assert repo.get_by_email("nobody@b.com") is None


def test_user_password_survives_round_trip(sqlite_session):
    repo = SqlAlchemyUserRepository(sqlite_session)
    user = User.create("pw@b.com", "s3cr3t", FakeHasher())
    user.events.clear()
    repo.add(user)
    sqlite_session.commit()

    retrieved = repo.get_by_id(user.id)
    assert retrieved.verify_password("s3cr3t", FakeHasher()) is True


# ── Transaction repository ────────────────────────────────────────────────────

def test_transaction_repository_round_trip(sqlite_session):
    repo = SqlAlchemyTransactionRepository(sqlite_session)
    tx = Transaction.record(
        user_id=uuid4(), amount=Decimal("50"),
        type="expense", category="food", date=date(2026, 4, 1),
    )
    tx.events.clear()
    repo.add(tx)
    sqlite_session.commit()

    retrieved = repo.get_by_id(tx.id)
    assert retrieved.amount == Money(Decimal("50"))
    assert retrieved.category == Category.FOOD
    assert retrieved.type == TransactionType.EXPENSE
    assert retrieved.date == date(2026, 4, 1)


def test_transaction_repository_list_by_user(sqlite_session):
    repo = SqlAlchemyTransactionRepository(sqlite_session)
    uid = uuid4()
    for amount in ["10", "20", "30"]:
        tx = Transaction.record(
            user_id=uid, amount=Decimal(amount),
            type="expense", category="food", date=date(2026, 4, 1),
        )
        tx.events.clear()
        repo.add(tx)
    sqlite_session.commit()

    results = repo.list_by_user(uid)
    assert len(results) == 3


def test_transaction_repository_sum_by_category(sqlite_session):
    repo = SqlAlchemyTransactionRepository(sqlite_session)
    uid = uuid4()
    for amount in ["30", "20"]:
        tx = Transaction.record(
            user_id=uid, amount=Decimal(amount),
            type="expense", category="food", date=date(2026, 4, 10),
        )
        tx.events.clear()
        repo.add(tx)
    sqlite_session.commit()

    total = repo.sum_by_category(uid, "food", date(2026, 4, 1), date(2026, 4, 30))
    assert total == Decimal("50")


def test_transaction_repository_sum_excludes_income(sqlite_session):
    repo = SqlAlchemyTransactionRepository(sqlite_session)
    uid = uuid4()
    tx = Transaction.record(
        user_id=uid, amount=Decimal("100"),
        type="income", category="salary", date=date(2026, 4, 10),
    )
    tx.events.clear()
    repo.add(tx)
    sqlite_session.commit()

    total = repo.sum_by_category(uid, "salary", date(2026, 4, 1), date(2026, 4, 30))
    assert total == Decimal("0")


def test_transaction_repository_remove(sqlite_session):
    repo = SqlAlchemyTransactionRepository(sqlite_session)
    uid = uuid4()
    tx = Transaction.record(
        user_id=uid, amount=Decimal("40"),
        type="expense", category="food", date=date(2026, 4, 1),
    )
    tx.events.clear()
    repo.add(tx)
    sqlite_session.commit()

    repo.remove(tx)
    sqlite_session.commit()
    assert repo.get_by_id(tx.id) is None


# ── Budget repository ─────────────────────────────────────────────────────────

def test_budget_repository_round_trip(sqlite_session):
    repo = SqlAlchemyBudgetRepository(sqlite_session)
    uid = uuid4()
    budget = Budget.create(uid, "food", Decimal("200"), "monthly")
    repo.add(budget)
    sqlite_session.commit()

    retrieved = repo.get_by_id(budget.id)
    assert retrieved.limit == Money(Decimal("200"))
    assert retrieved.category == Category.FOOD
    assert retrieved.period == Period.MONTHLY


def test_budget_repository_find_by_category(sqlite_session):
    repo = SqlAlchemyBudgetRepository(sqlite_session)
    uid = uuid4()
    budget = Budget.create(uid, "transport", Decimal("100"), "weekly")
    repo.add(budget)
    sqlite_session.commit()

    found = repo.find_by_category(uid, "transport", "weekly")
    assert found is not None
    assert found.id == budget.id


def test_budget_repository_find_by_category_no_match(sqlite_session):
    repo = SqlAlchemyBudgetRepository(sqlite_session)
    assert repo.find_by_category(uuid4(), "food", "monthly") is None


def test_budget_repository_list_by_user(sqlite_session):
    repo = SqlAlchemyBudgetRepository(sqlite_session)
    uid = uuid4()
    for cat in ["food", "transport", "health"]:
        repo.add(Budget.create(uid, cat, Decimal("100"), "monthly"))
    sqlite_session.commit()

    budgets = repo.list_by_user(uid)
    assert len(budgets) == 3
