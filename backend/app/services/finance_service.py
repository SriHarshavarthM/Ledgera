from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.finance import Budget, Category, Transaction
from app.schemas.budget import BudgetStatusOut, BudgetSummaryResponse
from app.schemas.dashboard import (
    CategoryBreakdownItem,
    DashboardResponse,
    MonthlyComparisonPoint,
    SpendingTrendPoint,
)
from app.schemas.report import IncomeSummaryResponse, ReportSummaryResponse
from app.schemas.transaction import TransactionOut

ZERO = Decimal("0.00")


def to_decimal(value: Decimal | int | str | None) -> Decimal:
    if value is None:
        return ZERO
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def fmt_money(value: Decimal) -> str:
    return f"{to_decimal(value):.2f}"


def month_date_range(year: int, month: int) -> tuple[date, date]:
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)


def shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    total = year * 12 + (month - 1) + delta
    return total // 12, (total % 12) + 1


def serialize_transaction(tx: Transaction) -> TransactionOut:
    return TransactionOut(
        id=tx.id,
        title=tx.title,
        amount=fmt_money(tx.amount),
        type=tx.type,
        category_id=tx.category_id,
        category_name=tx.category.name if tx.category else "Uncategorized",
        category_color=tx.category.color if tx.category else "#64748B",
        transaction_date=tx.transaction_date,
        description=tx.description,
        is_recurring=tx.is_recurring,
        recurrence_interval=tx.recurrence_interval,
        created_at=tx.created_at,
        updated_at=tx.updated_at,
    )


def compute_budget_status(
    budget: Budget,
    spent: Decimal,
    *,
    category_name: str,
    category_color: str,
) -> BudgetStatusOut:
    limit_amt = to_decimal(budget.amount)
    spent_amt = to_decimal(spent)
    remaining = limit_amt - spent_amt
    utilization = (
        float((spent_amt / limit_amt * Decimal("100")).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        if limit_amt > ZERO
        else 0.0
    )
    if spent_amt > limit_amt:
        status = "exceeded"
    elif utilization >= budget.warning_threshold:
        status = "warning"
    else:
        status = "normal"

    return BudgetStatusOut(
        id=budget.id,
        category_id=budget.category_id,
        category_name=category_name,
        category_color=category_color,
        year=budget.year,
        month=budget.month,
        amount=fmt_money(limit_amt),
        spent=fmt_money(spent_amt),
        remaining=fmt_money(remaining),
        utilization_percent=utilization,
        warning_threshold=budget.warning_threshold,
        status=status,
        created_at=budget.created_at,
        updated_at=budget.updated_at,
    )


def _sum_by_type(
    db: Session,
    user_id: int,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
) -> tuple[Decimal, Decimal]:
    stmt = select(Transaction.type, func.coalesce(func.sum(Transaction.amount), 0)).where(
        Transaction.user_id == user_id
    )
    if start_date is not None:
        stmt = stmt.where(Transaction.transaction_date >= start_date)
    if end_date is not None:
        stmt = stmt.where(Transaction.transaction_date <= end_date)
    stmt = stmt.group_by(Transaction.type)

    income = ZERO
    expense = ZERO
    for tx_type, total in db.execute(stmt).all():
        if tx_type == "income":
            income = to_decimal(total)
        elif tx_type == "expense":
            expense = to_decimal(total)
    return income, expense


def _category_breakdown(
    db: Session,
    user_id: int,
    *,
    tx_type: str,
    start_date: date,
    end_date: date,
) -> list[CategoryBreakdownItem]:
    stmt = (
        select(
            Category.id,
            Category.name,
            Category.color,
            func.coalesce(func.sum(Transaction.amount), 0),
            func.count(Transaction.id),
        )
        .join(Transaction, Transaction.category_id == Category.id)
        .where(
            Transaction.user_id == user_id,
            Category.user_id == user_id,
            Transaction.type == tx_type,
            Transaction.transaction_date >= start_date,
            Transaction.transaction_date <= end_date,
        )
        .group_by(Category.id, Category.name, Category.color)
    )
    rows = db.execute(stmt).all()
    grand_total = sum((to_decimal(r[3]) for r in rows), ZERO)
    items = []
    for cat_id, name, color, total_raw, count in rows:
        total = to_decimal(total_raw)
        pct = (
            float((total / grand_total * Decimal("100")).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
            if grand_total > ZERO
            else 0.0
        )
        items.append(
            CategoryBreakdownItem(
                category_id=cat_id,
                name=name,
                color=color,
                total=fmt_money(total),
                percentage=pct,
                count=int(count),
            )
        )
    items.sort(key=lambda item: Decimal(item.total), reverse=True)
    return items


def build_budget_summary(db: Session, user_id: int, year: int, month: int) -> BudgetSummaryResponse:
    start_dt, end_dt = month_date_range(year, month)
    budgets = list(
        db.scalars(
            select(Budget)
            .options(joinedload(Budget.category))
            .where(Budget.user_id == user_id, Budget.year == year, Budget.month == month)
        ).all()
    )

    spent_rows = db.execute(
        select(Transaction.category_id, func.coalesce(func.sum(Transaction.amount), 0))
        .where(
            Transaction.user_id == user_id,
            Transaction.type == "expense",
            Transaction.transaction_date >= start_dt,
            Transaction.transaction_date <= end_dt,
        )
        .group_by(Transaction.category_id)
    ).all()
    spent_by_cat: dict[int, Decimal] = {cat_id: to_decimal(val) for cat_id, val in spent_rows}
    total_spent_month = sum(spent_by_cat.values(), ZERO)

    overall_out: BudgetStatusOut | None = None
    category_outs: list[BudgetStatusOut] = []
    total_allocated = ZERO
    alerts: list[str] = []

    for b in budgets:
        if b.category_id is None:
            overall_out = compute_budget_status(
                b,
                total_spent_month,
                category_name="Overall Monthly Budget",
                category_color="#1E293B",
            )
            if overall_out.status == "exceeded":
                alerts.append(
                    f"Overall monthly budget exceeded ({overall_out.utilization_percent:.1f}% used)."
                )
            elif overall_out.status == "warning":
                alerts.append(
                    f"Approaching overall monthly budget ({overall_out.utilization_percent:.1f}% used)."
                )
        else:
            cat_name = b.category.name if b.category else "Category"
            cat_color = b.category.color if b.category else "#64748B"
            cat_spent = spent_by_cat.get(b.category_id, ZERO)
            status_out = compute_budget_status(
                b,
                cat_spent,
                category_name=cat_name,
                category_color=cat_color,
            )
            category_outs.append(status_out)
            total_allocated += to_decimal(b.amount)
            if status_out.status == "exceeded":
                alerts.append(f"{cat_name} budget exceeded ({status_out.utilization_percent:.1f}% used).")
            elif status_out.status == "warning":
                alerts.append(f"{cat_name} is approaching its budget limit ({status_out.utilization_percent:.1f}% used).")

    category_outs.sort(key=lambda item: item.utilization_percent, reverse=True)

    return BudgetSummaryResponse(
        year=year,
        month=month,
        overall_budget=overall_out,
        category_budgets=category_outs,
        total_allocated_categories=fmt_money(total_allocated),
        total_spent_month=fmt_money(total_spent_month),
        alerts=alerts,
    )


def _monthly_series(
    db: Session,
    user_id: int,
    *,
    start_date: date,
    end_date: date,
) -> list[MonthlyComparisonPoint]:
    txs = db.execute(
        select(Transaction.transaction_date, Transaction.type, Transaction.amount).where(
            Transaction.user_id == user_id,
            Transaction.transaction_date >= start_date,
            Transaction.transaction_date <= end_date,
        )
    ).all()

    buckets: dict[tuple[int, int], dict[str, Decimal]] = defaultdict(
        lambda: {"income": ZERO, "expense": ZERO}
    )
    for tx_date, tx_type, amount in txs:
        key = (tx_date.year, tx_date.month)
        buckets[key][tx_type] += to_decimal(amount)

    points: list[MonthlyComparisonPoint] = []
    cur_y, cur_m = start_date.year, start_date.month
    end_y, end_m = end_date.year, end_date.month
    while (cur_y, cur_m) <= (end_y, end_m):
        vals = buckets[(cur_y, cur_m)]
        inc = vals["income"]
        exp = vals["expense"]
        points.append(
            MonthlyComparisonPoint(
                period=f"{cur_y:04d}-{cur_m:02d}",
                label=f"{calendar.month_abbr[cur_m]} {cur_y}",
                income=fmt_money(inc),
                expense=fmt_money(exp),
                net=fmt_money(inc - exp),
            )
        )
        cur_y, cur_m = shift_month(cur_y, cur_m, 1)
    return points


def build_dashboard(
    db: Session,
    user_id: int,
    *,
    year: int,
    month: int,
    currency_code: str,
) -> DashboardResponse:
    start_dt, end_dt = month_date_range(year, month)
    monthly_income, monthly_expenses = _sum_by_type(
        db, user_id, start_date=start_dt, end_date=end_dt
    )
    # Available balance reflects all-time income minus expenses (accurate cumulative balance)
    all_income, all_expenses = _sum_by_type(db, user_id)
    available_balance = all_income - all_expenses

    budget_summary = build_budget_summary(db, user_id, year, month)
    overall = budget_summary.overall_budget

    cat_dist = _category_breakdown(
        db, user_id, tx_type="expense", start_date=start_dt, end_date=end_dt
    )
    highest_cat = cat_dist[0] if cat_dist else None

    recent_rows = db.scalars(
        select(Transaction)
        .options(joinedload(Transaction.category))
        .where(Transaction.user_id == user_id)
        .order_by(Transaction.transaction_date.desc(), Transaction.id.desc())
        .limit(8)
    ).all()

    # Last 6 months ending at selected (year, month)
    start_6y, start_6m = shift_month(year, month, -5)
    six_start, _ = month_date_range(start_6y, start_6m)
    income_vs_expenses = _monthly_series(db, user_id, start_date=six_start, end_date=end_dt)

    # Daily spending trend for the selected month
    daily_rows = db.execute(
        select(Transaction.transaction_date, func.coalesce(func.sum(Transaction.amount), 0))
        .where(
            Transaction.user_id == user_id,
            Transaction.type == "expense",
            Transaction.transaction_date >= start_dt,
            Transaction.transaction_date <= end_dt,
        )
        .group_by(Transaction.transaction_date)
        .order_by(Transaction.transaction_date.asc())
    ).all()
    daily_map: dict[date, Decimal] = {d: to_decimal(amt) for d, amt in daily_rows}
    days_in_month = calendar.monthrange(year, month)[1]
    spending_trends = [
        SpendingTrendPoint(
            date=date(year, month, day).isoformat(),
            amount=fmt_money(daily_map.get(date(year, month, day), ZERO)),
        )
        for day in range(1, days_in_month + 1)
    ]

    return DashboardResponse(
        year=year,
        month=month,
        currency_code=currency_code,
        total_monthly_income=fmt_money(monthly_income),
        total_monthly_expenses=fmt_money(monthly_expenses),
        available_balance=fmt_money(available_balance),
        monthly_net=fmt_money(monthly_income - monthly_expenses),
        overall_budget=overall.amount if overall else None,
        remaining_monthly_budget=overall.remaining if overall else None,
        budget_utilization_percent=overall.utilization_percent if overall else None,
        budget_status=overall.status if overall else None,
        highest_spending_category=highest_cat,
        recent_transactions=[serialize_transaction(tx) for tx in recent_rows],
        income_vs_expenses=income_vs_expenses,
        category_distribution=cat_dist,
        spending_trends=spending_trends,
        budget_alerts=budget_summary.alerts,
    )


def build_report(
    db: Session,
    user_id: int,
    *,
    start_date: date,
    end_date: date,
    currency_code: str,
) -> ReportSummaryResponse:
    total_income, total_expenses = _sum_by_type(
        db, user_id, start_date=start_date, end_date=end_date
    )
    tx_count = int(
        db.scalar(
            select(func.count(Transaction.id)).where(
                Transaction.user_id == user_id,
                Transaction.transaction_date >= start_date,
                Transaction.transaction_date <= end_date,
            )
        )
        or 0
    )
    breakdown = _category_breakdown(
        db, user_id, tx_type="expense", start_date=start_date, end_date=end_date
    )
    highest = breakdown[0] if breakdown else None
    lowest = breakdown[-1] if breakdown else None
    net_savings = total_income - total_expenses
    savings_rate = (
        float((net_savings / total_income * Decimal("100")).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        if total_income > ZERO
        else 0.0
    )
    series = _monthly_series(db, user_id, start_date=start_date, end_date=end_date)

    return ReportSummaryResponse(
        start_date=start_date,
        end_date=end_date,
        currency_code=currency_code,
        total_income=fmt_money(total_income),
        total_expenses=fmt_money(total_expenses),
        net_savings=fmt_money(net_savings),
        savings_rate_percent=savings_rate,
        transaction_count=tx_count,
        highest_spending_category=highest,
        lowest_spending_category=lowest,
        category_breakdown=breakdown,
        income_vs_expenses=series,
    )


def build_income_summary(
    db: Session,
    user_id: int,
    *,
    year: int,
    month: int,
    currency_code: str,
) -> IncomeSummaryResponse:
    m_start, m_end = month_date_range(year, month)
    y_start, y_end = date(year, 1, 1), date(year, 12, 31)

    monthly_income, _ = _sum_by_type(db, user_id, start_date=m_start, end_date=m_end)
    yearly_income, _ = _sum_by_type(db, user_id, start_date=y_start, end_date=y_end)
    recurring_count = int(
        db.scalar(
            select(func.count(Transaction.id)).where(
                Transaction.user_id == user_id,
                Transaction.type == "income",
                Transaction.is_recurring.is_(True),
            )
        )
        or 0
    )
    sources = _category_breakdown(
        db, user_id, tx_type="income", start_date=y_start, end_date=y_end
    )

    return IncomeSummaryResponse(
        year=year,
        month=month,
        currency_code=currency_code,
        monthly_income=fmt_money(monthly_income),
        yearly_income=fmt_money(yearly_income),
        recurring_income_count=recurring_count,
        sources_breakdown=sources,
    )
