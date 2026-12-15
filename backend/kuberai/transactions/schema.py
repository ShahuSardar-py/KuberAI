from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ManualTransactionIn(BaseModel):
    date: date
    direction: Literal["credit", "debit"]
    amount: float = Field(gt=0)
    account: str = Field(min_length=1, max_length=128)
    description: str = ""  # stored as the record's notes
    party: str | None = None
    category: str | None = None
    reference: str | None = None
    gst_amount: float | None = Field(default=None, ge=0)
    tds_amount: float | None = Field(default=None, ge=0)
    invoice_id: str | None = None


    @model_validator(mode="after")
    def _tax_within_amount(self):
        for label, v in (("GST", self.gst_amount), ("TDS", self.tds_amount)):
            if v is not None and v > self.amount:
                raise ValueError(f"{label} cannot exceed the amount")
        return self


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
