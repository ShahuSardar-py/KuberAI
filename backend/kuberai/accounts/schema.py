"""Pydantic shape for an account."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel

UNASSIGNED = "Unassigned"  # bucket for records with no `account` set


class Account(BaseModel):
    id: str
    name: str
    currency: str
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
    opening_balance: float = 0.0
    opening_balance_date: date | None = None
