from __future__ import annotations

from typing import Optional

from pydantic import BaseModel

from app.schemas.transaction import TransactionOut


class CategoryBreakdownItem(BaseModel):
    category_id: int
    name: str
    color: str
    total: str
    percentage: float
    count: int


class MonthlyComparisonPoint(BaseModel):
    period: str  # YYYY-MM
    label: str
    income: str
    expense: str
    net: str


class SpendingTrendPoint(BaseModel):
    date: str  # YYYY-MM-DD
    amount: str


class DashboardResponse(BaseModel):
    year: int
    month: int
    currency_code: str
    total_monthly_income: str
    total_monthly_expenses: str
    available_balance: str
    monthly_net: str
    overall_budget: Optional[str]
    remaining_monthly_budget: Optional[str]
    budget_utilization_percent: Optional[float]
    budget_status: Optional[str]
    highest_spending_category: Optional[CategoryBreakdownItem]
    recent_transactions: list[TransactionOut]
    income_vs_expenses: list[MonthlyComparisonPoint]
    category_distribution: list[CategoryBreakdownItem]
    spending_trends: list[SpendingTrendPoint]
    budget_alerts: list[str]
