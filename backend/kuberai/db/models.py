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
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    SmallInteger,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID

metadata = MetaData()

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
    Column("transaction_id", UUID(as_uuid=True), ForeignKey("transactions.id", ondelete="CASCADE"),
           primary_key=True),
)


# ---------------------------------------------------------------------------
# Accounts: the real source of truth for "cash position". `transactions.account` is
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
    Column("is_primary", Boolean, nullable=False, server_default="false"),
    Column("kind", String(16), nullable=False, server_default="other"),  # current | savings | credit_card | cash | other
    Column("bank_name", String(128), nullable=True),
    Column("account_last4", String(4), nullable=True),
    Column("archived", Boolean, nullable=False, server_default="false"),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    UniqueConstraint("tenant_id", "workspace_id", "name", name="uq_account_scope_name"),
    CheckConstraint("kind IN ('current', 'savings', 'credit_card', 'cash', 'other')", name="ck_account_kind"),
)
Index(
    "uq_account_one_primary", accounts.c.tenant_id, accounts.c.workspace_id,
    unique=True, postgresql_where=accounts.c.is_primary,
)


# ---------------------------------------------------------------------------
# Clients & invoices: an invoice always belongs to a client (FK, ondelete
# RESTRICT — a client with invoices can't be deleted), enforcing "invoice
# can't exist without client" at the database level, not just in the API.
# Invoices are documents: what was billed. Money received against them lives in
# `transactions`, linked through `allocations`.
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
    Column("kind", String(8), nullable=False, server_default="customer"),  # customer | vendor | both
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
    Column("raw_row_id", UUID(as_uuid=True), ForeignKey("raw_rows.id"), nullable=True),  # if uploaded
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


# ---------------------------------------------------------------------------
# The ledger: documents (invoices above, bills here) say what was agreed,
# transactions say what money moved, allocations link the two. Paid / partial /
# open and every balance are derived from these, never typed. `transactions` is
# what the app calls "records": the one list of money in and out.
# ---------------------------------------------------------------------------


def _scope() -> list[Column]:
    return [
        Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        Column("tenant_id", String(64), nullable=False, server_default="default"),
        Column("workspace_id", String(64), nullable=False, server_default="default"),
    ]


def _created_at() -> Column:
    return Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False)


categories = Table(
    "categories",
    metadata,
    *_scope(),
    Column("name", String(128), nullable=False),
    _created_at(),
    UniqueConstraint("tenant_id", "workspace_id", "name", name="uq_category_scope_name"),
)

# Uploaded rows exactly as received. A database trigger rejects updates and deletes.
raw_rows = Table(
    "raw_rows",
    metadata,
    *_scope(),
    Column("batch_id", UUID(as_uuid=True), nullable=False, index=True),
    Column("source", String(32), nullable=False),  # bank_statement | invoice_register | bill_register
    Column("filename", String(255), nullable=True),
    Column("row_number", Integer, nullable=False),
    Column("data", JSON, nullable=False),
    # Hash of the row's content plus its occurrence number within the file, so a
    # re-upload is caught but two genuinely identical payments are both kept.
    Column("row_hash", String(64), nullable=False),
    _created_at(),
    UniqueConstraint("tenant_id", "workspace_id", "source", "row_hash", name="uq_raw_row_hash"),
)

# Vendor invoices (what we owe). Mirror of the `invoices` table shape, but for money-out.
# `itc_eligible` marks a GST paid that can be claimed back against output GST.
bills = Table(
    "bills",
    metadata,
    *_scope(),
    Column("party_id", UUID(as_uuid=True), ForeignKey("clients.id", ondelete="RESTRICT"), nullable=False),
    Column("bill_number", String(64), nullable=False),  # vendor's own bill number
    Column("issue_date", Date, nullable=False),
    Column("due_date", Date, nullable=False),
    Column("category", String(64), nullable=False, server_default="Services"),
    Column("amount", DECIMAL(14, 2), nullable=False),
    Column("gst_amount", DECIMAL(14, 2), nullable=True),
    Column("tds_amount", DECIMAL(14, 2), nullable=True),
    Column("itc_eligible", Boolean, nullable=False, server_default="true"),
    Column("currency", String(8), nullable=False, server_default="INR"),
    Column("status", String(16), nullable=False, server_default="due"),
    Column("paid_date", Date, nullable=True),
    Column("account", String(128), nullable=True),  # account the money went out of, when marked paid
    Column("notes", Text, nullable=True),
    Column("raw_row_id", UUID(as_uuid=True), ForeignKey("raw_rows.id"), nullable=True),
    _created_at(),
    UniqueConstraint("tenant_id", "workspace_id", "party_id", "bill_number", name="uq_bill_scope_vendor_number"),
    CheckConstraint("amount > 0", name="ck_bill_amount_positive"),
    CheckConstraint("status IN ('due', 'overdue', 'paid', 'cancelled')", name="ck_bill_status"),
)

transactions = Table(
    "transactions",
    metadata,
    *_scope(),
    Column("account_id", UUID(as_uuid=True), ForeignKey("accounts.id", ondelete="RESTRICT"),
           nullable=False),
    Column("date", Date, nullable=False),
    Column("amount", DECIMAL(14, 2), nullable=False),  # signed: + money in, - money out
    Column("description", Text, nullable=True),
    Column("party", String(255), nullable=True),  # name as typed; party_id is set when linked to a client
    Column("reference", String(128), nullable=True),
    Column("gst_amount", DECIMAL(14, 2), nullable=True),
    Column("tds_amount", DECIMAL(14, 2), nullable=True),
    Column("currency", String(8), nullable=False, server_default="INR"),
    Column("notes", Text, nullable=True),
    Column("balance", DECIMAL(14, 2), nullable=True),  # statement's running balance
    Column("party_id", UUID(as_uuid=True), ForeignKey("clients.id"), nullable=True),
    Column("category_id", UUID(as_uuid=True), ForeignKey("categories.id"), nullable=True),
    Column("is_transfer", Boolean, nullable=False, server_default="false"),  # between own accounts
    Column("transfer_pair_id", UUID(as_uuid=True), nullable=True),
    Column("origin", String(16), nullable=False, server_default="statement"),  # statement | manual
    Column("raw_row_id", UUID(as_uuid=True), ForeignKey("raw_rows.id"), nullable=True, unique=True),
    Column("scanned_at", DateTime(timezone=True), nullable=True),  # NULL = compliance rules have not seen it yet
    _created_at(),
    CheckConstraint("amount <> 0", name="ck_transaction_amount_nonzero"),
    CheckConstraint("origin IN ('statement', 'manual')", name="ck_transaction_origin"),
)
Index("ix_transactions_account_date", transactions.c.account_id, transactions.c.date)

allocations = Table(
    "allocations",
    metadata,
    *_scope(),
    Column("transaction_id", UUID(as_uuid=True),
           ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("invoice_id", UUID(as_uuid=True),
           ForeignKey("invoices.id", ondelete="RESTRICT"), nullable=True, index=True),
    Column("bill_id", UUID(as_uuid=True),
           ForeignKey("bills.id", ondelete="RESTRICT"), nullable=True, index=True),
    Column("amount", DECIMAL(14, 2), nullable=False),
    Column("created_by", String(8), nullable=False, server_default="manual"),  # manual | auto
    _created_at(),
    CheckConstraint("amount > 0", name="ck_allocation_amount_positive"),
    CheckConstraint("(invoice_id IS NULL) <> (bill_id IS NULL)", name="ck_allocation_one_document"),
)


# Findings of the compliance/anomaly engine. The fingerprint (rule + the record(s) involved) makes
# a scan idempotent: a finding is raised once, and stays dismissed once the user dismisses it.
alerts = Table(
    "alerts",
    metadata,
    *_scope(),
    Column("transaction_id", UUID(as_uuid=True),
           ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("rule", String(48), nullable=False),
    Column("severity", String(8), nullable=False),
    Column("title", Text, nullable=False),
    Column("evidence", JSON, nullable=False),  # the numbers the rule used, shown to the user and the LLM
    Column("fingerprint", String(160), nullable=False),
    Column("status", String(16), nullable=False, server_default="open"),
    Column("analysis", Text, nullable=True),  # the LLM's deeper read; never decides whether to alert
    Column("analysis_status", String(8), nullable=False, server_default="none"),
    _created_at(),
    UniqueConstraint("tenant_id", "workspace_id", "fingerprint", name="uq_alert_fingerprint"),
    CheckConstraint("severity IN ('low', 'medium', 'high')", name="ck_alert_severity"),
    CheckConstraint("status IN ('open', 'acknowledged', 'dismissed')", name="ck_alert_status"),
    CheckConstraint("analysis_status IN ('none', 'pending', 'done', 'failed')", name="ck_alert_analysis_status"),
)


# Business-level settings (one row per workspace). Everything else about the business lives in its
# own tables; this is the small bag of knobs the user controls from Settings -> Business.
settings = Table(
    "settings",
    metadata,
    Column("tenant_id", String(64), primary_key=True, server_default="default"),
    Column("workspace_id", String(64), primary_key=True, server_default="default"),
    Column("business_name", String(128), nullable=False, server_default="My Business"),
    Column("base_currency", String(8), nullable=False, server_default="INR"),  # display + default for new records
    Column("gstin", String(16), nullable=True),
    Column("fy_start_month", SmallInteger, nullable=False, server_default="4"),  # 1-12; the FY starts on the 1st
    Column("updated_at", DateTime(timezone=True), server_default=func.now(), onupdate=func.now(),
           nullable=False),
    CheckConstraint("fy_start_month BETWEEN 1 AND 12", name="ck_settings_fy_start_month"),
)
