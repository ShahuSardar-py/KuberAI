from datetime import date

from kuberai.metrics.store import (
    compute_cashflow_trend,
    compute_category_trend,
    compute_kpis,
    compute_receivables_aging,
    compute_spend_by_category,
    month_range,
    prev_month,
)


def row(**kw) -> dict:
    """A record: money in (credit) or out (debit), amount always positive."""
    base = {
        "id": "r1", "date": "2026-12-01", "direction": "credit", "party": "Acme",
        "category": "Consulting", "amount": 100.0, "is_transfer": False,
    }
    base.update(kw)
    return base


def inv(**kw) -> dict:
    """An invoice row as the receivables metrics see it."""
    base = {"id": "i1", "party": "Acme", "status": "due", "amount": 100.0, "due_date": None}
    base.update(kw)
    return base


def test_prev_month_wraps_year():
    assert prev_month("2026-01") == "2025-12"
    assert prev_month("2026-12") == "2026-11"


def test_month_range_is_ascending_and_inclusive():
    assert month_range("2026-03", 3) == ["2026-01", "2026-02", "2026-03"]


def test_kpis_cash_position_comes_from_the_passed_in_value():
    """cash_position is the sum of account balances (passed in), not derived here."""
    rows = [row(id="1", direction="credit", amount=1000)]
    invoices = [inv(id="i1", status="due", amount=500), inv(id="i2", status="paid", amount=900)]
    result = compute_kpis(rows, invoices, "2026-12", cash_position=8500.0)
    assert result.value["cash_position"] == 8500.0
    assert result.value["receivables_outstanding"] == 500  # only unpaid invoices
    assert result.record_ids == ["1"]


def test_kpis_receivables_use_what_is_still_owed_on_part_paid_invoices():
    invoices = [inv(status="due", amount=1000, outstanding=400)]
    assert compute_kpis([], invoices, "2026-12", 0.0).value["receivables_outstanding"] == 400


def test_kpis_revenue_is_money_received_in_the_month():
    rows = [
        row(id="1", date="2026-12-03", direction="credit", amount=700),
        row(id="2", date="2026-11-03", direction="credit", amount=300),
        row(id="3", date="2026-12-04", direction="debit", amount=50),
    ]
    value = compute_kpis(rows, [], "2026-12", 0.0).value
    assert (value["revenue_this_month"], value["revenue_last_month"]) == (700, 300)


def test_kpis_runway_is_none_when_not_burning():
    rows = [row(id="1", direction="credit", amount=1000)]
    result = compute_kpis(rows, [], "2026-12", cash_position=1000.0)
    assert result.value["runway_months"] is None  # net inflow this month, not burning


def test_kpis_runway_divides_cash_by_burn():
    rows = [
        row(id="1", date="2026-11-01", direction="credit", amount=10000),
        row(id="2", date="2026-12-01", direction="debit", amount=2000),
    ]
    result = compute_kpis(rows, [], "2026-12", cash_position=8000.0)
    assert result.value["burn_this_month"] == 2000
    assert result.value["runway_months"] == 4.0


def test_transfers_between_own_accounts_are_not_burn_or_revenue():
    rows = [row(id="1", direction="debit", amount=500, is_transfer=True),
            row(id="2", direction="credit", amount=500, is_transfer=True)]
    value = compute_kpis(rows, [], "2026-12", 1000.0).value
    assert value["burn_this_month"] == 0 and value["revenue_this_month"] == 0


def test_cashflow_trend_buckets_by_month_and_zero_fills_gaps():
    rows = [
        row(id="1", date="2026-10-15", direction="credit", amount=500),
        row(id="2", date="2026-12-01", direction="debit", amount=200),
    ]
    result = compute_cashflow_trend(rows, "2026-12", months=3)
    months = {m["month"]: m for m in result.value["months"]}
    assert list(months) == ["2026-10", "2026-11", "2026-12"]
    assert months["2026-10"]["inflow"] == 500
    assert months["2026-11"]["inflow"] == 0 and months["2026-11"]["outflow"] == 0
    assert months["2026-12"]["outflow"] == 200
    assert set(result.record_ids) == {"1", "2"}


def test_spend_by_category_shares_and_new_flag():
    rows = [
        row(id="1", date="2026-12-01", direction="debit", category="Cloud", amount=300),
        row(id="2", date="2026-12-02", direction="debit", category="Rent", amount=100),
        row(id="3", date="2026-11-01", direction="debit", category="Rent", amount=90),  # last month
    ]
    result = compute_spend_by_category(rows, "2026-12")
    cats = {c["name"]: c for c in result.value["categories"]}
    assert cats["Cloud"]["amount"] == 300
    assert cats["Cloud"]["share_pct"] == 75.0
    assert cats["Cloud"]["is_new"] is True   # no debits last month
    assert cats["Rent"]["is_new"] is False   # had debits last month


def test_spend_by_category_ignores_credits_and_buckets_blank_categories():
    rows = [row(id="1", direction="credit", amount=1000),
            row(id="2", direction="debit", category=None, amount=40)]
    cats = compute_spend_by_category(rows, "2026-12").value["categories"]
    assert [(c["name"], c["amount"]) for c in cats] == [("Uncategorised", 40)]


def test_receivables_aging_computes_age_and_sorts_by_due_date():
    invoices = [
        inv(id="1", status="overdue", due_date="2026-11-01", party="Late Co"),
        inv(id="2", status="due", due_date="2026-12-20", party="Soon Co"),
        inv(id="3", status="paid", due_date="2026-11-01", party="Paid Co"),  # excluded
    ]
    result = compute_receivables_aging(invoices, date(2026, 12, 13))
    parties = [r["party"] for r in result.value["rows"]]
    assert parties == ["Late Co", "Soon Co"]
    assert result.value["rows"][0]["age_days"] == 42
    assert result.value["rows"][1]["age_days"] == -7  # not yet due


def test_category_trend_sums_matching_category_per_month_and_zero_fills():
    rows = [
        row(id="1", date="2026-10-15", direction="debit", category="Cloud Hosting", amount=500),
        row(id="2", date="2026-11-01", direction="debit", category="Cloud Hosting", amount=700),
        row(id="3", date="2026-11-05", direction="debit", category="Cloud Hosting", amount=300),
        row(id="4", date="2026-11-05", direction="debit", category="Rent", amount=9999),  # other category
        row(id="5", date="2026-11-05", direction="credit", category="Cloud Hosting", amount=9999),  # money in
    ]
    result = compute_category_trend(rows, "Cloud Hosting", "2026-12", months=3)
    months = {m["month"]: m["amount"] for m in result.value["months"]}
    assert months == {"2026-10": 500.0, "2026-11": 1000.0, "2026-12": 0.0}
    assert result.value["category"] == "Cloud Hosting"


def test_all_input_hashes_fit_the_db_column_width():
    # metric_snapshots.input_hash is String(64) — every compute_* function must
    # return a single sha256 hexdigest (64 chars), never concatenated digests.
    rows = [
        row(id="1", date="2026-12-01", direction="credit", amount=1000),
        row(id="2", date="2026-12-02", direction="debit", category="Cloud Hosting", amount=400),
    ]
    invoices = [inv(id="i1", status="due", due_date="2026-12-20")]
    assert len(compute_kpis(rows, invoices, "2026-12", cash_position=5000.0).input_hash) == 64
    assert len(compute_spend_by_category(rows, "2026-12").input_hash) == 64
    assert len(compute_cashflow_trend(rows, "2026-12").input_hash) == 64
    assert len(compute_category_trend(rows, "Cloud Hosting", "2026-12").input_hash) == 64
    assert len(compute_receivables_aging(invoices, date(2026, 12, 13)).input_hash) == 64


def test_kpis_expenses_are_money_out_in_the_month_and_ignore_transfers():
    rows = [
        row(id="1", date="2026-12-03", direction="debit", amount=400),
        row(id="2", date="2026-11-03", direction="debit", amount=250),
        row(id="3", date="2026-12-04", direction="credit", amount=900),
        row(id="4", date="2026-12-05", direction="debit", amount=999, is_transfer=True),
    ]
    value = compute_kpis(rows, [], "2026-12", 0.0).value
    assert (value["expenses_this_month"], value["expenses_last_month"]) == (400, 250)


def test_kpis_financial_year_to_date_starts_on_the_given_day_and_stops_at_the_period():
    rows = [
        row(id="1", date="2026-03-31", direction="credit", amount=1000),  # last financial year
        row(id="2", date="2026-04-01", direction="credit", amount=200),  # first day of this one
        row(id="3", date="2026-12-10", direction="credit", amount=300),
        row(id="4", date="2026-09-10", direction="debit", amount=50),
        row(id="5", date="2027-01-05", direction="credit", amount=777),  # after the period month
    ]
    value = compute_kpis(rows, [], "2026-12", 0.0, fy_start="2026-04-01").value
    assert (value["fy_revenue"], value["fy_expenses"]) == (500, 50)


def test_kpis_financial_year_defaults_to_the_calendar_year():
    rows = [row(id="1", date="2025-12-31", amount=100), row(id="2", date="2026-01-01", amount=40)]
    assert compute_kpis(rows, [], "2026-12", 0.0).value["fy_revenue"] == 40


def test_kpis_gst_output_is_invoices_issued_this_month_and_input_is_money_out():
    invoices = [
        inv(id="a", issue_date="2026-12-02", gst_amount=180.0),
        inv(id="b", issue_date="2026-12-20", gst_amount=90.0, status="paid"),
        inv(id="c", issue_date="2026-12-21", gst_amount=500.0, status="cancelled"),  # never billed
        inv(id="d", issue_date="2026-11-30", gst_amount=700.0),  # another month
        inv(id="e", issue_date="2026-12-09", gst_amount=None),
    ]
    rows = [
        row(id="1", date="2026-12-05", direction="debit", amount=1180, gst_amount=180.0),
        row(id="2", date="2026-11-05", direction="debit", amount=590, gst_amount=90.0),
        row(id="3", date="2026-12-06", direction="credit", amount=1180, gst_amount=180.0),  # receipt, not output
    ]
    value = compute_kpis(rows, invoices, "2026-12", 0.0).value
    assert (value["gst_output"], value["gst_input"], value["gst_net_payable"]) == (270, 180, 90)


def test_kpis_gst_net_is_negative_when_input_exceeds_output():
    rows = [row(id="1", date="2026-12-05", direction="debit", amount=1180, gst_amount=180.0)]
    assert compute_kpis(rows, [], "2026-12", 0.0).value["gst_net_payable"] == -180


def test_kpis_hash_changes_when_the_financial_year_start_does():
    a = compute_kpis([], [], "2026-12", 0.0, fy_start="2026-04-01").input_hash
    assert a != compute_kpis([], [], "2026-12", 0.0, fy_start="2026-01-01").input_hash


def test_receivables_aging_totals_overdue_by_status_or_by_age():
    invoices = [
        inv(id="1", party="A", status="overdue", amount=1000, due_date="2026-12-01"),
        inv(id="2", party="B", status="due", amount=500, due_date="2026-12-05"),  # past due, status not refreshed yet
        inv(id="3", party="C", status="due", amount=300, due_date="2026-12-30"),  # not due yet
        inv(id="4", party="D", status="paid", amount=999, due_date="2026-11-01"),
    ]
    value = compute_receivables_aging(invoices, date(2026, 12, 13)).value
    assert (value["overdue_total"], value["overdue_count"]) == (1500, 2)


def test_receivables_aging_with_nothing_unpaid_has_no_overdue():
    value = compute_receivables_aging([], date(2026, 12, 13)).value
    assert (value["overdue_total"], value["overdue_count"]) == (0, 0)
