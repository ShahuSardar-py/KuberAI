"""records are transactions: one credit/debit list, `records` table dropped"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

LEDGER_VIEW = """
CREATE VIEW ledger AS
SELECT t.id,
       t.date,
       CASE WHEN t.amount > 0 THEN 'credit' ELSE 'debit' END AS direction,
       abs(t.amount) AS amount,
       t.amount AS signed_amount,
       COALESCE(t.party, c.name) AS party,
       COALESCE(cat.name, 'Uncategorised') AS category,
       a.name AS account,
       t.reference,
       COALESCE(t.notes, t.description) AS notes,
       t.gst_amount,
       t.tds_amount,
       t.currency,
       t.is_transfer,
       t.origin
FROM transactions t
JOIN accounts a ON a.id = t.account_id
LEFT JOIN clients c ON c.id = t.party_id
LEFT JOIN categories cat ON cat.id = t.category_id
"""


def upgrade() -> None:
    op.add_column("transactions", sa.Column("party", sa.String(length=255), nullable=True))
    op.add_column("transactions", sa.Column("gst_amount", sa.DECIMAL(14, 2), nullable=True))
    op.add_column("transactions", sa.Column("tds_amount", sa.DECIMAL(14, 2), nullable=True))
    op.add_column("transactions", sa.Column("currency", sa.String(length=8),
                                            server_default="INR", nullable=False))
    op.add_column("transactions", sa.Column("notes", sa.Text(), nullable=True))
    op.execute(LEDGER_VIEW)

    # Snapshot lineage pointed at `records`; cached values are rebuilt from the new source.
    op.execute("DELETE FROM metric_snapshots")
    op.drop_table("metric_snapshot_sources")
    op.create_table(
        "metric_snapshot_sources",
        sa.Column("snapshot_id", sa.UUID(), nullable=False),
        sa.Column("transaction_id", sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(["snapshot_id"], ["metric_snapshots.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["transaction_id"], ["transactions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("snapshot_id", "transaction_id"),
    )
    # Pinned panels were written against the old type/status vocabulary.
    op.execute("DELETE FROM dashboard_widgets WHERE source = 'panel'")
    op.drop_column("invoices", "record_id")
    op.drop_table("records")


def downgrade() -> None:
    raise NotImplementedError("records were folded into transactions; restore from a backup")
