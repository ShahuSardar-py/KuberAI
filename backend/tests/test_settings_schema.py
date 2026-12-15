import pytest

from kuberai.settings.schema import SettingsIn


def test_business_name_is_trimmed_and_rejected_when_empty():
    assert SettingsIn(business_name="  Kuber Ventures  ").business_name == "Kuber Ventures"
    with pytest.raises(ValueError, match="empty"):
        SettingsIn(business_name="   ")


def test_only_known_currencies_are_accepted_and_the_code_is_uppercased():
    assert SettingsIn(base_currency="usd").base_currency == "USD"
    with pytest.raises(ValueError, match="must be one of"):
        SettingsIn(base_currency="XYZ")


def test_gstin_must_match_the_15_char_format_and_an_empty_string_clears_it():
    good = "27AAPFU0939F1ZV"
    assert SettingsIn(gstin=good).gstin == good
    assert SettingsIn(gstin="").gstin == ""  # sentinel: clear
    with pytest.raises(ValueError, match="15 characters"):
        SettingsIn(gstin="AAAA")


def test_fields_are_independent_and_optional():
    body = SettingsIn()
    assert body.business_name is None and body.base_currency is None and body.gstin is None


def test_last4_rules_live_on_the_account_schema():
    from kuberai.accounts.schema import CreateAccount, UpdateAccount

    assert CreateAccount(name="HDFC", account_last4="0123").account_last4 == "0123"
    assert CreateAccount(name="HDFC", account_last4="").account_last4 is None
    with pytest.raises(ValueError, match="4 digits"):
        CreateAccount(name="HDFC", account_last4="12ab")
    with pytest.raises(ValueError, match="4 digits"):
        UpdateAccount(account_last4="123")
    assert UpdateAccount(account_last4="").account_last4 == ""  # clear sentinel
    with pytest.raises(ValueError, match="empty"):
        UpdateAccount(name="  ")


def test_financial_year_for_an_april_start():
    from datetime import date

    from kuberai.settings.fiscal import financial_year

    assert financial_year(date(2026, 12, 15), 4) == ("FY 2026-27", date(2026, 4, 1), date(2027, 3, 31))
    assert financial_year(date(2027, 3, 31), 4) == ("FY 2026-27", date(2026, 4, 1), date(2027, 3, 31))
    assert financial_year(date(2027, 4, 1), 4) == ("FY 2027-28", date(2027, 4, 1), date(2028, 3, 31))
    assert financial_year(date(2026, 1, 10), 4) == ("FY 2025-26", date(2025, 4, 1), date(2026, 3, 31))


def test_financial_year_for_a_calendar_year_and_a_century_rollover():
    from datetime import date

    from kuberai.settings.fiscal import financial_year

    assert financial_year(date(2026, 6, 1), 1) == ("FY 2026", date(2026, 1, 1), date(2026, 12, 31))
    assert financial_year(date(2099, 5, 1), 4)[0] == "FY 2099-00"
    assert financial_year(date(2026, 12, 15), 12) == ("FY 2026-27", date(2026, 12, 1), date(2027, 11, 30))


def test_fy_start_month_must_be_a_real_month():
    with pytest.raises(ValueError, match="between 1 and 12"):
        SettingsIn(fy_start_month=0)
    with pytest.raises(ValueError, match="between 1 and 12"):
        SettingsIn(fy_start_month=13)
    assert SettingsIn(fy_start_month=4).fy_start_month == 4
