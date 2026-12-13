"""SQLAlchemy Core table definitions for KuberAI's own data.

Core (not the ORM) is used deliberately: ingestion writes are plain bulk
inserts of dicts, so there is no need for mapped classes yet.
"""

from __future__ import annotations

import uuid

from sqlalchemy import (
    DECIMAL,
    JSON,
    Column,
    Date,
    DateTime,
    MetaData,
    String,
    Table,
    Text,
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
