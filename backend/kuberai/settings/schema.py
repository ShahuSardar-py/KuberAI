from __future__ import annotations

from datetime import date

from pydantic import BaseModel, field_validator

CURRENCIES = ("INR", "USD", "EUR", "GBP", "AED", "SGD", "AUD", "CAD")


class Settings(BaseModel):
    business_name: str
    base_currency: str
    gstin: str | None
    fy_start_month: int
    # derived from fy_start_month and today; read-only
    financial_year: str
    financial_year_start: date
    financial_year_end: date


class SettingsIn(BaseModel):
    business_name: str | None = None
    base_currency: str | None = None
    gstin: str | None = None  # pass "" to clear
    fy_start_month: int | None = None  # 1 = January ... 12 = December

    @field_validator("fy_start_month")
    @classmethod
    def _month(cls, v: int | None) -> int | None:
        if v is not None and not 1 <= v <= 12:
            raise ValueError("Financial year start month must be between 1 and 12")
        return v

    @field_validator("base_currency")
    @classmethod
    def _known_currency(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip().upper()
        if v not in CURRENCIES:
            raise ValueError(f"Currency must be one of {', '.join(CURRENCIES)}")
        return v

    @field_validator("business_name")
    @classmethod
    def _not_blank(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        if not v:
            raise ValueError("Business name must not be empty")
        return v[:128]

    @field_validator("gstin")
    @classmethod
    def _clean_gstin(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip().upper()
        if not v:
            return ""  # sentinel: clear
        # A GSTIN is 15 chars: 2 state + 10 PAN + 1 entity + 1 'Z' + 1 check.
        import re
        if not re.fullmatch(r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[0-9A-Z]{1}Z[0-9A-Z]{1}", v):
            raise ValueError("GSTIN must be 15 characters in the standard format")
        return v
