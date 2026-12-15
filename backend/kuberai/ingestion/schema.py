"""The KuberAI record format: one row per movement of money, credit or debit.

Rows add up to the account balance: balance = opening balance + credits - debits.
Money can arrive in three shapes and all are accepted: a direction column plus a
positive amount (the KuberAI template), one signed amount (+ in, - out), or a
bank's separate debit and credit columns.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Literal


@dataclass(frozen=True)
class FieldSpec:
    name: str
    label: str
    required: bool
    kind: Literal["date", "text", "enum", "amount"]
    aliases: tuple[str, ...] = field(default_factory=tuple)
    enum_values: tuple[str, ...] = field(default_factory=tuple)
    example: str = ""
    in_template: bool = True  # False: bank-export columns we accept but don't ask you to fill


# Order here is the column order in the template and the preview table.
FIELDS: list[FieldSpec] = [
    FieldSpec("date", "Date", True, "date",
              ("date", "txn date", "transaction date", "value date", "posting date", "entry date"),
              example="2026-12-01"),
    FieldSpec("direction", "Credit / Debit", False, "enum",
              ("direction", "credit debit", "dr cr", "cr dr", "type", "txn type", "transaction type"),
              ("credit", "debit"), example="credit"),
    FieldSpec("amount", "Amount", False, "amount",
              ("amount", "transaction amount", "total", "value", "txn amount"), example="118000"),
    FieldSpec("debit", "Debit (money out)", False, "amount",
              ("debit", "withdrawal", "withdrawals", "withdrawal amt", "debit amount", "paid out"),
              example="", in_template=False),
    FieldSpec("credit", "Credit (money in)", False, "amount",
              ("credit", "deposit", "deposits", "deposit amt", "credit amount", "paid in"),
              example="", in_template=False),
    FieldSpec("party", "Party", False, "text",
              ("party", "client", "customer", "vendor", "payee", "payer", "supplier", "counterparty",
               "name"),
              example="Acme Retail"),
    FieldSpec("category", "Category", False, "text",
              ("category", "spend category", "expense category", "head", "account head"),
              example="Consulting"),
    FieldSpec("account", "Account", False, "text",
              ("account", "bank account", "account name"), example="HDFC Current"),
    FieldSpec("reference", "Reference", False, "text",
              ("reference", "ref", "ref no", "chq ref no", "cheque no", "utr", "invoice no",
               "invoice number"),
              example="INV-1042"),
    FieldSpec("notes", "Notes", False, "text",
              ("notes", "narration", "description", "particulars", "remarks", "memo",
               "transaction remarks", "details"),
              example="Invoice payment"),
    FieldSpec("gst_amount", "GST amount", False, "amount",
              ("gst", "gst amount", "tax", "gst value", "igst", "cgst+sgst"), example="18000"),
    FieldSpec("tds_amount", "TDS amount", False, "amount",
              ("tds", "tds amount", "tax withheld", "tds deducted"), example="0"),
    FieldSpec("currency", "Currency", False, "text", ("currency", "ccy"), example="INR"),
    FieldSpec("balance", "Running balance", False, "amount",
              ("balance", "closing balance", "running balance", "available balance"),
              example="", in_template=False),
]
FIELDS_BY_NAME = {f.name: f for f in FIELDS}
REQUIRED_FIELDS = [f.name for f in FIELDS if f.required]
TEMPLATE_FIELDS = [f for f in FIELDS if f.in_template]

CREDIT_WORDS = {"credit", "cr", "c", "in", "deposit", "received", "inflow", "money in"}
DEBIT_WORDS = {"debit", "dr", "d", "out", "withdrawal", "paid", "outflow", "money out"}


def parse_direction(cell: str) -> str | None:
    word = cell.strip().lower()
    if word in CREDIT_WORDS:
        return "credit"
    if word in DEBIT_WORDS:
        return "debit"
    return None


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
