from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from budget.domain import commands, events, model
from budget.domain.model import Money
from budget.service_layer.errors import (
    BudgetNotFound,
    DuplicateBudget,
    InvalidCredentials,
    InvalidEmail,
    TransactionNotFound,
)
from budget.service_layer.unit_of_work import AbstractUnitOfWork
from budget.adapters.notifications import AbstractNotifications


# ── Command handlers ──────────────────────────────────────────────────────────

def register_user(
    cmd: commands.RegisterUser,
    uow: AbstractUnitOfWork,
    hasher,
    notifications: AbstractNotifications,
):
    with uow:
        if uow.users.get_by_email(cmd.email):
            raise InvalidEmail(f"{cmd.email} is already registered")
        user = model.User.create(cmd.email, cmd.password, hasher)
        uow.users.add(user)
        uow.commit()


def authenticate_user(
    cmd: commands.AuthenticateUser,
    uow: AbstractUnitOfWork,
    hasher,
    token_issuer,
) -> str:
    with uow:
        user = uow.users.get_by_email(cmd.email)
        if not user or not user.verify_password(cmd.password, hasher):
            raise InvalidCredentials()
        return token_issuer.issue(user_id=str(user.id))


def record_transaction(cmd: commands.RecordTransaction, uow: AbstractUnitOfWork):
    with uow:
        tx = model.Transaction.record(
            user_id=cmd.user_id,
            amount=cmd.amount,
            type=cmd.type,
            category=cmd.category,
            date=cmd.date,
            note=cmd.note,
        )
        uow.transactions.add(tx)
        uow.commit()


def categorise_transaction(
    cmd: commands.CategoriseTransaction, uow: AbstractUnitOfWork
):
    with uow:
        tx = uow.transactions.get_by_id(cmd.transaction_id)
        if tx is None or tx.user_id != cmd.user_id:
            raise TransactionNotFound(cmd.transaction_id)
        tx.recategorise(cmd.new_category)
        uow.commit()


def update_transaction(cmd: commands.UpdateTransaction, uow: AbstractUnitOfWork):
    with uow:
        tx = uow.transactions.get_by_id(cmd.transaction_id)
        if tx is None or tx.user_id != cmd.user_id:
            raise TransactionNotFound(cmd.transaction_id)
        tx.update(amount=cmd.amount, category=cmd.category, note=cmd.note)
        uow.commit()


def delete_transaction(cmd: commands.DeleteTransaction, uow: AbstractUnitOfWork):
    with uow:
        tx = uow.transactions.get_by_id(cmd.transaction_id)
        if tx is None or tx.user_id != cmd.user_id:
            raise TransactionNotFound(cmd.transaction_id)
        uow.transactions.remove(tx)
        uow.commit()


def set_budget(cmd: commands.SetBudget, uow: AbstractUnitOfWork):
    with uow:
        if uow.budgets.find_by_category(cmd.user_id, cmd.category, cmd.period):
            raise DuplicateBudget(cmd.category, cmd.period)
        budget = model.Budget.create(
            cmd.user_id, cmd.category, cmd.limit_amount, cmd.period
        )
        uow.budgets.add(budget)
        uow.commit()


def adjust_budget(cmd: commands.AdjustBudget, uow: AbstractUnitOfWork):
    with uow:
        budget = uow.budgets.get_by_id(cmd.budget_id)
        if budget is None or budget.user_id != cmd.user_id:
            raise BudgetNotFound(cmd.budget_id)
        budget.adjust_limit(cmd.new_limit)
        uow.commit()


# ── Event handlers ────────────────────────────────────────────────────────────

def send_welcome_email(
    event: events.UserRegistered, notifications: AbstractNotifications
):
    notifications.send_welcome(event.email)


def check_budget_threshold(
    event: events.TransactionRecorded, uow: AbstractUnitOfWork
):
    if event.type != "expense":
        return
    with uow:
        budget = uow.budgets.find_by_category(
            event.user_id, event.category, "monthly"
        )
        if budget is None:
            return
        from_date, to_date = _current_month_range(event.date)
        total_spent = uow.transactions.sum_by_category(
            event.user_id, event.category, from_date, to_date
        )
        budget.check_threshold(Money(total_spent))
        uow.commit()


def notify_user_of_breach(
    event: events.BudgetThresholdBreached,
    uow: AbstractUnitOfWork,
    notifications: AbstractNotifications,
):
    with uow:
        user = uow.users.get_by_id(event.user_id)
        if user:
            notifications.send_budget_alert(
                to_email=user.email.address,
                category=event.category,
                percent=event.percent,
                limit=event.limit,
            )


# ── Helpers ───────────────────────────────────────────────────────────────────

def _current_month_range(ref_date: date) -> tuple[date, date]:
    start = ref_date.replace(day=1)
    if ref_date.month == 12:
        end = ref_date.replace(year=ref_date.year + 1, month=1, day=1)
    else:
        end = ref_date.replace(month=ref_date.month + 1, day=1)
    return start, end - timedelta(days=1)
