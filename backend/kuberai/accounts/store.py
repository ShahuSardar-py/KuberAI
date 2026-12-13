"""Pure balance computation: no DB here, so it's unit-testable with plain dicts."""

from __future__ import annotations

from collections import defaultdict

from kuberai.accounts.schema import UNASSIGNED

OUTFLOW_TYPES = {"bill", "expense"}


def account_names_in(rows: list[dict]) -> set[str]:
    """Every distinct account name a batch of ingested rows touches, including
    the Unassigned bucket when a row has none."""
    return {r.get("account") or UNASSIGNED for r in rows}


def compute_balances(paid_rows: list[dict], opening_balances: dict[str, float]) -> dict[str, float]:
    """`opening_balances`: account name -> its opening_balance. Returns name ->
    new current_balance for every account named there (0-movement accounts
    included, so an account with no paid rows still gets its opening balance)."""
    movement: dict[str, float] = defaultdict(float)
    for r in paid_rows:
        name = r.get("account") or UNASSIGNED
        if r["type"] == "invoice":
            movement[name] += r["amount"]
        elif r["type"] in OUTFLOW_TYPES:
            movement[name] -= r["amount"]

    return {name: opening + movement.get(name, 0.0) for name, opening in opening_balances.items()}
