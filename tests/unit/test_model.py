import pytest
from datetime import date
from decimal import Decimal
from uuid import uuid4

from budget.domain.model import (
    Budget,
    Category,
    Email,
    Money,
    Period,
    Transaction,
    TransactionType,
    User,
)
from budget.domain import events


# ── Money ─────────────────────────────────────────────────────────────────────

def test_money_rejects_zero_amount():
    with pytest.raises(ValueError):
        Money(Decimal("0"))


def test_money_rejects_negative_amount():
    with pytest.raises(ValueError):
        Money(Decimal("-10"))


def test_money_addition():
    a = Money(Decimal("10"))
    b = Money(Decimal("5"))
    assert a + b == Money(Decimal("15"))


def test_money_subtraction():
    a = Money(Decimal("10"))
    b = Money(Decimal("3"))
    assert a - b == Money(Decimal("7"))


def test_money_currency_mismatch_raises_on_add():
    a = Money(Decimal("10"), "GHS")
    b = Money(Decimal("5"), "USD")
    with pytest.raises(AssertionError):
        a + b


def test_money_is_immutable():
    m = Money(Decimal("10"))
    with pytest.raises(Exception):
        m.amount = Decimal("20")


# ── Email ─────────────────────────────────────────────────────────────────────

def test_email_rejects_missing_at_sign():
    with pytest.raises(ValueError):
        Email("notanemail")


def test_email_accepts_valid_address():
    e = Email("user@example.com")
    assert e.address == "user@example.com"


# ── Category / Enum guards ────────────────────────────────────────────────────

def test_category_rejects_invalid_value():
    with pytest.raises(ValueError):
        Category("groceries")


def test_transaction_type_rejects_invalid():
    with pytest.raises(ValueError):
        TransactionType("debit")


# ── User ──────────────────────────────────────────────────────────────────────

class FakeHasher:
    def hash(self, raw: str) -> str:
        return f"hashed:{raw}"

    def verify(self, raw: str, hashed: str) -> bool:
        return hashed == f"hashed:{raw}"


def test_user_create_emits_registered_event():
    user = User.create("a@b.com", "secret", FakeHasher())
    assert len(user.events) == 1
    assert isinstance(user.events[0], events.UserRegistered)
    assert user.events[0].email == "a@b.com"


def test_user_password_is_hashed():
    user = User.create("a@b.com", "secret", FakeHasher())
    assert user.hashed_password == "hashed:secret"


def test_user_verify_password_correct():
    user = User.create("a@b.com", "secret", FakeHasher())
    assert user.verify_password("secret", FakeHasher()) is True


def test_user_verify_password_wrong():
    user = User.create("a@b.com", "secret", FakeHasher())
    assert user.verify_password("wrong", FakeHasher()) is False


def test_user_create_rejects_invalid_email():
    with pytest.raises(ValueError):
        User.create("bademail", "secret", FakeHasher())


# ── Transaction ───────────────────────────────────────────────────────────────

def test_transaction_record_emits_event():
    tx = Transaction.record(
        user_id=uuid4(), amount=Decimal("50"),
        type="expense", category="food", date=date.today(),
    )
    assert len(tx.events) == 1
    assert isinstance(tx.events[0], events.TransactionRecorded)


def test_transaction_record_stores_correct_fields():
    uid = uuid4()
    tx = Transaction.record(
        user_id=uid, amount=Decimal("100"),
        type="income", category="salary", date=date(2024, 1, 15),
    )
    assert tx.amount == Money(Decimal("100"))
    assert tx.type == TransactionType.INCOME
    assert tx.category == Category.SALARY
    assert tx.user_id == uid


def test_transaction_rejects_invalid_type():
    with pytest.raises(ValueError):
        Transaction.record(
            user_id=uuid4(), amount=Decimal("50"),
            type="refund", category="food", date=date.today(),
        )


def test_transaction_rejects_invalid_category():
    with pytest.raises(ValueError):
        Transaction.record(
            user_id=uuid4(), amount=Decimal("50"),
            type="expense", category="groceries", date=date.today(),
        )


def test_transaction_recategorise():
    tx = Transaction.record(
        user_id=uuid4(), amount=Decimal("30"),
        type="expense", category="food", date=date.today(),
    )
    tx.recategorise("transport")
    assert tx.category == Category.TRANSPORT


# ── Budget ────────────────────────────────────────────────────────────────────

def test_budget_raises_event_at_threshold():
    budget = Budget.create(
        user_id=uuid4(), category="food",
        limit_amount=Decimal("100"), period="monthly",
    )
    budget.check_threshold(Money(Decimal("85")))
    assert len(budget.events) == 1
    assert isinstance(budget.events[0], events.BudgetThresholdBreached)


def test_budget_silent_below_threshold():
    budget = Budget.create(
        user_id=uuid4(), category="food",
        limit_amount=Decimal("100"), period="monthly",
    )
    budget.check_threshold(Money(Decimal("79")))
    assert budget.events == []


def test_budget_event_at_exact_threshold():
    budget = Budget.create(
        user_id=uuid4(), category="food",
        limit_amount=Decimal("100"), period="monthly",
    )
    budget.check_threshold(Money(Decimal("80")))
    assert len(budget.events) == 1


def test_budget_threshold_event_has_correct_percent():
    budget = Budget.create(
        user_id=uuid4(), category="food",
        limit_amount=Decimal("100"), period="monthly",
    )
    budget.check_threshold(Money(Decimal("90")))
    ev = budget.events[0]
    assert ev.percent == Decimal("90")
    assert ev.spent == Decimal("90")
    assert ev.limit == Decimal("100")


def test_budget_adjust_limit():
    budget = Budget.create(
        user_id=uuid4(), category="food",
        limit_amount=Decimal("100"), period="monthly",
    )
    budget.adjust_limit(Decimal("200"))
    assert budget.limit == Money(Decimal("200"))


def test_budget_adjust_limit_rejects_zero():
    budget = Budget.create(
        user_id=uuid4(), category="food",
        limit_amount=Decimal("100"), period="monthly",
    )
    with pytest.raises(ValueError):
        budget.adjust_limit(Decimal("0"))


def test_budget_create_rejects_invalid_period():
    with pytest.raises(ValueError):
        Budget.create(
            user_id=uuid4(), category="food",
            limit_amount=Decimal("100"), period="yearly",
        )
