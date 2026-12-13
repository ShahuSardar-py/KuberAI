"""Accounts: the real source of truth for cash position.

    store.py     pure: paid rows + accounts in -> new current_balance per account
    queries.py   DB fetch/upsert for the `accounts` table
    service.py   orchestration: auto-provision accounts seen in ingestion,
                 recompute balances, and let a user correct an opening balance
"""
