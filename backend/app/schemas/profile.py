from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    currency_code: Optional[str] = Field(default=None, pattern=r"^[A-Z]{3}$")
    timezone: Optional[str] = Field(default=None, min_length=1, max_length=64)
    budget_warning_threshold: Optional[int] = Field(default=None, ge=1, le=100)

    @field_validator("full_name")
    @classmethod
    def _clean_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned
