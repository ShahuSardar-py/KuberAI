"""Invoices: always billed to an existing client, mirrored into `records` so
they feed the metric store (receivables aging, revenue, and — once paid —
cash position) the same way an ingested CSV row does.

    schema.py    Pydantic shapes for an invoice
    queries.py   DB fetch/insert/update for the `invoices` table
    service.py   create/status-transition orchestration, mirrors to `records`
"""
