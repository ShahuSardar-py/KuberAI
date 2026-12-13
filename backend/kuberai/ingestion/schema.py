"""The KuberAI record schema: one canonical shape every upload is mapped onto."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, field_validator, model_validator

RecordType = Literal["invoice", "bill", "expense"]
RecordStatus = Literal["paid", "due", "overdue", "pending"]


@dataclass(frozen=True)
class FieldSpec:
    name: str
    label: str
    required: bool
    kind: Literal["date", "text", "enum", "amount"]
    aliases: tuple[str, ...] = field(default_factory=tuple)
    enum_values: tuple[str, ...] = field(default_factory=tuple)
    example: str = ""


# Order here is the column order in the template and the preview table.
FIELDS: list[FieldSpec] = [
    FieldSpec("date", "Date", True, "date",
              ("date", "txn date", "transaction date", "invoice date", "bill date", "entry date"),
              example="2026-12-01"),
    FieldSpec("type", "Type", True, "enum",
              ("type", "txn type", "transaction type", "record type", "entry type"),
              ("invoice", "bill", "expense"), example="invoice"),
    FieldSpec("party", "Party", True, "text",
              ("party", "customer", "vendor", "client", "payee", "customer/vendor", "supplier"),
              example="Acme Retail"),
    FieldSpec("category", "Category", True, "text",
              ("category", "spend category", "expense category", "head", "account head"),
              example="SaaS tools"),
    FieldSpec("amount", "Amount", True, "amount",
              ("amount", "total", "total amount", "invoice amount", "value", "gross amount"),
              example="118000"),
    FieldSpec("gst_amount", "GST amount", False, "amount",
              ("gst", "gst amount", "tax", "gst value", "igst", "cgst+sgst"),
              example="18000"),
    FieldSpec("tds_amount", "TDS amount", False, "amount",
              ("tds", "tds amount", "tax withheld", "tds deducted"),
              example="0"),
    FieldSpec("currency", "Currency", False, "text", ("currency", "ccy"), example="INR"),
    FieldSpec("status", "Status", False, "enum",
              ("status", "payment status"), ("paid", "due", "overdue", "pending"), example="due"),
    FieldSpec("due_date", "Due date", False, "date",
              ("due date", "payment due", "due"), example="2026-12-20"),
    FieldSpec("paid_date", "Paid date", False, "date",
              ("paid date", "payment date", "date paid"), example=""),
    FieldSpec("account", "Account", False, "text",
              ("account", "bank account", "account name"), example="HDFC Current"),
    FieldSpec("reference", "Reference", False, "text",
              ("reference", "invoice no", "invoice number", "bill no", "ref", "ref no"),
              example="INV-1042"),
    FieldSpec("notes", "Notes", False, "text", ("notes", "remarks", "description", "memo"), example=""),
]
FIELDS_BY_NAME = {f.name: f for f in FIELDS}
REQUIRED_FIELDS = [f.name for f in FIELDS if f.required]


class RecordIn(BaseModel):
    date: date
    type: RecordType
    party: str
    category: str
    amount: Decimal
    gst_amount: Decimal | None = None
    tds_amount: Decimal | None = None
    currency: str = "INR"
    status: RecordStatus | None = None
    due_date: date | None = None
    paid_date: date | None = None
    account: str | None = None
    reference: str | None = None
    notes: str | None = None

    @field_validator("party", "category")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("must not be empty")
        return v

    @field_validator("amount")
    @classmethod
    def _amount_positive(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("must be a positive number")
        return v

    @field_validator("currency")
    @classmethod
    def _currency_default(cls, v: str | None) -> str:
        v = (v or "INR").strip().upper()
        return v or "INR"

    @model_validator(mode="after")
    def _tax_within_amount(self) -> RecordIn:
        for f, label in [(self.gst_amount, "gst_amount"), (self.tds_amount, "tds_amount")]:
            if f is not None:
                if f < 0:
                    raise ValueError(f"{label} must not be negative")
                if f > self.amount:
                    raise ValueError(f"{label} cannot exceed amount")
        return self


def parse_decimal(raw: str) -> Decimal:
    """Parse a money string, tolerant of currency symbols, commas and Indian grouping."""
    cleaned = raw.strip().replace("₹", "").replace(",", "").replace("INR", "").strip()
    if cleaned in ("", "-"):
        raise InvalidOperation("empty")
    neg = cleaned.startswith("(") and cleaned.endswith(")")
    if neg:
        cleaned = cleaned[1:-1]
    v = Decimal(cleaned)
    return -v if neg else v
