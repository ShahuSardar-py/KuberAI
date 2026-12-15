"""Invoices: always billed to an existing client. They feed receivables; money
received against one is a credit in the records list, linked by an allocation.

    schema.py    Pydantic shapes for an invoice
    queries.py   DB fetch/insert/update for the `invoices` table
    service.py   create/status-transition orchestration
"""
