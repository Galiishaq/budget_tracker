from datetime import date
from decimal import Decimal
from uuid import uuid4

from budget.domain.model import Budget, Transaction
from budget.adapters.repository import SqlAlchemyTransactionRepository, SqlAlchemyBudgetRepository
from budget.service_layer.unit_of_work import SqlAlchemyUnitOfWork
from budget.views import budget_status, list_budgets, list_transactions, spending_summary


# ── list_transactions ─────────────────────────────────────────────────────────

def test_list_transactions_returns_all_for_user(sqlite_session_factory):
    uid = uuid4()
    with SqlAlchemyUnitOfWork(sqlite_session_factory) as uow:
        for amount, cat in [("10", "food"), ("20", "transport"), ("30", "health")]:
            tx = Transaction.record(user_id=uid, amount=Decimal(amount), type="expense", category=cat, date=date(2026, 4, 10))
            tx.events.clear()
            uow.transactions.add(tx)
        uow.commit()

    results = list_transactions(uid, SqlAlchemyUnitOfWork(sqlite_session_factory))
    assert len(results) == 3


def test_list_transactions_filters_by_category(sqlite_session_factory):
    uid = uuid4()
    with SqlAlchemyUnitOfWork(sqlite_session_factory) as uow:
        for cat in ["food", "food", "transport"]:
            tx = Transaction.record(user_id=uid, amount=Decimal("10"), type="expense", category=cat, date=date(2026, 4, 10))
            tx.events.clear()
            uow.transactions.add(tx)
        uow.commit()

    results = list_transactions(uid, SqlAlchemyUnitOfWork(sqlite_session_factory), category="food")
    assert len(results) == 2
    assert all(r["category"] == "food" for r in results)


def test_list_transactions_filters_by_date_range(sqlite_session_factory):
    uid = uuid4()
    with SqlAlchemyUnitOfWork(sqlite_session_factory) as uow:
        for d in [date(2026, 4, 1), date(2026, 4, 15), date(2026, 4, 30)]:
            tx = Transaction.record(user_id=uid, amount=Decimal("10"), type="expense", category="food", date=d)
            tx.events.clear()
            uow.transactions.add(tx)
        uow.commit()

    results = list_transactions(uid, SqlAlchemyUnitOfWork(sqlite_session_factory), from_date=date(2026, 4, 10), to_date=date(2026, 4, 20))
    assert len(results) == 1


def test_list_transactions_excludes_other_users(sqlite_session_factory):
    uid1, uid2 = uuid4(), uuid4()
    with SqlAlchemyUnitOfWork(sqlite_session_factory) as uow:
        tx = Transaction.record(user_id=uid2, amount=Decimal("50"), type="expense", category="food", date=date(2026, 4, 1))
        tx.events.clear()
        uow.transactions.add(tx)
        uow.commit()

    assert list_transactions(uid1, SqlAlchemyUnitOfWork(sqlite_session_factory)) == []


def test_list_transactions_ordered_newest_first(sqlite_session_factory):
    uid = uuid4()
    with SqlAlchemyUnitOfWork(sqlite_session_factory) as uow:
        for d in [date(2026, 4, 1), date(2026, 4, 5), date(2026, 4, 3)]:
            tx = Transaction.record(user_id=uid, amount=Decimal("10"), type="expense", category="food", date=d)
            tx.events.clear()
            uow.transactions.add(tx)
        uow.commit()

    results = list_transactions(uid, SqlAlchemyUnitOfWork(sqlite_session_factory))
    dates = [r["date"] for r in results]
    assert dates == sorted(dates, reverse=True)


# ── list_budgets ──────────────────────────────────────────────────────────────

def test_list_budgets_returns_all_for_user(sqlite_session_factory):
    uid = uuid4()
    with SqlAlchemyUnitOfWork(sqlite_session_factory) as uow:
        for cat in ["food", "transport", "health"]:
            uow.budgets.add(Budget.create(uid, cat, Decimal("100"), "monthly"))
        uow.commit()

    results = list_budgets(uid, SqlAlchemyUnitOfWork(sqlite_session_factory))
    assert len(results) == 3


def test_list_budgets_excludes_other_users(sqlite_session_factory):
    uid1, uid2 = uuid4(), uuid4()
    with SqlAlchemyUnitOfWork(sqlite_session_factory) as uow:
        uow.budgets.add(Budget.create(uid2, "food", Decimal("100"), "monthly"))
        uow.commit()

    assert list_budgets(uid1, SqlAlchemyUnitOfWork(sqlite_session_factory)) == []


# ── budget_status ─────────────────────────────────────────────────────────────

def test_budget_status_returns_none_when_no_budget(sqlite_session_factory):
    assert budget_status(uuid4(), "food", "monthly", SqlAlchemyUnitOfWork(sqlite_session_factory)) is None


def test_budget_status_shows_zero_spent_when_no_transactions(sqlite_session_factory):
    uid = uuid4()
    with SqlAlchemyUnitOfWork(sqlite_session_factory) as uow:
        uow.budgets.add(Budget.create(uid, "food", Decimal("200"), "monthly"))
        uow.commit()

    result = budget_status(uid, "food", "monthly", SqlAlchemyUnitOfWork(sqlite_session_factory))
    assert result is not None
    assert result["spent"] == 0
    assert result["limit_amount"] == Decimal("200")


def test_budget_status_excludes_income_from_spent(sqlite_session_factory):
    uid = uuid4()
    with SqlAlchemyUnitOfWork(sqlite_session_factory) as uow:
        uow.budgets.add(Budget.create(uid, "salary", Decimal("5000"), "monthly"))
        tx = Transaction.record(user_id=uid, amount=Decimal("3000"), type="income", category="salary", date=date.today())
        tx.events.clear()
        uow.transactions.add(tx)
        uow.commit()

    result = budget_status(uid, "salary", "monthly", SqlAlchemyUnitOfWork(sqlite_session_factory))
    assert result["spent"] == 0


# ── spending_summary ──────────────────────────────────────────────────────────

def test_spending_summary_groups_by_category(sqlite_session_factory):
    uid = uuid4()
    with SqlAlchemyUnitOfWork(sqlite_session_factory) as uow:
        for amount, cat in [("30", "food"), ("20", "food"), ("50", "transport")]:
            tx = Transaction.record(user_id=uid, amount=Decimal(amount), type="expense", category=cat, date=date(2026, 4, 10))
            tx.events.clear()
            uow.transactions.add(tx)
        uow.commit()

    results = spending_summary(uid, date(2026, 4, 1), date(2026, 4, 30), SqlAlchemyUnitOfWork(sqlite_session_factory))
    totals = {r["category"]: r["total"] for r in results}
    assert totals["food"] == Decimal("50")
    assert totals["transport"] == Decimal("50")


def test_spending_summary_ordered_highest_first(sqlite_session_factory):
    uid = uuid4()
    with SqlAlchemyUnitOfWork(sqlite_session_factory) as uow:
        for amount, cat in [("10", "food"), ("100", "transport"), ("50", "health")]:
            tx = Transaction.record(user_id=uid, amount=Decimal(amount), type="expense", category=cat, date=date(2026, 4, 10))
            tx.events.clear()
            uow.transactions.add(tx)
        uow.commit()

    results = spending_summary(uid, date(2026, 4, 1), date(2026, 4, 30), SqlAlchemyUnitOfWork(sqlite_session_factory))
    totals = [r["total"] for r in results]
    assert totals == sorted(totals, reverse=True)


def test_spending_summary_excludes_income(sqlite_session_factory):
    uid = uuid4()
    with SqlAlchemyUnitOfWork(sqlite_session_factory) as uow:
        tx = Transaction.record(user_id=uid, amount=Decimal("5000"), type="income", category="salary", date=date(2026, 4, 10))
        tx.events.clear()
        uow.transactions.add(tx)
        uow.commit()

    results = spending_summary(uid, date(2026, 4, 1), date(2026, 4, 30), SqlAlchemyUnitOfWork(sqlite_session_factory))
    assert results == []


def test_spending_summary_respects_date_range(sqlite_session_factory):
    uid = uuid4()
    with SqlAlchemyUnitOfWork(sqlite_session_factory) as uow:
        for d in [date(2026, 3, 31), date(2026, 4, 15), date(2026, 5, 1)]:
            tx = Transaction.record(user_id=uid, amount=Decimal("100"), type="expense", category="food", date=d)
            tx.events.clear()
            uow.transactions.add(tx)
        uow.commit()

    results = spending_summary(uid, date(2026, 4, 1), date(2026, 4, 30), SqlAlchemyUnitOfWork(sqlite_session_factory))
    assert len(results) == 1
    assert results[0]["total"] == Decimal("100")
