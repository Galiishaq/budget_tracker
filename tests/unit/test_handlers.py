import pytest
from datetime import date
from decimal import Decimal
from uuid import uuid4

from budget.domain import commands, model
from budget.adapters.notifications import FakeNotifications
from budget.bootstrap import bootstrap
from budget.service_layer.unit_of_work import FakeUnitOfWork
from budget.service_layer.messagebus import MessageBus
from budget.service_layer.errors import (
    BudgetNotFound,
    DuplicateBudget,
    InvalidCredentials,
    InvalidEmail,
    TransactionNotFound,
)


class FakeHasher:
    def hash(self, raw: str) -> str:
        return f"hashed:{raw}"

    def verify(self, raw: str, hashed: str) -> bool:
        return hashed == f"hashed:{raw}"


class FakeTokenIssuer:
    def issue(self, user_id: str) -> str:
        return f"token:{user_id}"


def make_bus(uow=None, notifications=None) -> MessageBus:
    container = bootstrap(
        start_orm=False,
        uow=uow or FakeUnitOfWork(),
        _notifications=notifications or FakeNotifications(),
        _hasher=FakeHasher(),
        _token_issuer=FakeTokenIssuer(),
        _publish=lambda e: None,
    )
    return container.bus


# ── register_user ─────────────────────────────────────────────────────────────

def test_register_user_adds_user():
    uow = FakeUnitOfWork()
    make_bus(uow).handle(commands.RegisterUser(email="a@b.com", password="secret"))
    assert uow.users.get_by_email("a@b.com") is not None


def test_register_user_sends_welcome_email():
    notifications = FakeNotifications()
    make_bus(notifications=notifications).handle(
        commands.RegisterUser(email="a@b.com", password="secret")
    )
    assert notifications.sent == [{"type": "welcome", "to": "a@b.com"}]


def test_register_duplicate_email_raises():
    uow = FakeUnitOfWork()
    bus = make_bus(uow)
    bus.handle(commands.RegisterUser(email="a@b.com", password="secret"))
    with pytest.raises(InvalidEmail):
        bus.handle(commands.RegisterUser(email="a@b.com", password="other"))


# ── authenticate_user ─────────────────────────────────────────────────────────

def test_authenticate_user_returns_token():
    uow = FakeUnitOfWork()
    bus = make_bus(uow)
    bus.handle(commands.RegisterUser(email="a@b.com", password="secret"))
    results = bus.handle(commands.AuthenticateUser(email="a@b.com", password="secret"))
    assert results[0].startswith("token:")


def test_authenticate_wrong_password_raises():
    uow = FakeUnitOfWork()
    bus = make_bus(uow)
    bus.handle(commands.RegisterUser(email="a@b.com", password="secret"))
    with pytest.raises(InvalidCredentials):
        bus.handle(commands.AuthenticateUser(email="a@b.com", password="wrong"))


def test_authenticate_unknown_email_raises():
    with pytest.raises(InvalidCredentials):
        make_bus().handle(
            commands.AuthenticateUser(email="nobody@b.com", password="x")
        )


# ── record_transaction ────────────────────────────────────────────────────────

def test_record_transaction_stores_transaction():
    uow = FakeUnitOfWork()
    uid = uuid4()
    make_bus(uow).handle(commands.RecordTransaction(
        user_id=uid, amount=Decimal("50"), type="expense",
        category="food", date=date.today(),
    ))
    assert len(uow.transactions.list_by_user(uid)) == 1


def test_record_income_transaction():
    uow = FakeUnitOfWork()
    uid = uuid4()
    make_bus(uow).handle(commands.RecordTransaction(
        user_id=uid, amount=Decimal("1000"), type="income",
        category="salary", date=date.today(),
    ))
    txs = uow.transactions.list_by_user(uid)
    assert txs[0].type.value == "income"


# ── budget threshold event chain ──────────────────────────────────────────────

def test_recording_expense_over_threshold_sends_alert():
    uow = FakeUnitOfWork()
    notifications = FakeNotifications()
    uid = uuid4()

    # seed user (needed for notify_user_of_breach to look up email)
    user = model.User.create("user@b.com", "pass", FakeHasher())
    user.id = uid
    user.events.clear()
    uow.users._users.append(user)

    # seed a budget
    uow.budgets._budgets.append(
        model.Budget.create(uid, "food", Decimal("100"), "monthly")
    )

    bus = make_bus(uow, notifications)
    bus.handle(commands.RecordTransaction(
        user_id=uid, amount=Decimal("90"), type="expense",
        category="food", date=date.today(),
    ))

    alert = next((n for n in notifications.sent if n["type"] == "budget_alert"), None)
    assert alert is not None
    assert alert["category"] == "food"


def test_recording_income_does_not_trigger_budget_check():
    uow = FakeUnitOfWork()
    notifications = FakeNotifications()
    uid = uuid4()
    uow.budgets._budgets.append(
        model.Budget.create(uid, "salary", Decimal("100"), "monthly")
    )
    make_bus(uow, notifications).handle(commands.RecordTransaction(
        user_id=uid, amount=Decimal("90"), type="income",
        category="salary", date=date.today(),
    ))
    assert not any(n["type"] == "budget_alert" for n in notifications.sent)


def test_recording_expense_below_threshold_sends_no_alert():
    uow = FakeUnitOfWork()
    notifications = FakeNotifications()
    uid = uuid4()
    uow.budgets._budgets.append(
        model.Budget.create(uid, "food", Decimal("100"), "monthly")
    )
    make_bus(uow, notifications).handle(commands.RecordTransaction(
        user_id=uid, amount=Decimal("50"), type="expense",
        category="food", date=date.today(),
    ))
    assert not any(n["type"] == "budget_alert" for n in notifications.sent)


# ── categorise_transaction ────────────────────────────────────────────────────

def test_categorise_transaction_changes_category():
    uow = FakeUnitOfWork()
    uid = uuid4()
    bus = make_bus(uow)
    bus.handle(commands.RecordTransaction(
        user_id=uid, amount=Decimal("30"), type="expense",
        category="food", date=date.today(),
    ))
    tx = uow.transactions.list_by_user(uid)[0]
    bus.handle(commands.CategoriseTransaction(
        transaction_id=tx.id, user_id=uid, new_category="transport"
    ))
    assert tx.category.value == "transport"


def test_categorise_transaction_wrong_user_raises():
    uow = FakeUnitOfWork()
    uid = uuid4()
    make_bus(uow).handle(commands.RecordTransaction(
        user_id=uid, amount=Decimal("30"), type="expense",
        category="food", date=date.today(),
    ))
    tx = uow.transactions.list_by_user(uid)[0]
    with pytest.raises(TransactionNotFound):
        make_bus(uow).handle(commands.CategoriseTransaction(
            transaction_id=tx.id, user_id=uuid4(), new_category="transport"
        ))


# ── delete_transaction ────────────────────────────────────────────────────────

def test_delete_transaction_removes_it():
    uow = FakeUnitOfWork()
    uid = uuid4()
    bus = make_bus(uow)
    bus.handle(commands.RecordTransaction(
        user_id=uid, amount=Decimal("30"), type="expense",
        category="food", date=date.today(),
    ))
    tx = uow.transactions.list_by_user(uid)[0]
    bus.handle(commands.DeleteTransaction(transaction_id=tx.id, user_id=uid))
    assert uow.transactions.list_by_user(uid) == []


def test_delete_transaction_wrong_user_raises():
    uow = FakeUnitOfWork()
    uid = uuid4()
    make_bus(uow).handle(commands.RecordTransaction(
        user_id=uid, amount=Decimal("30"), type="expense",
        category="food", date=date.today(),
    ))
    tx = uow.transactions.list_by_user(uid)[0]
    with pytest.raises(TransactionNotFound):
        make_bus(uow).handle(
            commands.DeleteTransaction(transaction_id=tx.id, user_id=uuid4())
        )


# ── set_budget ────────────────────────────────────────────────────────────────

def test_set_budget_creates_budget():
    uow = FakeUnitOfWork()
    uid = uuid4()
    make_bus(uow).handle(commands.SetBudget(
        user_id=uid, category="food", limit_amount=Decimal("200"), period="monthly"
    ))
    assert uow.budgets.find_by_category(uid, "food", "monthly") is not None


def test_set_budget_duplicate_raises():
    uow = FakeUnitOfWork()
    uid = uuid4()
    bus = make_bus(uow)
    bus.handle(commands.SetBudget(
        user_id=uid, category="food", limit_amount=Decimal("200"), period="monthly"
    ))
    with pytest.raises(DuplicateBudget):
        bus.handle(commands.SetBudget(
            user_id=uid, category="food", limit_amount=Decimal("300"), period="monthly"
        ))


# ── adjust_budget ─────────────────────────────────────────────────────────────

def test_adjust_budget_changes_limit():
    uow = FakeUnitOfWork()
    uid = uuid4()
    bus = make_bus(uow)
    bus.handle(commands.SetBudget(
        user_id=uid, category="food", limit_amount=Decimal("200"), period="monthly"
    ))
    budget = uow.budgets.find_by_category(uid, "food", "monthly")
    bus.handle(commands.AdjustBudget(
        budget_id=budget.id, user_id=uid, new_limit=Decimal("500")
    ))
    assert budget.limit.amount == Decimal("500")


def test_adjust_budget_wrong_user_raises():
    uow = FakeUnitOfWork()
    uid = uuid4()
    make_bus(uow).handle(commands.SetBudget(
        user_id=uid, category="food", limit_amount=Decimal("200"), period="monthly"
    ))
    budget = uow.budgets.find_by_category(uid, "food", "monthly")
    with pytest.raises(BudgetNotFound):
        make_bus(uow).handle(commands.AdjustBudget(
            budget_id=budget.id, user_id=uuid4(), new_limit=Decimal("500")
        ))
