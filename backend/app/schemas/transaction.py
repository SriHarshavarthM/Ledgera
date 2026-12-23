from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def quantize_money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class TransactionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    category_id: int = Field(gt=0)
    type: Literal["income", "expense"]
    transaction_date: date
    description: str = Field(default="", max_length=500)
    is_recurring: bool = False
    recurrence_interval: Optional[Literal["weekly", "biweekly", "monthly", "yearly"]] = None
    idempotency_key: Optional[str] = Field(default=None, min_length=8, max_length=64)

    @field_validator("title", "description")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("amount")
    @classmethod
    def _quantize(cls, value: Decimal) -> Decimal:
        q = quantize_money(value)
        if q <= 0:
            raise ValueError("Amount must be greater than zero.")
        return q

    @model_validator(mode="after")
    def _validate_recurrence(self) -> "TransactionCreate":
        if self.is_recurring and not self.recurrence_interval:
            self.recurrence_interval = "monthly"
        if not self.is_recurring:
            self.recurrence_interval = None
        return self


class TransactionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=1, max_length=120)
    amount: Optional[Decimal] = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    category_id: Optional[int] = Field(default=None, gt=0)
    type: Optional[Literal["income", "expense"]] = None
    transaction_date: Optional[date] = None
    description: Optional[str] = Field(default=None, max_length=500)
    is_recurring: Optional[bool] = None
    recurrence_interval: Optional[Literal["weekly", "biweekly", "monthly", "yearly"]] = None

    @field_validator("title", "description")
    @classmethod
    def _strip_text(cls, value: Optional[str]) -> Optional[str]:
        return value.strip() if value is not None else value

    @field_validator("amount")
    @classmethod
    def _quantize(cls, value: Optional[Decimal]) -> Optional[Decimal]:
        if value is None:
            return value
        q = quantize_money(value)
        if q <= 0:
            raise ValueError("Amount must be greater than zero.")
        return q


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    amount: str
    type: str
    category_id: int
    category_name: str
    category_color: str
    transaction_date: date
    description: str
    is_recurring: bool
    recurrence_interval: Optional[str]
    created_at: datetime
    updated_at: datetime


class TransactionListResponse(BaseModel):
    items: list[TransactionOut]
    total: int
    page: int
    page_size: int
    total_pages: int
