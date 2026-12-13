from kuberai.ingestion.mapping import heuristic_mapping
from kuberai.ingestion.parser import parse_upload
from kuberai.ingestion.schema import RecordIn
from kuberai.ingestion.template import generate_csv, generate_xlsx, header_row
from kuberai.ingestion.validate import transform_row, transform_rows


def test_template_csv_roundtrips_through_parser():
    headers, rows = parse_upload("t.csv", generate_csv())
    assert headers == header_row()
    assert len(rows) == 2


def test_template_xlsx_roundtrips_through_parser():
    headers, rows = parse_upload("t.xlsx", generate_xlsx())
    assert headers == header_row()
    assert len(rows) == 2


def test_heuristic_mapping_matches_common_aliases():
    headers = ["Txn Date", "Customer/Vendor", "Invoice Amount", "Invoice No", "Record Type"]
    m = heuristic_mapping(headers)
    assert m["date"] == "Txn Date"
    assert m["party"] == "Customer/Vendor"
    assert m["amount"] == "Invoice Amount"
    assert m["reference"] == "Invoice No"
    assert m["type"] == "Record Type"


def test_transform_row_success():
    mapping = {"date": "D", "type": "T", "party": "P", "category": "C", "amount": "A"}
    raw = {"D": "01/12/2026", "T": "Invoice", "P": "Acme", "C": "Consulting", "A": "₹1,18,000"}
    r = transform_row(0, raw, mapping)
    assert r.ok, r.errors
    assert r.data["date"] == "2026-12-01"
    assert r.data["type"] == "invoice"
    assert r.data["amount"] == "118000"


def test_transform_row_missing_required_field():
    mapping = {"date": "D", "type": "T"}  # party, category, amount unmapped
    raw = {"D": "2026-12-01", "T": "bill"}
    r = transform_row(0, raw, mapping)
    assert not r.ok
    assert set(r.errors) == {"party", "category", "amount"}


def test_transform_row_bad_enum_and_amount():
    mapping = {"date": "D", "type": "T", "party": "P", "category": "C", "amount": "A"}
    raw = {"D": "2026-12-01", "T": "refund", "P": "Acme", "C": "x", "A": "not-a-number"}
    r = transform_row(0, raw, mapping)
    assert not r.ok
    assert "type" in r.errors
    assert "amount" in r.errors


def test_gst_cannot_exceed_amount():
    mapping = {"date": "D", "type": "T", "party": "P", "category": "C", "amount": "A", "gst_amount": "G"}
    raw = {"D": "2026-12-01", "T": "invoice", "P": "Acme", "C": "x", "A": "100", "G": "500"}
    r = transform_row(0, raw, mapping)
    assert not r.ok
    assert "gst_amount" in r.errors or "_" in r.errors


def test_transform_rows_mixed_batch():
    mapping = {"date": "D", "type": "T", "party": "P", "category": "C", "amount": "A"}
    rows = [
        {"D": "2026-12-01", "T": "invoice", "P": "Acme", "C": "x", "A": "100"},
        {"D": "", "T": "invoice", "P": "Acme", "C": "x", "A": "100"},
    ]
    results = transform_rows(rows, mapping)
    assert results[0].ok and not results[1].ok


def test_record_in_rejects_negative_amount():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        RecordIn(date="2026-12-01", type="invoice", party="Acme", category="x", amount="-5")


def test_to_db_row_converts_json_strings_to_native_types():
    from datetime import date
    from decimal import Decimal

    from kuberai.ingestion.service import _to_db_row

    row = {
        "date": "2026-12-01", "due_date": None, "paid_date": "",
        "amount": "118000", "gst_amount": "18000", "tds_amount": None,
        "party": "Acme",
    }
    out = _to_db_row(row)
    assert out["date"] == date(2026, 12, 1)
    assert out["due_date"] is None
    assert out["paid_date"] is None
    assert out["amount"] == Decimal(118000)
    assert out["gst_amount"] == Decimal(18000)
    assert out["tds_amount"] is None
    assert out["party"] == "Acme"


def test_override_fixes_missing_required_field():
    mapping = {"type": "T", "party": "P", "category": "C", "amount": "A"}  # no date column at all
    raw = {"T": "invoice", "P": "Acme", "C": "x", "A": "100"}
    r = transform_row(0, raw, mapping, overrides={"date": "2026-12-01"})
    assert r.ok, r.errors
    assert r.data["date"] == "2026-12-01"


def test_override_fixes_bad_amount_without_losing_other_fields():
    mapping = {"date": "D", "type": "T", "party": "P", "category": "C", "amount": "A"}
    raw = {"D": "2026-12-01", "T": "invoice", "P": "Acme", "C": "x", "A": "not-a-number"}
    r = transform_row(0, raw, mapping, overrides={"amount": "100"})
    assert r.ok, r.errors
    assert r.data["amount"] == "100"
    assert r.data["party"] == "Acme"


def test_override_takes_priority_over_mapped_cell():
    mapping = {"date": "D", "type": "T", "party": "P", "category": "C", "amount": "A"}
    raw = {"D": "2026-12-01", "T": "invoice", "P": "Acme", "C": "x", "A": "100"}
    r = transform_row(0, raw, mapping, overrides={"amount": "999"})
    assert r.ok
    assert r.data["amount"] == "999"


def test_transform_rows_applies_per_row_overrides():
    mapping = {"date": "D", "type": "T", "party": "P", "category": "C", "amount": "A"}
    rows = [
        {"D": "", "T": "invoice", "P": "Acme", "C": "x", "A": "100"},
        {"D": "2026-12-01", "T": "invoice", "P": "Acme", "C": "x", "A": "100"},
    ]
    results = transform_rows(rows, mapping, overrides={0: {"date": "2026-12-05"}})
    assert results[0].ok and results[0].data["date"] == "2026-12-05"
    assert results[1].ok


def test_iso_date_not_misread_as_dayfirst():
    """Regression: dayfirst=True must not swap day/month on an unambiguous ISO date."""
    mapping = {"date": "D", "type": "T", "party": "P", "category": "C", "amount": "A"}
    raw = {"D": "2026-12-05", "T": "invoice", "P": "Acme", "C": "x", "A": "100"}
    r = transform_row(0, raw, mapping)
    assert r.ok, r.errors
    assert r.data["date"] == "2026-12-05"


def test_ddmmyyyy_still_parsed_dayfirst():
    mapping = {"date": "D", "type": "T", "party": "P", "category": "C", "amount": "A"}
    raw = {"D": "05/12/2026", "T": "invoice", "P": "Acme", "C": "x", "A": "100"}
    r = transform_row(0, raw, mapping)
    assert r.ok, r.errors
    assert r.data["date"] == "2026-12-05"
