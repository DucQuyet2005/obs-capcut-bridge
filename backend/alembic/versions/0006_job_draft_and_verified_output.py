"""separate generated CapCut draft from verified media output"""

import sqlalchemy as sa

from alembic import op

revision = "0006_job_draft_and_verified_output"
down_revision = "0005_template_editing_jobs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("draft_path", sa.Text(), nullable=True))
    # Before Phase 4, output_path incorrectly held the generated draft directory.
    op.execute(
        "UPDATE jobs SET draft_path = output_path, output_path = NULL "
        "WHERE status = 'WAITING_FOR_USER' AND output_path IS NOT NULL"
    )


def downgrade() -> None:
    op.execute(
        "UPDATE jobs SET output_path = draft_path "
        "WHERE status = 'WAITING_FOR_USER' AND draft_path IS NOT NULL"
    )
    op.drop_column("jobs", "draft_path")
