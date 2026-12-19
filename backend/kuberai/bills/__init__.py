"""Vendor invoices (bills): what we owe.

Mirror of `invoices` for money-out. Marking paid creates a debit linked to the bill;
settlement follows from those links. `itc_eligible` marks GST paid that can be claimed
back against output GST (not yet used by any metric).
"""
