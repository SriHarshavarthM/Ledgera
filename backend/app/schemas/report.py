from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel

from app.schemas.dashboard import CategoryBreakdownItem, MonthlyComparisonPoint


class ReportSummaryResponse(BaseModel):
    start_date: date
    end_date: date
    currency_code: str
    total_income: str
    total_expenses: str
    net_savings: str
    savings_rate_percent: float
    transaction_count: int
    highest_spending_category: Optional[CategoryBreakdownItem]
    lowest_spending_category: Optional[CategoryBreakdownItem]
    category_breakdown: list[CategoryBreakdownItem]
    income_vs_expenses: list[MonthlyComparisonPoint]


class IncomeSummaryResponse(BaseModel):
    year: int
    month: int
    currency_code: str
    monthly_income: str
    yearly_income: str
    recurring_income_count: int
    sources_breakdown: list[CategoryBreakdownItem]
