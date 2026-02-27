"""
CQRS read side — raw SQL queries through the UoW session.
Completely decoupled from the ORM mapping and domain model.
"""
from datetime import date
from uuid import UUID

from sqlalchemy import text

from budget.service_layer.unit_of_work import AbstractUnitOfWork


def list_transactions(
    user_id: UUID,
    uow: AbstractUnitOfWork,
    category: str = None,
    type: str = None,
    from_date: date = None,
    to_date: date = None,
) -> list[dict]:
    clauses = ["user_id = :user_id"]
    params: dict = {"user_id": str(user_id)}

    if category:
        clauses.append("category = :category")
        params["category"] = category
    if type:
        clauses.append("type = :type")
        params["type"] = type
    if from_date:
        clauses.append("date >= :from_date")
        params["from_date"] = from_date
    if to_date:
        clauses.append("date <= :to_date")
        params["to_date"] = to_date

    where = " AND ".join(clauses)
    with uow:
        rows = uow.session.execute(
            text(
                f"SELECT id, user_id, amount, currency, type, category, date, note"
                f" FROM transactions WHERE {where} ORDER BY date DESC"
            ),
            params,
        )
    return [dict(r._mapping) for r in rows]


def list_budgets(user_id: UUID, uow: AbstractUnitOfWork) -> list[dict]:
    with uow:
        rows = uow.session.execute(
            text(
                "SELECT id, user_id, category, limit_amount, currency, period"
                " FROM budgets WHERE user_id = :user_id"
            ),
            {"user_id": str(user_id)},
        )
    return [dict(r._mapping) for r in rows]


def budget_status(
    user_id: UUID,
    category: str,
    period: str,
    uow: AbstractUnitOfWork,
) -> dict | None:
    with uow:
        budget_row = uow.session.execute(
            text(
                "SELECT id, limit_amount, currency, period FROM budgets"
                " WHERE user_id = :user_id AND category = :category AND period = :period"
            ),
            {"user_id": str(user_id), "category": category, "period": period},
        ).mappings().one_or_none()

        if budget_row is None:
            return None

        today = date.today()
        start = today.replace(day=1)

        spent = uow.session.execute(
            text(
                "SELECT COALESCE(SUM(amount), 0) FROM transactions"
                " WHERE user_id = :user_id AND category = :category"
                " AND type = 'expense' AND date >= :start AND date <= :today"
            ),
            {"user_id": str(user_id), "category": category, "start": start, "today": today},
        ).scalar()

    limit = budget_row["limit_amount"]
    percent = round(float(spent) / float(limit) * 100, 1) if limit else 0.0

    return {
        "budget_id": budget_row["id"],
        "category": category,
        "period": period,
        "limit_amount": limit,
        "currency": budget_row["currency"],
        "spent": spent,
        "remaining": limit - spent,
        "percent_used": percent,
    }


def spending_summary(
    user_id: UUID,
    from_date: date,
    to_date: date,
    uow: AbstractUnitOfWork,
) -> list[dict]:
    """Total spending per category in the given date range, highest first."""
    with uow:
        rows = uow.session.execute(
            text(
                "SELECT category, SUM(amount) AS total, COUNT(id) AS count"
                " FROM transactions"
                " WHERE user_id = :user_id AND type = 'expense'"
                " AND date >= :from_date AND date <= :to_date"
                " GROUP BY category ORDER BY total DESC"
            ),
            {"user_id": str(user_id), "from_date": from_date, "to_date": to_date},
        )
    return [dict(r._mapping) for r in rows]
