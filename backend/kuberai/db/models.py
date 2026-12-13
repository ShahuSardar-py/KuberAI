"""SQLAlchemy Core table definitions for KuberAI's own data.

Core (not the ORM) is used deliberately: ingestion writes are plain bulk
inserts of dicts, so there is no need for mapped classes yet.
"""

from __future__ import annotations

import uuid

from sqlalchemy import (
    DECIMAL,
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID

metadata = MetaData()

records = Table(
    "records",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    # --- ingestion schema fields (see kuberai.ingestion.schema) ---
    Column("date", Date, nullable=False),
    Column("type", String(16), nullable=False),  # invoice | bill | expense
    Column("party", String(255), nullable=False),
    Column("category", String(128), nullable=False),
    Column("amount", DECIMAL(14, 2), nullable=False),  # positive, total incl. tax
    Column("gst_amount", DECIMAL(14, 2), nullable=True),
    Column("tds_amount", DECIMAL(14, 2), nullable=True),
    Column("currency", String(8), nullable=False, server_default="INR"),
    Column("status", String(16), nullable=True),  # paid | due | overdue | pending
    Column("due_date", Date, nullable=True),
    Column("paid_date", Date, nullable=True),
    Column("account", String(128), nullable=True),
    Column("reference", String(128), nullable=True),
    Column("notes", Text, nullable=True),
    # --- provenance ---
    Column("source", String(32), nullable=False, server_default="csv_upload"),
    Column("raw", JSON, nullable=True),  # the original uploaded row, for audit
)


# ---------------------------------------------------------------------------
# Metric store: metric_snapshots is the cache in front of kuberai.metrics.store's
# deterministic SQL-aggregation functions. tenant_id/workspace_id exist for a
# multi-tenant future; there's no auth system yet, so every snapshot today is
# written under the literal string "default".
# ---------------------------------------------------------------------------

metric_snapshots = Table(
    "metric_snapshots",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
    Column("tenant_id", String(64), nullable=False, server_default="default"),
    Column("workspace_id", String(64), nullable=False, server_default="default"),
    Column("metric_key", String(64), nullable=False),  # e.g. "kpis", "cashflow_trend"
    Column("period", String(32), nullable=False),  # e.g. "2026-12", "asof:2026-12-13"
    Column("value", JSON, nullable=False),  # the metric's Pydantic payload, dumped
    Column("script_version", String(16), nullable=False),  # bump to force recompute
    Column("input_hash", String(64), nullable=False),  # fingerprint of source rows (lineage/audit)
    Column("computed_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("is_stale", Boolean, nullable=False, server_default="false"),
    UniqueConstraint("tenant_id", "workspace_id", "metric_key", "period", name="uq_metric_snapshot_scope"),
)

# Lineage: which source rows fed a given snapshot (for future "why is this
# number X" drill-down). Optional in the sense that nothing reads it yet.
metric_snapshot_sources = Table(
    "metric_snapshot_sources",
    metadata,
    Column("snapshot_id", UUID(as_uuid=True), ForeignKey("metric_snapshots.id", ondelete="CASCADE"), primary_key=True),
    Column("record_id", UUID(as_uuid=True), ForeignKey("records.id", ondelete="CASCADE"), primary_key=True),
)


# ---------------------------------------------------------------------------
# Accounts: the real source of truth for "cash position". `records.account` is
# free text; a row here is auto-created the first time a name appears during
# ingestion (see kuberai.accounts.service). `opening_balance` is the one piece
# of truth KuberAI can't derive from transactions alone — it starts at 0 and
# is meant to be corrected once via PATCH /api/accounts/{id} to match a real
# bank balance. `current_balance` is maintained, not hand-edited: it is
# recomputed (opening_balance + paid inflow - paid outflow for that account)
# every time relevant data changes, the same pattern as metric_snapshots.
# ---------------------------------------------------------------------------

accounts = Table(
    "accounts",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
    Column("tenant_id", String(64), nullable=False, server_default="default"),
    Column("workspace_id", String(64), nullable=False, server_default="default"),
    Column("name", String(128), nullable=False),  # e.g. "HDFC Current", or "Unassigned"
    Column("currency", String(8), nullable=False, server_default="INR"),
    Column("opening_balance", DECIMAL(14, 2), nullable=False, server_default="0"),
    Column("opening_balance_date", Date, nullable=True),
    Column("current_balance", DECIMAL(14, 2), nullable=False, server_default="0"),
    Column("balance_updated_at", DateTime(timezone=True), nullable=True),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    UniqueConstraint("tenant_id", "workspace_id", "name", name="uq_account_scope_name"),
)


# ---------------------------------------------------------------------------
# Clients & invoices: an invoice always belongs to a client (FK, ondelete
# RESTRICT — a client with invoices can't be deleted), enforcing "invoice
# can't exist without client" at the database level, not just in the API.
# Each invoice mirrors itself into `records` (type="invoice") via record_id,
# so it is picked up by the existing metric store exactly like a CSV row.
# ---------------------------------------------------------------------------

clients = Table(
    "clients",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
    Column("tenant_id", String(64), nullable=False, server_default="default"),
    Column("workspace_id", String(64), nullable=False, server_default="default"),
    Column("name", String(255), nullable=False),
    Column("email", String(255), nullable=True),
    Column("phone", String(32), nullable=True),
    Column("gstin", String(32), nullable=True),
    Column("billing_address", Text, nullable=True),
    Column("notes", Text, nullable=True),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
)

invoices = Table(
    "invoices",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
    Column("tenant_id", String(64), nullable=False, server_default="default"),
    Column("workspace_id", String(64), nullable=False, server_default="default"),
    Column("client_id", UUID(as_uuid=True), ForeignKey("clients.id", ondelete="RESTRICT"), nullable=False),
    Column("record_id", UUID(as_uuid=True), ForeignKey("records.id", ondelete="SET NULL"), nullable=True),
    Column("invoice_number", String(64), nullable=False),
    Column("issue_date", Date, nullable=False),
    Column("due_date", Date, nullable=False),
    Column("category", String(128), nullable=False, server_default="Services"),
    Column("amount", DECIMAL(14, 2), nullable=False),
    Column("gst_amount", DECIMAL(14, 2), nullable=True),
    Column("tds_amount", DECIMAL(14, 2), nullable=True),
    Column("currency", String(8), nullable=False, server_default="INR"),
    Column("status", String(16), nullable=False, server_default="due"),  # due | overdue | paid | cancelled
    Column("paid_date", Date, nullable=True),
    Column("account", String(128), nullable=True),
    Column("notes", Text, nullable=True),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    UniqueConstraint("tenant_id", "workspace_id", "invoice_number", name="uq_invoice_scope_number"),
)


# ---------------------------------------------------------------------------
# Dashboard widgets: the fixed panels (KPIs, cashflow, spend, receivables) are
# just React components — nothing here describes them. This table holds only
# the ones an agent proposes at runtime (see kuberai.dashboard), e.g. a trend
# chart for a spend category that just appeared. `id` is a deterministic
# string (not a UUID) so proposing the same widget twice is a no-op insert,
# not a duplicate row. `is_active=False` is a dismiss, not a delete — kept so
# the same widget isn't silently re-proposed the next time its trigger fires.
# ---------------------------------------------------------------------------

dashboard_widgets = Table(
    "dashboard_widgets",
    metadata,
    Column("id", String(160), primary_key=True),
    Column("tenant_id", String(64), nullable=False, server_default="default"),
    Column("workspace_id", String(64), nullable=False, server_default="default"),
    Column("kind", String(16), nullable=False),  # chart | kpi | table | feed
    Column("title", String(255), nullable=False),
    Column("chart_type", String(16), nullable=True),
    Column("source", String(64), nullable=False),  # named data query, e.g. "category_spend_trend"
    Column("params", JSON, nullable=False, server_default="{}"),
    Column("reason", Text, nullable=True),
    Column("is_active", Boolean, nullable=False, server_default="true"),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
)
