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
