"""Transform raw uploaded rows (via a column mapping) into validated KuberAI records."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import InvalidOperation

from dateutil import parser as dateparser
from pydantic import ValidationError

from kuberai.ingestion.mapping import Mapping
from kuberai.ingestion.schema import FIELDS_BY_NAME, RecordIn, parse_decimal


@dataclass
class RowResult:
    index: int
    raw: dict[str, str]
    data: dict | None = None          # JSON-safe transformed values, present even with errors
    errors: dict[str, str] = field(default_factory=dict)  # schema field -> message
    ok: bool = False


def _parse_date(raw: str) -> date:
    return dateparser.parse(raw, dayfirst=True).date()


def transform_row(index: int, raw: dict[str, str], mapping: Mapping) -> RowResult:
    values: dict[str, object] = {}
    errors: dict[str, str] = {}

    for field_name, spec in FIELDS_BY_NAME.items():
        header = mapping.get(field_name)
        cell = raw.get(header, "") if header else ""
        cell = (cell or "").strip()

        if not cell:
            if spec.required:
                errors[field_name] = "required"
            # else: leave the key unset so RecordIn applies its own default/None
            continue

        try:
            if spec.kind == "date":
                values[field_name] = _parse_date(cell).isoformat()
            elif spec.kind == "amount":
                values[field_name] = str(parse_decimal(cell))
            elif spec.kind == "enum":
                norm = cell.strip().lower()
                if norm not in spec.enum_values:
                    errors[field_name] = f"must be one of {', '.join(spec.enum_values)}"
                else:
                    values[field_name] = norm
            else:
                values[field_name] = cell
        except (ValueError, InvalidOperation, OverflowError):
            kind_hint = "a date" if spec.kind == "date" else "a number" if spec.kind == "amount" else "text"
            errors[field_name] = f"could not read as {kind_hint}: {cell!r}"

    result = RowResult(index=index, raw=raw, data=values, errors=errors)
    if errors:
        return result

    try:
        record = RecordIn.model_validate(values)
    except ValidationError as e:
        for err in e.errors():
            fname = str(err["loc"][0]) if err["loc"] else "_"
            errors[fname] = err["msg"]
        result.errors = errors
        return result

    result.data = {k: (str(v) if v is not None else None) for k, v in record.model_dump(mode="json").items()}
    result.ok = True
    return result


def transform_rows(rows: list[dict[str, str]], mapping: Mapping) -> list[RowResult]:
    return [transform_row(i, row, mapping) for i, row in enumerate(rows)]
