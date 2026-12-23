from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.transaction import quantize_money


class BudgetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: Optional[int] = Field(default=None, gt=0)
    year: int = Field(ge=2000, le=2100)
    month: int = Field(ge=1, le=12)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    warning_threshold: Optional[int] = Field(default=None, ge=1, le=100)

    @field_validator("amount")
    @classmethod
    def _quantize(cls, value: Decimal) -> Decimal:
        q = quantize_money(value)
        if q <= 0:
            raise ValueError("Budget amount must be greater than zero.")
        return q


class BudgetUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: Optional[Decimal] = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    warning_threshold: Optional[int] = Field(default=None, ge=1, le=100)

    @field_validator("amount")
    @classmethod
    def _quantize(cls, value: Optional[Decimal]) -> Optional[Decimal]:
        if value is None:
            return value
        q = quantize_money(value)
        if q <= 0:
            raise ValueError("Budget amount must be greater than zero.")
        return q


class BudgetStatusOut(BaseModel):
    id: int
    category_id: Optional[int]
    category_name: str
    category_color: str
    year: int
    month: int
    amount: str
    spent: str
    remaining: str
    utilization_percent: float
    warning_threshold: int
    status: Literal["normal", "warning", "exceeded"]
    created_at: datetime
    updated_at: datetime


class BudgetSummaryResponse(BaseModel):
    year: int
    month: int
    overall_budget: Optional[BudgetStatusOut]
    category_budgets: list[BudgetStatusOut]
    total_allocated_categories: str
    total_spent_month: str
    alerts: list[str]
