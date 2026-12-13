from kuberai.accounts.schema import UNASSIGNED
from kuberai.accounts.store import account_names_in, compute_balances


def row(**kw) -> dict:
    base = {"id": "r1", "type": "invoice", "amount": 100.0, "account": None}
    base.update(kw)
    return base


def test_account_names_in_buckets_missing_account_as_unassigned():
    rows = [row(account="HDFC Current"), row(account=None), row(account="ICICI Savings")]
    assert account_names_in(rows) == {"HDFC Current", "ICICI Savings", UNASSIGNED}


def test_compute_balances_adds_opening_balance_and_movement():
    paid_rows = [
        row(id="1", type="invoice", amount=1000, account="HDFC Current"),
        row(id="2", type="bill", amount=300, account="HDFC Current"),
        row(id="3", type="invoice", amount=500, account="ICICI Savings"),
    ]
    opening = {"HDFC Current": 2000.0, "ICICI Savings": 0.0}
    balances = compute_balances(paid_rows, opening)
    assert balances["HDFC Current"] == 2700.0  # 2000 + 1000 - 300
    assert balances["ICICI Savings"] == 500.0


def test_compute_balances_keeps_opening_balance_when_no_movement():
    balances = compute_balances([], {"HDFC Current": 5000.0})
    assert balances["HDFC Current"] == 5000.0


def test_compute_balances_buckets_unassigned():
    paid_rows = [row(id="1", type="invoice", amount=1000, account=None)]
    opening = {UNASSIGNED: 0.0}
    balances = compute_balances(paid_rows, opening)
    assert balances[UNASSIGNED] == 1000.0


def test_compute_balances_ignores_expense_as_outflow_too():
    paid_rows = [row(id="1", type="expense", amount=400, account="HDFC Current")]
    balances = compute_balances(paid_rows, {"HDFC Current": 1000.0})
    assert balances["HDFC Current"] == 600.0


def test_account_names_in_strips_whitespace_only_names_elsewhere():
    # Guard for the service-level validation path (create_account rejects a
    # blank/whitespace name before ever touching the DB); covered here since
    # the project has no DB-backed test fixture yet.
    import asyncio

    from kuberai.accounts.service import create_account

    with_error = None
    try:
        asyncio.run(create_account(None, "   ", "inr", 0.0, None))
    except ValueError as exc:
        with_error = str(exc)
    assert with_error == "Account name must not be empty"
