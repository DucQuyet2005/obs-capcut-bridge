"""Persist application-wide export preferences."""

import sqlalchemy as sa

from alembic import op

revision = "0008_application_settings"
down_revision = "0007_capcut_worker_recovery"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "application_settings" in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        "application_settings",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("application_settings")
