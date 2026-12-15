"""Financial-year arithmetic. A year always starts on the 1st of `start_month`."""

from __future__ import annotations

from datetime import date, timedelta


def financial_year(today: date, start_month: int) -> tuple[str, date, date]:
    """(label, first day, last day) of the financial year containing `today`.
    April start: 15 Dec 2026 -> ("FY 2026-27", 2026-04-01, 2027-03-31).
    January start: the calendar year, labelled "FY 2026"."""
    start_year = today.year if today.month >= start_month else today.year - 1
    start = date(start_year, start_month, 1)
    end = date(start_year + 1, start_month, 1) - timedelta(days=1)
    label = f"FY {start_year}" if start_month == 1 else f"FY {start_year}-{(start_year + 1) % 100:02d}"
    return label, start, end
