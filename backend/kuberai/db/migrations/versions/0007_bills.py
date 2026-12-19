"""bills (vendor invoices): restructure to mirror invoices; add status, itc_eligible, paid_date, account"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The old bills table was never written to (payables was dropped). Drop CASCADE so the FK on
    # allocations.bill_id goes with it; we restore that FK after recreating the table.
    op.execute("DROP TABLE bills CASCADE")
    op.create_table(
        "bills",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("tenant_id", sa.String(length=64), server_default="default", nullable=False),
        sa.Column("workspace_id", sa.String(length=64), server_default="default", nullable=False),
        sa.Column("party_id", sa.UUID(), nullable=False),
        sa.Column("bill_number", sa.String(length=64), nullable=False),
        sa.Column("issue_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("category", sa.String(length=64), server_default="Services", nullable=False),
        sa.Column("amount", sa.DECIMAL(precision=14, scale=2), nullable=False),
        sa.Column("gst_amount", sa.DECIMAL(precision=14, scale=2), nullable=True),
        sa.Column("tds_amount", sa.DECIMAL(precision=14, scale=2), nullable=True),
        sa.Column("itc_eligible", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("currency", sa.String(length=8), server_default="INR", nullable=False),
        sa.Column("status", sa.String(length=16), server_default="due", nullable=False),
        sa.Column("paid_date", sa.Date(), nullable=True),
        sa.Column("account", sa.String(length=128), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("raw_row_id", sa.UUID(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["party_id"], ["clients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["raw_row_id"], ["raw_rows.id"]),
        sa.CheckConstraint("amount > 0", name="ck_bill_amount_positive"),
        sa.CheckConstraint("status IN ('due', 'overdue', 'paid', 'cancelled')", name="ck_bill_status"),
        sa.UniqueConstraint("tenant_id", "workspace_id", "party_id", "bill_number",
                            name="uq_bill_scope_vendor_number"),
    )
    op.create_foreign_key(
        "fk_allocations_bill_id_bills", "allocations", "bills",
        ["bill_id"], ["id"], ondelete="RESTRICT",
    )


def downgrade() -> None:
    raise NotImplementedError("Non-reversible: the old bills shape had different columns and is dead.")
