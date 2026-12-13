from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from kuberai.invoices.schema import InvoiceIn, InvoiceStatusUpdate
from kuberai.invoices.service import _dec, _derived_status


def base(**kw) -> dict:
    d = {
        "client_id": "c1", "issue_date": date(2026, 12, 1), "due_date": date(2026, 12, 31),
        "amount": 1000.0,
    }
    d.update(kw)
    return d


def test_amount_must_be_positive():
    with pytest.raises(ValidationError):
        InvoiceIn(**base(amount=0))


def test_gst_amount_cannot_exceed_amount():
    with pytest.raises(ValidationError):
        InvoiceIn(**base(amount=100, gst_amount=200))


def test_tds_amount_cannot_exceed_amount():
    with pytest.raises(ValidationError):
        InvoiceIn(**base(amount=100, tds_amount=200))


def test_due_date_cannot_be_before_issue_date():
    with pytest.raises(ValidationError):
        InvoiceIn(**base(issue_date=date(2026, 12, 31), due_date=date(2026, 12, 1)))


def test_valid_invoice_defaults_category_and_currency():
    inv = InvoiceIn(**base())
    assert inv.category == "Services"
    assert inv.currency == "INR"
    assert inv.invoice_number is None


def test_status_update_rejects_overdue_as_a_client_choice():
    # "overdue" is derived (see _derived_status), never set directly by a client.
    with pytest.raises(ValidationError):
        InvoiceStatusUpdate(status="overdue")


def test_derived_status_due_vs_overdue():
    today = date(2026, 12, 13)
    assert _derived_status("2026-12-31", today) == "due"
    assert _derived_status("2026-12-01", today) == "overdue"
    assert _derived_status("2026-12-13", today) == "due"  # due today is not yet overdue


def test_dec_converts_float_and_passes_through_none():
    assert _dec(100.5) == Decimal("100.5")
    assert _dec(None) is None
