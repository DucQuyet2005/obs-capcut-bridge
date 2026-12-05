"""persist CapCut worker cancellation and export candidates"""

import sqlalchemy as sa

from alembic import op

revision = "0007_capcut_worker_recovery"
down_revision = "0006_job_draft_and_verified_output"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("candidate_path", sa.Text(), nullable=True))
    op.add_column(
        "jobs", sa.Column("cancel_requested", sa.Boolean(), nullable=False, server_default=sa.false())
    )
    op.alter_column("jobs", "cancel_requested", server_default=None)


def downgrade() -> None:
    op.drop_column("jobs", "cancel_requested")
    op.drop_column("jobs", "candidate_path")
