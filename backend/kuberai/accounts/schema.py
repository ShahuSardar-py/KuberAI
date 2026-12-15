"""Pydantic shapes for an account."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, field_validator

UNASSIGNED = "Unassigned"  # bucket for records with no account

AccountKind = Literal["current", "savings", "credit_card", "cash", "other"]


class Account(BaseModel):
    id: str
    name: str
    currency: str
    kind: AccountKind
    bank_name: str | None
    account_last4: str | None
    archived: bool
    opening_balance: float
    opening_balance_date: date | None
    current_balance: float
    balance_updated_at: datetime | None


class SetOpeningBalance(BaseModel):
    opening_balance: float
    opening_balance_date: date | None = None


class CreateAccount(BaseModel):
    name: str
    currency: str = "INR"
    kind: AccountKind = "other"
    bank_name: str | None = None
    account_last4: str | None = None
    opening_balance: float = 0.0
    opening_balance_date: date | None = None

    @field_validator("account_last4")
    @classmethod
    def _four_digits(cls, v: str | None) -> str | None:
        if v is None or v == "":
            return None
        v = v.strip()
        if not (len(v) == 4 and v.isdigit()):
            raise ValueError("Last 4 digits must be exactly 4 digits")
        return v


class UpdateAccount(BaseModel):
    """Everything is optional; omitted fields are left alone. Pass bank_name/last4 as empty to clear."""
    name: str | None = None
    kind: AccountKind | None = None
    bank_name: str | None = None
    account_last4: str | None = None
    currency: str | None = None

    @field_validator("account_last4")
    @classmethod
    def _four_digits(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        if v == "":
            return ""  # clear
        if not (len(v) == 4 and v.isdigit()):
            raise ValueError("Last 4 digits must be exactly 4 digits")
        return v

    @field_validator("name")
    @classmethod
    def _not_blank(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        if not v:
            raise ValueError("Account name must not be empty")
        return v[:128]
