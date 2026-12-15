from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class ManualTransactionIn(BaseModel):
    date: date
    direction: Literal["credit", "debit"]
    amount: float = Field(gt=0)
    account: str = Field(min_length=1, max_length=128)
    description: str = ""  # stored as the record's notes
    party: str | None = None
    category: str | None = None
    reference: str | None = None
    invoice_id: str | None = None


class LinkIn(BaseModel):
    invoice_id: str


class Transaction(BaseModel):
    id: str
    date: date
    amount: float  # signed
    account: str
    party: str | None
    notes: str | None
    category: str | None
    reference: str | None
    gst_amount: float | None
    tds_amount: float | None
    origin: Literal["statement", "manual"]
    invoices: list[str]  # linked invoice numbers
    unlinked: float  # part of the amount not tied to any document
