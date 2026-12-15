"""settings table; account kind, bank_name, last4, archived"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("accounts", sa.Column("kind", sa.String(length=16), server_default="other", nullable=False))
    op.add_column("accounts", sa.Column("bank_name", sa.String(length=128), nullable=True))
    op.add_column("accounts", sa.Column("account_last4", sa.String(length=4), nullable=True))
    op.add_column("accounts", sa.Column("archived", sa.Boolean(), server_default="false", nullable=False))
    op.create_check_constraint(
        "ck_account_kind", "accounts",
        "kind IN ('current', 'savings', 'credit_card', 'cash', 'other')")

    op.create_table(
        "settings",
        sa.Column("tenant_id", sa.String(length=64), server_default="default", nullable=False),
        sa.Column("workspace_id", sa.String(length=64), server_default="default", nullable=False),
        sa.Column("business_name", sa.String(length=128), server_default="My Business", nullable=False),
        sa.Column("base_currency", sa.String(length=8), server_default="INR", nullable=False),
        sa.Column("gstin", sa.String(length=16), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("tenant_id", "workspace_id"),
    )
    # Seed the singleton row so the first GET returns defaults without a race
    op.execute("INSERT INTO settings (tenant_id, workspace_id) VALUES ('default', 'default')")


def downgrade() -> None:
    op.drop_table("settings")
    op.drop_constraint("ck_account_kind", "accounts", type_="check")
    op.drop_column("accounts", "archived")
    op.drop_column("accounts", "account_last4")
    op.drop_column("accounts", "bank_name")
    op.drop_column("accounts", "kind")
