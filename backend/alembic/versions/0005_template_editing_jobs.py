"""pin editing inputs and request idempotency"""

import sqlalchemy as sa

from alembic import op

revision = "0005_template_editing_jobs"
down_revision = "0004_dynamic_templates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("request_json", sa.Text(), nullable=True))
    op.add_column("jobs", sa.Column("idempotency_key", sa.String(128), nullable=True))
    op.add_column("jobs", sa.Column("progress", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("jobs", sa.Column("message", sa.Text(), nullable=True))
    op.create_index("uq_jobs_idempotency_key", "jobs", ["idempotency_key"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_jobs_idempotency_key", table_name="jobs")
    op.drop_column("jobs", "message")
    op.drop_column("jobs", "progress")
    op.drop_column("jobs", "idempotency_key")
    op.drop_column("jobs", "request_json")
