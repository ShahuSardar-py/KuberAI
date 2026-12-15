"""Transform raw uploaded rows (via a column mapping) into validated KuberAI records."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

from dateutil import parser as dateparser

from kuberai.ingestion.mapping import Mapping
from kuberai.ingestion.schema import parse_decimal, parse_direction


@dataclass
class RowResult:
    index: int
    raw: dict[str, str]
    data: dict | None = None          # JSON-safe transformed values, present even with errors
    errors: dict[str, str] = field(default_factory=dict)  # schema field -> message
    ok: bool = False


def _parse_date(raw: str) -> date:
    # ISO (YYYY-MM-DD) first and exact: dayfirst=True otherwise misreads it (it
    # swapped day/month on an unambiguous ISO string in testing). Anything else
    # (DD/MM/YYYY, "1 Dec 2026", ...) goes through dateutil with dayfirst=True,
    # which is what Indian-format uploads need.
    try:
        return date.fromisoformat(raw)
    except ValueError:
        pass
    return dateparser.parse(raw, dayfirst=True, yearfirst=True).date()


def _number(cell: str) -> Decimal | None:
    return None if cell.strip() in ("", "-") else parse_decimal(cell)


def transform_row(
    index: int,
    raw: dict[str, str],
    mapping: Mapping,
    overrides: dict[str, str] | None = None,
) -> RowResult:
    """`overrides` (field name -> user-typed value) take priority over the mapped
    cell — this is how the preview table lets someone fix a missing/bad value
    by hand instead of having the whole row silently skipped."""
    overrides = overrides or {}
    errors: dict[str, str] = {}

    def cell(name: str) -> str:
        if name in overrides:
            return (overrides[name] or "").strip()
        header = mapping.get(name)
        return (raw.get(header, "") or "").strip() if header else ""

    data: dict[str, str | None] = {}
    for name in ("party", "category", "account", "reference", "notes"):
        data[name] = cell(name) or None
    data["currency"] = (cell("currency") or "INR").upper()

    try:
        data["date"] = _parse_date(cell("date")).isoformat() if cell("date") else None
        if data["date"] is None:
            errors["date"] = "required"
    except (ValueError, OverflowError):
        errors["date"] = f"could not read as a date: {cell('date')!r}"

    def money(name: str) -> Decimal | None:
        try:
            return _number(cell(name))
        except (ValueError, InvalidOperation, OverflowError):
            errors[name] = f"could not read as a number: {cell(name)!r}"
            return None

    debit, credit, amount, balance = money("debit"), money("credit"), money("amount"), money("balance")
    direction_cell = cell("direction")
    direction: str | None = None
    value: Decimal | None = None

    if errors.keys() & {"debit", "credit", "amount"}:
        pass  # already reported
    elif debit and credit:
        errors["amount"] = "both debit and credit are filled"
    elif debit or credit:
        direction, value = ("debit", debit) if debit else ("credit", credit)
    elif amount:
        if direction_cell:
            direction = parse_direction(direction_cell)
            if direction is None:
                errors["direction"] = "must be credit or debit"
        elif "direction" in mapping or "direction" in overrides:
            errors["direction"] = "required: credit or debit"
        else:
            direction = "debit" if amount < 0 else "credit"  # a single signed column
        value = amount
    else:
        errors["amount"] = "required"

    if value is not None:
        value = abs(value)
        data["amount"] = str(value)
    data["direction"] = direction

    for name in ("gst_amount", "tds_amount"):
        v = money(name)
        if v is None:
            data[name] = None
        elif v < 0 or (value is not None and v > value):
            errors[name] = "must be between 0 and the amount"
        else:
            data[name] = str(v)
    data["balance"] = str(balance) if balance is not None else None

    result = RowResult(index=index, raw=raw, data=data, errors=errors)
    result.ok = not errors
    return result


def transform_rows(
    rows: list[dict[str, str]],
    mapping: Mapping,
    overrides: dict[int, dict[str, str]] | None = None,
) -> list[RowResult]:
    overrides = overrides or {}
    return [transform_row(i, row, mapping, overrides.get(i)) for i, row in enumerate(rows)]
