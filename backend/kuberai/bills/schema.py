from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, field_validator, model_validator

BillStatus = Literal["due", "overdue", "paid", "cancelled"]


class Bill(BaseModel):
    id: str
    party_id: str
    party_name: str  # the vendor's name
    bill_number: str  # vendor's own bill number
    issue_date: date
    due_date: date
    category: str
    amount: float
    gst_amount: float | None
    tds_amount: float | None
    itc_eligible: bool
    currency: str
    status: BillStatus
    paid_date: date | None
    account: str | None  # the account we paid out of, when marked paid
    notes: str | None
    created_at: datetime
    paid_amount: float
    outstanding: float
    linkable: float


class BillIn(BaseModel):
    party_id: str
    bill_number: str  # vendor's own bill number — required
    issue_date: date
    due_date: date
    category: str = "Services"
    amount: float
    gst_amount: float | None = None
    tds_amount: float | None = None
    itc_eligible: bool = True
    currency: str = "INR"
    notes: str | None = None

    @field_validator("bill_number")
    @classmethod
    def bill_number_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Vendor bill number is required")
        return v[:64]

    @field_validator("amount")
    @classmethod
    def amount_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Amount must be positive")
        return v

    @model_validator(mode="after")
    def dates_in_order(self) -> BillIn:
        if self.due_date < self.issue_date:
            raise ValueError("Due date cannot be before the issue date")
        return self

    @model_validator(mode="after")
    def tds_within_amount(self) -> BillIn:
        if self.tds_amount is not None and self.tds_amount > self.amount:
            raise ValueError("TDS cannot exceed the bill amount")
        return self


class BillStatusUpdate(BaseModel):
    status: BillStatus
    paid_date: date | None = None
    account: str | None = None


class BillPaymentIn(BaseModel):
    """A payment recorded against this bill. Creates a debit transaction and links it."""
    date: date
    amount: float
    account: str  # which of your accounts the money went out of
    tds_amount: float | None = None  # TDS withheld on this instalment
    reference: str | None = None
    notes: str | None = None

    @field_validator("amount")
    @classmethod
    def amount_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Payment amount must be positive")
        return v


class Installment(BaseModel):
    """One payment linked to an invoice or bill."""
    transaction_id: str
    allocation_amount: float  # the part of that payment that was allocated to this document
    date: date
    direction: Literal["credit", "debit"]
    full_amount: float  # the payment's total (may exceed the allocation if it was split)
    tds_amount: float | None  # TDS withheld on the transaction, if any
    account: str
    reference: str | None
    notes: str | None
