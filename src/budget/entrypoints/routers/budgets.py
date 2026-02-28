from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from budget.domain.commands import AdjustBudget, SetBudget
from budget.entrypoints.dependencies import get_bus, get_current_user_id, get_uow
from budget.service_layer.errors import BudgetNotFound, DuplicateBudget
from budget.service_layer.messagebus import MessageBus
from budget.service_layer.unit_of_work import SqlAlchemyUnitOfWork
from budget import views

router = APIRouter(prefix="/budgets", tags=["budgets"])


class SetBudgetRequest(BaseModel):
    category: str
    limit_amount: Decimal
    period: str


class AdjustBudgetRequest(BaseModel):
    new_limit: Decimal


@router.get("")
def get_budgets(
    user_id: str = Depends(get_current_user_id),
    uow: SqlAlchemyUnitOfWork = Depends(get_uow),
):
    return views.list_budgets(UUID(user_id), uow)


@router.get("/{category}/{period}/status")
def get_budget_status(
    category: str,
    period: str,
    user_id: str = Depends(get_current_user_id),
    uow: SqlAlchemyUnitOfWork = Depends(get_uow),
):
    result = views.budget_status(UUID(user_id), category, period, uow)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Budget not found")
    return result


@router.post("", status_code=status.HTTP_201_CREATED)
def set_budget(
    body: SetBudgetRequest,
    user_id: str = Depends(get_current_user_id),
    bus: MessageBus = Depends(get_bus),
):
    try:
        bus.handle(SetBudget(
            user_id=UUID(user_id),
            category=body.category,
            limit_amount=body.limit_amount,
            period=body.period,
        ))
    except DuplicateBudget as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    return {"detail": "budget set"}


@router.put("/{budget_id}", status_code=status.HTTP_200_OK)
def adjust_budget(
    budget_id: UUID,
    body: AdjustBudgetRequest,
    user_id: str = Depends(get_current_user_id),
    bus: MessageBus = Depends(get_bus),
):
    try:
        bus.handle(AdjustBudget(
            budget_id=budget_id,
            user_id=UUID(user_id),
            new_limit=body.new_limit,
        ))
    except BudgetNotFound:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Budget not found")
    return {"detail": "budget adjusted"}
