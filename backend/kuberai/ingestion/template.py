"""Downloadable KuberAI-format templates: header row + a couple of example rows."""

from __future__ import annotations

import csv
import io

from openpyxl import Workbook
from openpyxl.styles import Font

from kuberai.ingestion.schema import TEMPLATE_FIELDS

EXAMPLES = [
    {
        "date": "2026-12-01", "direction": "credit", "amount": "118000", "party": "Acme Retail",
        "category": "Consulting", "account": "HDFC Current", "reference": "INV-1042",
        "notes": "Invoice payment", "gst_amount": "18000", "tds_amount": "0", "currency": "INR",
    },
    {
        "date": "2026-12-03", "direction": "debit", "amount": "65000", "party": "AWS",
        "category": "Cloud", "account": "HDFC Current", "reference": "BILL-7781",
        "notes": "Monthly hosting", "gst_amount": "9915", "tds_amount": "0", "currency": "INR",
    },
]


def header_row() -> list[str]:
    return [f.name for f in TEMPLATE_FIELDS]


def generate_csv() -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=header_row())
    w.writeheader()
    w.writerows(EXAMPLES)
    return buf.getvalue().encode("utf-8-sig")  # BOM so Excel opens UTF-8 cleanly


def generate_xlsx() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "KuberAI Records"
    headers = header_row()
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for row in EXAMPLES:
        ws.append([row[h] for h in headers])
    for col in ws.columns:
        width = max(len(str(c.value)) if c.value is not None else 0 for c in col) + 2
        ws.column_dimensions[col[0].column_letter].width = max(10, min(width, 28))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
