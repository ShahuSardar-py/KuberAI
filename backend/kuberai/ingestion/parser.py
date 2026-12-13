"""Read an uploaded CSV or XLSX into plain headers + string rows.

Everything comes back as strings (even numbers), so the same validation path
in `validate.py` handles both file types identically.
"""

from __future__ import annotations

import csv
import io

from openpyxl import load_workbook

MAX_ROWS = 5000  # guard against accidental multi-MB uploads in this first cut


class ParseError(ValueError):
    pass


def _cell_to_str(v: object) -> str:
    if v is None:
        return ""
    if hasattr(v, "isoformat"):  # datetime/date from openpyxl
        return v.isoformat()
    return str(v).strip()


def parse_upload(filename: str, content: bytes) -> tuple[list[str], list[dict[str, str]]]:
    """Return (headers, rows). Each row maps header -> raw string value."""
    name = filename.lower()
    if name.endswith(".csv"):
        return _parse_csv(content)
    if name.endswith(".xlsx"):
        return _parse_xlsx(content)
    raise ParseError(f"Unsupported file type: {filename}. Upload a .csv or .xlsx file.")


def _parse_csv(content: bytes) -> tuple[list[str], list[dict[str, str]]]:
    text = content.decode("utf-8-sig", errors="replace")
    reader = csv.reader(io.StringIO(text))
    try:
        headers = [h.strip() for h in next(reader)]
    except StopIteration as e:
        raise ParseError("The file is empty.") from e
    rows: list[dict[str, str]] = []
    for raw in reader:
        if not any(c.strip() for c in raw):
            continue  # skip blank lines
        row = {headers[i]: (raw[i].strip() if i < len(raw) else "") for i in range(len(headers))}
        rows.append(row)
        if len(rows) >= MAX_ROWS:
            break
    return headers, rows


def _parse_xlsx(content: bytes) -> tuple[list[str], list[dict[str, str]]]:
    wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    ws = wb.active
    it = ws.iter_rows(values_only=True)
    try:
        headers = [str(h).strip() if h is not None else "" for h in next(it)]
    except StopIteration as e:
        raise ParseError("The file is empty.") from e
    rows: list[dict[str, str]] = []
    for raw in it:
        if raw is None or not any(c is not None and str(c).strip() for c in raw):
            continue
        row = {headers[i]: _cell_to_str(raw[i]) if i < len(raw) else "" for i in range(len(headers))}
        rows.append(row)
        if len(rows) >= MAX_ROWS:
            break
    return headers, rows
