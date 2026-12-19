import pytest

from kuberai.bills.schema import BillIn, BillPaymentIn
from kuberai.transactions.schema import ManualTransactionIn


def _good(**kw):
    base = {"party_id": "00000000-0000-0000-0000-000000000001", "bill_number": "VEND-99",
            "issue_date": "2026-12-01", "due_date": "2026-12-15", "amount": 1000.0}
    return BillIn(**{**base, **kw})


def test_a_bill_needs_a_vendor_bill_number_amount_and_dates_in_order():
    bill = _good(gst_amount=180, itc_eligible=False)
    assert bill.itc_eligible is False and bill.gst_amount == 180
    with pytest.raises(ValueError, match="bill number"):
        _good(bill_number="   ")
    with pytest.raises(ValueError, match="positive"):
        _good(amount=0)
    with pytest.raises(ValueError, match="Due date"):
        _good(due_date="2026-11-30")
    with pytest.raises(ValueError, match="TDS"):
        _good(tds_amount=2000.0)


def test_itc_eligible_defaults_to_true_and_is_a_plain_bool():
    assert _good().itc_eligible is True


def test_bill_payment_requires_a_positive_amount_and_an_account():
    pay = BillPaymentIn(date="2026-12-01", amount=500, account="HDFC", tds_amount=50)
    assert pay.amount == 500 and pay.account == "HDFC" and pay.tds_amount == 50
    with pytest.raises(ValueError, match="positive"):
        BillPaymentIn(date="2026-12-01", amount=0, account="HDFC")


def test_manual_transaction_rejects_linking_to_both_an_invoice_and_a_bill():
    with pytest.raises(ValueError, match="invoice or a bill"):
        ManualTransactionIn(
            date="2026-12-01", direction="credit", amount=100, account="HDFC",
            invoice_id="i-1", bill_id="b-1",
        )
