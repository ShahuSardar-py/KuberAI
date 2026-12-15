import pytest

from kuberai.ingestion.mapping import heuristic_mapping
from kuberai.ingestion.parser import parse_upload
from kuberai.ingestion.template import generate_csv, generate_xlsx, header_row
from kuberai.ingestion.validate import transform_row, transform_rows

KUBERAI = {"date": "D", "direction": "T", "amount": "A", "party": "P", "category": "C"}


def kuberai_row(**kw) -> dict:
    base = {"D": "2026-12-01", "T": "credit", "A": "100", "P": "Acme", "C": "Consulting"}
    base.update(kw)
    return base


def test_template_csv_roundtrips_through_parser():
    headers, rows = parse_upload("t.csv", generate_csv())
    assert headers == header_row()
    assert headers[:4] == ["date", "direction", "amount", "party"]
    assert len(rows) == 2


def test_template_xlsx_roundtrips_through_parser():
    headers, rows = parse_upload("t.xlsx", generate_xlsx())
    assert headers == header_row()
    assert len(rows) == 2


def test_template_rows_pass_the_transform():
    headers, rows = parse_upload("t.csv", generate_csv())
    assert all(r.ok for r in transform_rows(rows, {h: h for h in headers}))


def test_maps_the_kuberai_columns():
    m = heuristic_mapping(["Date", "Credit/Debit", "Amount", "Party", "Category", "Account"])
    assert m["date"] == "Date" and m["direction"] == "Credit/Debit" and m["party"] == "Party"


def test_maps_a_typical_indian_bank_export():
    headers = ["Txn Date", "Narration", "Chq/Ref No", "Withdrawal Amt", "Deposit Amt", "Closing Balance"]
    m = heuristic_mapping(headers)
    assert m == {"date": "Txn Date", "notes": "Narration", "debit": "Withdrawal Amt",
                 "credit": "Deposit Amt", "reference": "Chq/Ref No", "balance": "Closing Balance"}


def test_direction_column_with_positive_amount():
    credit = transform_row(0, kuberai_row(A="₹1,18,000", D="01/12/2026"), KUBERAI)
    debit = transform_row(0, kuberai_row(T="DR"), KUBERAI)
    assert credit.ok, credit.errors
    assert (credit.data["direction"], credit.data["amount"], credit.data["date"]) == ("credit", "118000", "2026-12-01")
    assert (debit.data["direction"], debit.data["amount"]) == ("debit", "100")


def test_separate_debit_and_credit_columns():
    m = {"date": "D", "debit": "W", "credit": "R"}
    out = transform_row(0, {"D": "2026-12-01", "W": "1,500.50", "R": ""}, m)
    inn = transform_row(0, {"D": "2026-12-01", "W": "", "R": "700"}, m)
    both = transform_row(0, {"D": "2026-12-01", "W": "5", "R": "7"}, m)
    assert (out.data["direction"], out.data["amount"]) == ("debit", "1500.50")
    assert (inn.data["direction"], inn.data["amount"]) == ("credit", "700")
    assert "amount" in both.errors


def test_single_signed_amount_without_a_direction_column():
    m = {"date": "D", "amount": "A"}
    neg = transform_row(0, {"D": "2026-12-01", "A": "-250"}, m)
    pos = transform_row(0, {"D": "2026-12-01", "A": "250"}, m)
    assert (neg.data["direction"], neg.data["amount"]) == ("debit", "250")
    assert pos.data["direction"] == "credit"


def test_a_mapped_direction_column_must_be_filled_and_understood():
    blank = transform_row(0, kuberai_row(T=""), KUBERAI)
    odd = transform_row(0, kuberai_row(T="refund"), KUBERAI)
    assert "direction" in blank.errors and "direction" in odd.errors


def test_party_and_category_are_optional():
    r = transform_row(0, kuberai_row(P="", C=""), KUBERAI)
    assert r.ok, r.errors
    assert r.data["party"] is None and r.data["category"] is None


def test_missing_date_and_amount_are_reported():
    r = transform_row(0, {"D": "", "A": ""}, {"date": "D", "amount": "A"})
    assert not r.ok and set(r.errors) == {"date", "amount"}


def test_unreadable_amount():
    r = transform_row(0, kuberai_row(A="not-a-number"), KUBERAI)
    assert "amount" in r.errors


def test_tax_cannot_exceed_amount():
    m = {**KUBERAI, "gst_amount": "G"}
    r = transform_row(0, kuberai_row(G="500"), m)
    assert "gst_amount" in r.errors


def test_override_fixes_missing_date_without_losing_other_fields():
    r = transform_row(0, kuberai_row(D=""), KUBERAI, overrides={"date": "2026-12-01"})
    assert r.ok, r.errors
    assert r.data["date"] == "2026-12-01" and r.data["party"] == "Acme"


def test_override_takes_priority_over_the_mapped_cell():
    r = transform_row(0, kuberai_row(), KUBERAI, overrides={"amount": "999", "direction": "debit"})
    assert (r.data["amount"], r.data["direction"]) == ("999", "debit")


def test_transform_rows_applies_per_row_overrides():
    rows = [kuberai_row(D=""), kuberai_row()]
    results = transform_rows(rows, KUBERAI, overrides={0: {"date": "2026-12-05"}})
    assert results[0].ok and results[0].data["date"] == "2026-12-05"
    assert results[1].ok


def test_iso_date_not_misread_as_dayfirst():
    """Regression: dayfirst=True must not swap day/month on an unambiguous ISO date."""
    assert transform_row(0, kuberai_row(D="2026-12-05"), KUBERAI).data["date"] == "2026-12-05"


def test_ddmmyyyy_still_parsed_dayfirst():
    assert transform_row(0, kuberai_row(D="05/12/2026"), KUBERAI).data["date"] == "2026-12-05"


@pytest.mark.parametrize("word,expected", [("Cr", "credit"), ("deposit", "credit"), ("D", "debit"),
                                           ("Withdrawal", "debit")])
def test_direction_synonyms(word, expected):
    assert transform_row(0, kuberai_row(T=word), KUBERAI).data["direction"] == expected
