from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.finance import Budget, Category, Transaction
from app.models.user import User
from app.schemas.budget import BudgetCreate, BudgetStatusOut, BudgetSummaryResponse, BudgetUpdate
from app.services.finance_service import (
    build_budget_summary,
    compute_budget_status,
    month_date_range,
    to_decimal,
)

router = APIRouter(prefix="/budgets", tags=["Budgets"])


@router.get("", response_model=BudgetSummaryResponse)
def get_budgets(
    year: int = Query(default_factory=lambda: date.today().year, ge=2000, le=2100),
    month: int = Query(default_factory=lambda: date.today().month, ge=1, le=12),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BudgetSummaryResponse:
    return build_budget_summary(db, current_user.id, year, month)


@router.post("", response_model=BudgetStatusOut, status_code=status.HTTP_201_CREATED)
def create_budget(
    payload: BudgetCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BudgetStatusOut:
    cat_name = "Overall Monthly Budget"
    cat_color = "#1E293B"
    if payload.category_id is not None:
        category = db.scalar(
            select(Category).where(
                Category.id == payload.category_id, Category.user_id == current_user.id
            )
        )
        if category is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")
        if category.type != "expense":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Budgets can only be assigned to expense categories.",
            )
        cat_name = category.name
        cat_color = category.color

    dup_stmt = select(Budget).where(
        Budget.user_id == current_user.id,
        Budget.year == payload.year,
        Budget.month == payload.month,
    )
    if payload.category_id is None:
        dup_stmt = dup_stmt.where(Budget.category_id.is_(None))
    else:
        dup_stmt = dup_stmt.where(Budget.category_id == payload.category_id)
    if db.scalar(dup_stmt) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A budget for this scope and month already exists.",
        )

    default_threshold = (
        current_user.preference.budget_warning_threshold if current_user.preference else 80
    )
    budget = Budget(
        user_id=current_user.id,
        category_id=payload.category_id,
        year=payload.year,
        month=payload.month,
        amount=payload.amount,
        warning_threshold=payload.warning_threshold or default_threshold,
    )
    db.add(budget)
    db.commit()
    db.refresh(budget)

    start_dt, end_dt = month_date_range(budget.year, budget.month)
    spent_stmt = select(func.coalesce(func.sum(Transaction.amount), 0)).where(
        Transaction.user_id == current_user.id,
        Transaction.type == "expense",
        Transaction.transaction_date >= start_dt,
        Transaction.transaction_date <= end_dt,
    )
    if budget.category_id is not None:
        spent_stmt = spent_stmt.where(Transaction.category_id == budget.category_id)
    spent = to_decimal(db.scalar(spent_stmt))
    return compute_budget_status(budget, spent, category_name=cat_name, category_color=cat_color)


@router.patch("/{budget_id}", response_model=BudgetStatusOut)
def update_budget(
    budget_id: int,
    payload: BudgetUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BudgetStatusOut:
    budget = db.scalar(
        select(Budget)
        .options(joinedload(Budget.category))
        .where(Budget.id == budget_id, Budget.user_id == current_user.id)
    )
    if budget is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Budget not found.")

    if payload.amount is not None:
        budget.amount = payload.amount
    if payload.warning_threshold is not None:
        budget.warning_threshold = payload.warning_threshold

    db.commit()
    db.refresh(budget)

    start_dt, end_dt = month_date_range(budget.year, budget.month)
    spent_stmt = select(func.coalesce(func.sum(Transaction.amount), 0)).where(
        Transaction.user_id == current_user.id,
        Transaction.type == "expense",
        Transaction.transaction_date >= start_dt,
        Transaction.transaction_date <= end_dt,
    )
    if budget.category_id is not None:
        spent_stmt = spent_stmt.where(Transaction.category_id == budget.category_id)
    spent = to_decimal(db.scalar(spent_stmt))

    return compute_budget_status(
        budget,
        spent,
        category_name=budget.category.name if budget.category else "Overall Monthly Budget",
        category_color=budget.category.color if budget.category else "#1E293B",
    )


@router.delete("/{budget_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def delete_budget(
    budget_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    budget = db.scalar(
        select(Budget).where(Budget.id == budget_id, Budget.user_id == current_user.id)
    )
    if budget is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Budget not found.")
    db.delete(budget)
    db.commit()
