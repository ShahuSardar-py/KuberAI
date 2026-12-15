"""Pure balance computation: no DB here, so it's unit-testable with plain dicts."""

from __future__ import annotations

from kuberai.accounts.schema import UNASSIGNED


def account_names_in(rows: list[dict]) -> set[str]:
    """Every distinct account name a batch of rows touches, including the
    Unassigned bucket when a row has none."""
    return {r.get("account") or UNASSIGNED for r in rows}


def compute_balances(movement: dict[str, float], opening_balances: dict[str, float]) -> dict[str, float]:
    """`movement`: account name -> credits minus debits. `opening_balances`: name
    -> its opening balance, i.e. the balance before the first record. Returns
    name -> current balance for every account named there, including accounts
    with no records yet."""
    return {name: round(opening + movement.get(name, 0.0), 2) for name, opening in opening_balances.items()}
