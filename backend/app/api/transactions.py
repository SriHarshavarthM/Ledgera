from __future__ import annotations

import math
from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.finance import Category, Transaction
from app.models.user import User
from app.schemas.transaction import (
    TransactionCreate,
    TransactionListResponse,
    TransactionOut,
    TransactionUpdate,
)
from app.services.finance_service import serialize_transaction

router = APIRouter(prefix="/transactions", tags=["Transactions"])


def _get_owned_category(db: Session, user_id: int, category_id: int, expected_type: str) -> Category:
    category = db.scalar(
        select(Category).where(Category.id == category_id, Category.user_id == user_id)
    )
    if category is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")
    if category.type != expected_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Selected category does not match transaction type '{expected_type}'.",
        )
    return category


@router.get("", response_model=TransactionListResponse)
def list_transactions(
    search: Optional[str] = Query(default=None, max_length=120),
    type: Optional[Literal["income", "expense"]] = Query(default=None),
    category_id: Optional[int] = Query(default=None, gt=0),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    min_amount: Optional[Decimal] = Query(default=None, ge=0),
    max_amount: Optional[Decimal] = Query(default=None, ge=0),
    recurring_only: bool = Query(default=False),
    sort_by: Literal["date", "amount"] = Query(default="date"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TransactionListResponse:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date cannot be after end_date.",
        )
    if min_amount is not None and max_amount is not None and min_amount > max_amount:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="min_amount cannot be greater than max_amount.",
        )

    filters = [Transaction.user_id == current_user.id]
    if type is not None:
        filters.append(Transaction.type == type)
    if category_id is not None:
        filters.append(Transaction.category_id == category_id)
    if start_date is not None:
        filters.append(Transaction.transaction_date >= start_date)
    if end_date is not None:
        filters.append(Transaction.transaction_date <= end_date)
    if min_amount is not None:
        filters.append(Transaction.amount >= min_amount)
    if max_amount is not None:
        filters.append(Transaction.amount <= max_amount)
    if recurring_only:
        filters.append(Transaction.is_recurring.is_(True))
    if search:
        term = f"%{search.strip().lower()}%"
        filters.append(
            or_(
                func.lower(Transaction.title).like(term),
                func.lower(Transaction.description).like(term),
            )
        )

    total = int(db.scalar(select(func.count(Transaction.id)).where(*filters)) or 0)
    total_pages = max(1, math.ceil(total / page_size))

    sort_col = Transaction.transaction_date if sort_by == "date" else Transaction.amount
    order_expr = sort_col.asc() if sort_order == "asc" else sort_col.desc()

    rows = db.scalars(
        select(Transaction)
        .options(joinedload(Transaction.category))
        .where(*filters)
        .order_by(order_expr, Transaction.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return TransactionListResponse(
        items=[serialize_transaction(tx) for tx in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{transaction_id}", response_model=TransactionOut)
def get_transaction(
    transaction_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TransactionOut:
    tx = db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.category))
        .where(Transaction.id == transaction_id, Transaction.user_id == current_user.id)
    )
    if tx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found.")
    return serialize_transaction(tx)


@router.post("", response_model=TransactionOut, status_code=status.HTTP_201_CREATED)
def create_transaction(
    payload: TransactionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TransactionOut:
    # Return existing record when client retries with the same idempotency_key
    if payload.idempotency_key:
        existing = db.scalar(
            select(Transaction)
            .options(joinedload(Transaction.category))
            .where(
                Transaction.user_id == current_user.id,
                Transaction.idempotency_key == payload.idempotency_key,
            )
        )
        if existing is not None:
            return serialize_transaction(existing)

    _get_owned_category(db, current_user.id, payload.category_id, payload.type)

    tx = Transaction(
        user_id=current_user.id,
        category_id=payload.category_id,
        title=payload.title,
        amount=payload.amount,
        type=payload.type,
        transaction_date=payload.transaction_date,
        description=payload.description,
        is_recurring=payload.is_recurring,
        recurrence_interval=payload.recurrence_interval,
        idempotency_key=payload.idempotency_key,
    )
    db.add(tx)
    db.commit()

    loaded = db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.category))
        .where(Transaction.id == tx.id, Transaction.user_id == current_user.id)
    )
    return serialize_transaction(loaded)


@router.patch("/{transaction_id}", response_model=TransactionOut)
def update_transaction(
    transaction_id: int,
    payload: TransactionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TransactionOut:
    tx = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id, Transaction.user_id == current_user.id
        )
    )
    if tx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found.")

    new_type = payload.type if payload.type is not None else tx.type
    new_category_id = payload.category_id if payload.category_id is not None else tx.category_id
    if payload.type is not None or payload.category_id is not None:
        _get_owned_category(db, current_user.id, new_category_id, new_type)

    if payload.title is not None:
        tx.title = payload.title
    if payload.amount is not None:
        tx.amount = payload.amount
    if payload.type is not None:
        tx.type = payload.type
    if payload.category_id is not None:
        tx.category_id = payload.category_id
    if payload.transaction_date is not None:
        tx.transaction_date = payload.transaction_date
    if payload.description is not None:
        tx.description = payload.description
    if payload.is_recurring is not None:
        tx.is_recurring = payload.is_recurring
        if not payload.is_recurring:
            tx.recurrence_interval = None
        elif payload.recurrence_interval is not None:
            tx.recurrence_interval = payload.recurrence_interval
        elif not tx.recurrence_interval:
            tx.recurrence_interval = "monthly"
    elif payload.recurrence_interval is not None and tx.is_recurring:
        tx.recurrence_interval = payload.recurrence_interval

    db.commit()

    loaded = db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.category))
        .where(Transaction.id == tx.id, Transaction.user_id == current_user.id)
    )
    return serialize_transaction(loaded)


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def delete_transaction(
    transaction_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tx = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id, Transaction.user_id == current_user.id
        )
    )
    if tx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found.")
    db.delete(tx)
    db.commit()
