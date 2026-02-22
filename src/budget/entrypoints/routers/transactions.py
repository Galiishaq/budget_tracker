from datetime import date
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from budget.domain.commands import (
    CategoriseTransaction,
    DeleteTransaction,
    RecordTransaction,
    UpdateTransaction,
)
from budget.entrypoints.dependencies import get_bus, get_current_user_id
from budget.service_layer.errors import TransactionNotFound
from budget.service_layer.messagebus import MessageBus

router = APIRouter(prefix="/transactions", tags=["transactions"])


class RecordTransactionRequest(BaseModel):
    amount: Decimal
    type: str
    category: str
    date: date
    note: str = ""


class UpdateTransactionRequest(BaseModel):
    amount: Decimal = None
    category: str = None
    note: str = None


class CategoriseRequest(BaseModel):
    category: str


@router.post("", status_code=status.HTTP_201_CREATED)
def record_transaction(
    body: RecordTransactionRequest,
    user_id: str = Depends(get_current_user_id),
    bus: MessageBus = Depends(get_bus),
):
    bus.handle(RecordTransaction(
        user_id=UUID(user_id),
        amount=body.amount,
        type=body.type,
        category=body.category,
        date=body.date,
        note=body.note,
    ))
    return {"detail": "recorded"}


@router.put("/{transaction_id}", status_code=status.HTTP_200_OK)
def update_transaction(
    transaction_id: UUID,
    body: UpdateTransactionRequest,
    user_id: str = Depends(get_current_user_id),
    bus: MessageBus = Depends(get_bus),
):
    try:
        bus.handle(UpdateTransaction(
            transaction_id=transaction_id,
            user_id=UUID(user_id),
            amount=body.amount,
            category=body.category,
            note=body.note,
        ))
    except TransactionNotFound:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    return {"detail": "updated"}


@router.patch("/{transaction_id}/category", status_code=status.HTTP_200_OK)
def categorise_transaction(
    transaction_id: UUID,
    body: CategoriseRequest,
    user_id: str = Depends(get_current_user_id),
    bus: MessageBus = Depends(get_bus),
):
    try:
        bus.handle(CategoriseTransaction(
            transaction_id=transaction_id,
            user_id=UUID(user_id),
            new_category=body.category,
        ))
    except TransactionNotFound:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    return {"detail": "categorised"}


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(
    transaction_id: UUID,
    user_id: str = Depends(get_current_user_id),
    bus: MessageBus = Depends(get_bus),
):
    try:
        bus.handle(DeleteTransaction(
            transaction_id=transaction_id,
            user_id=UUID(user_id),
        ))
    except TransactionNotFound:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
