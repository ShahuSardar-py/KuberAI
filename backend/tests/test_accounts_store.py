from kuberai.accounts.schema import UNASSIGNED
from kuberai.accounts.store import account_names_in, compute_balances


def test_account_names_in_buckets_missing_account_as_unassigned():
    rows = [{"account": "HDFC Current"}, {"account": None}, {"account": "ICICI Savings"}]
    assert account_names_in(rows) == {"HDFC Current", "ICICI Savings", UNASSIGNED}


def test_balance_is_opening_plus_credits_minus_debits():
    movement = {"HDFC Current": 700.0, "ICICI Savings": 500.0}  # credits minus debits
    opening = {"HDFC Current": 2000.0, "ICICI Savings": 0.0}
    balances = compute_balances(movement, opening)
    assert balances == {"HDFC Current": 2700.0, "ICICI Savings": 500.0}


def test_opening_balance_kept_when_no_records():
    assert compute_balances({}, {"HDFC Current": 5000.0}) == {"HDFC Current": 5000.0}


def test_net_debits_reduce_the_balance():
    assert compute_balances({UNASSIGNED: -400.0}, {UNASSIGNED: 1000.0}) == {UNASSIGNED: 600.0}


def test_blank_account_name_is_rejected():
    import asyncio

    from kuberai.accounts.service import create_account

    try:
        asyncio.run(create_account(None, "   ", "inr", 0.0, None))
    except ValueError as exc:
        assert str(exc) == "Account name must not be empty"
    else:
        raise AssertionError("expected ValueError")
