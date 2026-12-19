"""Pydantic shapes for an invoice.

Status vocabulary (see kuberai.metrics.store UNPAID_STATUSES): due | overdue |
paid | cancelled. "overdue" is never set by the client — it's derived from
due_date vs today, both at creation and on every list (see
invoices.service.refresh_overdue).
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, field_validator, model_validator

InvoiceStatus = Literal["due", "overdue", "paid", "cancelled"]


class Invoice(BaseModel):
    id: str
    client_id: str
    client_name: str
    invoice_number: str
    issue_date: date
    due_date: date
    category: str
    amount: float
    gst_amount: float | None
    tds_amount: float | None
    currency: str
    status: InvoiceStatus
    paid_date: date | None
    account: str | None
    notes: str | None
    created_at: datetime
    paid_amount: float  # linked payments
    outstanding: float
    linkable: float  # how much more money can be linked


class InvoiceIn(BaseModel):
    client_id: str
    invoice_number: str | None = None  # auto-generated (INV-0001, ...) if omitted
    issue_date: date
    due_date: date
    category: str = "Services"
    amount: float
    gst_amount: float | None = None
    tds_amount: float | None = None
    currency: str = "INR"
    notes: str | None = None

    @field_validator("amount")
    @classmethod
    def amount_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Amount must be positive")
        return v

    @model_validator(mode="after")
    def taxes_and_dates_make_sense(self) -> InvoiceIn:
        if self.gst_amount is not None and self.gst_amount > self.amount:
            raise ValueError("gst_amount cannot exceed amount")
        if self.tds_amount is not None and self.tds_amount > self.amount:
            raise ValueError("tds_amount cannot exceed amount")
        if self.due_date < self.issue_date:
            raise ValueError("due_date cannot be before issue_date")
        return self


class InvoiceStatusUpdate(BaseModel):
    # "due" re-opens a paid/cancelled invoice (e.g. to undo a mistaken mark-paid);
    # it is then immediately re-derived to "overdue" if its due_date has passed.
    status: Literal["paid", "cancelled", "due"]
    paid_date: date | None = None
    account: str | None = None


class InvoicePaymentIn(BaseModel):
    """A receipt recorded against this invoice. Creates a credit transaction and links it."""
    date: date
    amount: float
    account: str
    tds_amount: float | None = None
    reference: str | None = None
    notes: str | None = None

    @field_validator("amount")
    @classmethod
    def amount_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Payment amount must be positive")
        return v
