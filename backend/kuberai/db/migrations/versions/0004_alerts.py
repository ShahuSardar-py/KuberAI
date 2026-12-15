"""compliance alerts: alerts table, transactions.scanned_at"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("transactions", sa.Column("scanned_at", sa.DateTime(timezone=True), nullable=True))
    # Records that exist today count as already seen: the first scan should look at what comes next,
    # not raise a wall of alerts about history. "Scan everything" is one click on the Alerts page.
    op.execute("UPDATE transactions SET scanned_at = now()")
    op.create_table(
        "alerts",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), server_default="default", nullable=False),
        sa.Column("workspace_id", sa.String(length=64), server_default="default", nullable=False),
        sa.Column("transaction_id", sa.UUID(), nullable=False),
        sa.Column("rule", sa.String(length=48), nullable=False),
        sa.Column("severity", sa.String(length=8), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("fingerprint", sa.String(length=160), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="open", nullable=False),
        sa.Column("analysis", sa.Text(), nullable=True),
        sa.Column("analysis_status", sa.String(length=8), server_default="none", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("severity IN ('low', 'medium', 'high')", name="ck_alert_severity"),
        sa.CheckConstraint("status IN ('open', 'acknowledged', 'dismissed')", name="ck_alert_status"),
        sa.CheckConstraint(
            "analysis_status IN ('none', 'pending', 'done', 'failed')", name="ck_alert_analysis_status"),
        sa.ForeignKeyConstraint(["transaction_id"], ["transactions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "workspace_id", "fingerprint", name="uq_alert_fingerprint"),
    )
    op.create_index(op.f("ix_alerts_transaction_id"), "alerts", ["transaction_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_alerts_transaction_id"), table_name="alerts")
    op.drop_table("alerts")
    op.drop_column("transactions", "scanned_at")
