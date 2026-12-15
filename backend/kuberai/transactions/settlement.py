"""How much of an invoice is settled. Pure. TDS withheld counts as settled."""

from __future__ import annotations


def net_due(amount: float, tds: float | None) -> float:
    return round(amount - (tds or 0), 2)


def linkable(status: str, amount: float, tds: float | None, paid: float) -> float:
    """How much more money can be linked to this invoice."""
    return 0.0 if status == "cancelled" else max(round(net_due(amount, tds) - paid, 2), 0.0)


def outstanding(status: str, amount: float, tds: float | None, paid: float) -> float:
    """What the client still owes. With no linked payments it is the invoice amount."""
    if status in ("paid", "cancelled"):
        return 0.0
    return linkable(status, amount, tds, paid) if paid else amount
