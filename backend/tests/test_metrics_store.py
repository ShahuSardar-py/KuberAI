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
    base = {
        "id": "r1", "date": "2026-12-01", "type": "invoice", "party": "Acme",
        "category": "Consulting", "amount": 100.0, "status": None,
        "due_date": None, "paid_date": None,
    }
    base.update(kw)
    return base


def test_prev_month_wraps_year():
    assert prev_month("2026-01") == "2025-12"
    assert prev_month("2026-12") == "2026-11"


def test_month_range_is_ascending_and_inclusive():
    assert month_range("2026-03", 3) == ["2026-01", "2026-02", "2026-03"]


def test_kpis_cash_position_comes_from_the_passed_in_value():
    """cash_position is sourced from the accounts table (passed in), not
    derived from rows here — see kuberai.accounts."""
    rows = [
        row(id="1", type="invoice", amount=1000, status="paid", paid_date="2026-12-01"),
        row(id="3", type="invoice", amount=500, status="due"),  # unpaid: still counts toward receivables
    ]
    result = compute_kpis(rows, "2026-12", cash_position=8500.0)
    assert result.value["cash_position"] == 8500.0
    assert result.value["receivables_outstanding"] == 500
    assert set(result.record_ids) == {"1", "3"}


def test_kpis_runway_is_none_when_not_burning():
    rows = [row(id="1", type="invoice", amount=1000, status="paid", paid_date="2026-12-01")]
    result = compute_kpis(rows, "2026-12", cash_position=1000.0)
    assert result.value["runway_months"] is None  # net inflow this month, not burning


def test_kpis_runway_divides_cash_by_burn():
    rows = [
        row(id="1", type="invoice", amount=10000, status="paid", paid_date="2026-11-01"),
        row(id="2", type="bill", amount=2000, status="paid", paid_date="2026-12-01"),
    ]
    result = compute_kpis(rows, "2026-12", cash_position=8000.0)
    assert result.value["cash_position"] == 8000
    assert result.value["burn_this_month"] == 2000
    assert result.value["runway_months"] == 4.0


def test_cashflow_trend_buckets_by_month_and_zero_fills_gaps():
    rows = [
        row(id="1", date="2026-10-15", type="invoice", amount=500),
        row(id="2", date="2026-12-01", type="bill", amount=200),
    ]
    result = compute_cashflow_trend(rows, "2026-12", months=3)
    months = {m["month"]: m for m in result.value["months"]}
    assert list(months) == ["2026-10", "2026-11", "2026-12"]
    assert months["2026-10"]["inflow"] == 500
    assert months["2026-11"]["inflow"] == 0 and months["2026-11"]["outflow"] == 0
    assert months["2026-12"]["outflow"] == 200
    assert result.record_ids == ["1", "2"]


def test_spend_by_category_shares_and_new_flag():
    rows = [
        row(id="1", date="2026-12-01", type="bill", category="Cloud", amount=300),
        row(id="2", date="2026-12-02", type="bill", category="Rent", amount=100),
        row(id="3", date="2026-11-01", type="bill", category="Rent", amount=90),  # last month, same category
    ]
    result = compute_spend_by_category(rows, "2026-12")
    cats = {c["name"]: c for c in result.value["categories"]}
    assert cats["Cloud"]["amount"] == 300
    assert cats["Cloud"]["share_pct"] == 75.0
    assert cats["Cloud"]["is_new"] is True   # didn't appear as spend last month
    assert cats["Rent"]["is_new"] is False   # did appear last month


def test_spend_by_category_ignores_invoices():
    rows = [row(id="1", date="2026-12-01", type="invoice", category="Consulting", amount=1000)]
    result = compute_spend_by_category(rows, "2026-12")
    assert result.value["categories"] == []


def test_receivables_aging_computes_age_and_sorts_by_due_date():
    rows = [
        row(id="1", type="invoice", status="overdue", due_date="2026-11-01", party="Late Co"),
        row(id="2", type="invoice", status="due", due_date="2026-12-20", party="Soon Co"),
        row(id="3", type="invoice", status="paid", due_date="2026-11-01", party="Paid Co"),  # excluded
    ]
    result = compute_receivables_aging(rows, date(2026, 12, 13))
    parties = [r["party"] for r in result.value["rows"]]
    assert parties == ["Late Co", "Soon Co"]
    assert result.value["rows"][0]["age_days"] == 42
    assert result.value["rows"][1]["age_days"] == -7  # not yet due


def test_category_trend_sums_matching_category_per_month_and_zero_fills():
    rows = [
        row(id="1", date="2026-10-15", type="bill", category="Cloud Hosting", amount=500),
        row(id="2", date="2026-11-01", type="expense", category="Cloud Hosting", amount=700),
        row(id="3", date="2026-11-05", type="bill", category="Cloud Hosting", amount=300),
        row(id="4", date="2026-11-05", type="bill", category="Rent", amount=9999),  # different category
        row(id="5", date="2026-11-05", type="invoice", category="Cloud Hosting", amount=9999),  # not outflow
    ]
    result = compute_category_trend(rows, "Cloud Hosting", "2026-12", months=3)
    months = {m["month"]: m["amount"] for m in result.value["months"]}
    assert months == {"2026-10": 500.0, "2026-11": 1000.0, "2026-12": 0.0}
    assert result.value["category"] == "Cloud Hosting"


def test_all_input_hashes_fit_the_db_column_width():
    # metric_snapshots.input_hash is String(64) — every compute_* function must
    # return a single sha256 hexdigest (64 chars), never concatenated digests.
    # Regression: compute_kpis and compute_spend_by_category both used to
    # concatenate two digests (128 chars), which asyncpg rejected at insert time.
    rows = [
        row(id="1", date="2026-12-01", type="invoice", category="Consulting", amount=1000, status="paid", paid_date="2026-12-01"),
        row(id="2", date="2026-12-02", type="bill", category="Cloud Hosting", amount=400, status="paid", paid_date="2026-12-02"),
    ]
    assert len(compute_kpis(rows, "2026-12", cash_position=5000.0).input_hash) == 64
    assert len(compute_spend_by_category(rows, "2026-12").input_hash) == 64
    assert len(compute_cashflow_trend(rows, "2026-12").input_hash) == 64
    assert len(compute_category_trend(rows, "Cloud Hosting", "2026-12").input_hash) == 64
    assert len(compute_receivables_aging(rows, date(2026, 12, 13)).input_hash) == 64
