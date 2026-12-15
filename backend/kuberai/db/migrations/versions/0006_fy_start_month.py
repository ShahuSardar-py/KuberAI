"""settings.fy_start_month: the month the financial year starts (April by default)"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("settings", sa.Column("fy_start_month", sa.SmallInteger(), server_default="4", nullable=False))
    op.create_check_constraint("ck_settings_fy_start_month", "settings", "fy_start_month BETWEEN 1 AND 12")


def downgrade() -> None:
    op.drop_constraint("ck_settings_fy_start_month", "settings", type_="check")
    op.drop_column("settings", "fy_start_month")
