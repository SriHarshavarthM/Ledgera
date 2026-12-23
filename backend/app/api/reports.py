from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.finance import Transaction
from app.models.user import User
from app.schemas.report import IncomeSummaryResponse, ReportSummaryResponse
from app.services.csv_service import generate_transactions_csv
from app.services.finance_service import build_income_summary, build_report, month_date_range

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/summary", response_model=ReportSummaryResponse)
def get_report_summary(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReportSummaryResponse:
    today = date.today()
    if start_date is None and end_date is None:
        start_date, end_date = month_date_range(today.year, today.month)
    elif start_date is None:
        start_date = date(end_date.year, 1, 1)  # type: ignore[union-attr]
    elif end_date is None:
        end_date = today

    if start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date cannot be after end_date.",
        )

    currency = current_user.preference.currency_code if current_user.preference else "USD"
    return build_report(
        db,
        current_user.id,
        start_date=start_date,
        end_date=end_date,
        currency_code=currency,
    )


@router.get("/income-summary", response_model=IncomeSummaryResponse)
def get_income_summary(
    year: int = Query(default_factory=lambda: date.today().year, ge=2000, le=2100),
    month: int = Query(default_factory=lambda: date.today().month, ge=1, le=12),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IncomeSummaryResponse:
    currency = current_user.preference.currency_code if current_user.preference else "USD"
    return build_income_summary(
        db, current_user.id, year=year, month=month, currency_code=currency
    )


@router.get("/export-csv")
def export_csv(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    type: Optional[Literal["income", "expense"]] = Query(default=None),
    category_id: Optional[int] = Query(default=None, gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date cannot be after end_date.",
        )

    stmt = (
        select(Transaction)
        .options(joinedload(Transaction.category))
        .where(Transaction.user_id == current_user.id)
    )
    if start_date is not None:
        stmt = stmt.where(Transaction.transaction_date >= start_date)
    if end_date is not None:
        stmt = stmt.where(Transaction.transaction_date <= end_date)
    if type is not None:
        stmt = stmt.where(Transaction.type == type)
    if category_id is not None:
        stmt = stmt.where(Transaction.category_id == category_id)
    stmt = stmt.order_by(Transaction.transaction_date.desc(), Transaction.id.desc())

    rows = db.scalars(stmt).all()
    csv_content = generate_transactions_csv(rows)

    filename_parts = ["ledgera_report"]
    if start_date:
        filename_parts.append(start_date.isoformat())
    if end_date:
        filename_parts.append(end_date.isoformat())
    filename = "_".join(filename_parts) + ".csv"

    return Response(
        content=csv_content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
