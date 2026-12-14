"""Read-only SQL access to the ledger for the ledger agent.

`guard.py` validates model-written SQL; `query.py` runs it under a Postgres role
that can only SELECT from `records`.
"""
