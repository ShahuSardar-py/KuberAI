from kuberai.transactions.service import _row_hash
from kuberai.transactions.settlement import linkable, outstanding


def line(**kw) -> dict:
    return {"date": "2026-12-01", "notes": "UPI", "reference": "", "balance": "", "party": "", **kw}


def test_identical_lines_are_told_apart_by_occurrence_and_stay_stable():
    from decimal import Decimal

    a = _row_hash("HDFC", Decimal(-50), line(), 1)
    b = _row_hash("HDFC", Decimal(-50), line(), 2)
    assert a != b
    assert a == _row_hash("hdfc", Decimal(-50), line(), 1)  # case of the account name is not a difference


def test_same_line_in_two_accounts_is_not_a_duplicate():
    from decimal import Decimal

    assert _row_hash("HDFC", Decimal(-50), line(), 1) != _row_hash("ICICI", Decimal(-50), line(), 1)


def test_tds_counts_towards_settlement():
    assert linkable("due", 100000, 10000, 90000) == 0
    assert outstanding("due", 100000, 10000, 40000) == 50000
    assert outstanding("due", 100000, 10000, 0) == 100000
    assert outstanding("paid", 100000, None, 0) == 0
