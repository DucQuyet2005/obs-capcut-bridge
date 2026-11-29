"""dynamic template management: fingerprints, default template, suggestions"""

import sqlalchemy as sa

from alembic import op

revision = "0004_dynamic_templates"
down_revision = "0003_templates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "templates",
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("template_versions", sa.Column("fingerprint", sa.String(64), nullable=True))
    op.add_column("template_versions", sa.Column("features_json", sa.Text(), nullable=True))
    op.create_index("ix_template_versions_fingerprint", "template_versions", ["fingerprint"])
    op.create_table(
        "draft_observations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("path", sa.Text(), nullable=False, unique=True),
        sa.Column("name", sa.String(512), nullable=False, server_default=""),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=True),
        sa.Column("mtime_ns", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("matched_template_id", sa.String(36), nullable=True),
        sa.Column("suggestion_id", sa.Integer(), nullable=True),
        sa.Column("analyzed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_draft_observations_fingerprint", "draft_observations", ["fingerprint"])
    op.create_index("ix_draft_observations_suggestion_id", "draft_observations", ["suggestion_id"])
    op.create_table(
        "template_suggestions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("draft_path", sa.Text(), nullable=False),
        sa.Column("draft_name", sa.String(512), nullable=False),
        sa.Column("member_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("matched_template_id", sa.String(36), nullable=True),
        sa.Column("similarity", sa.Float(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("summary_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("features_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("result_template_id", sa.String(36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_template_suggestions_fingerprint", "template_suggestions", ["fingerprint"])
    op.create_index("ix_template_suggestions_status", "template_suggestions", ["status"])


def downgrade() -> None:
    op.drop_table("template_suggestions")
    op.drop_table("draft_observations")
    op.drop_index("ix_template_versions_fingerprint", table_name="template_versions")
    op.drop_column("template_versions", "features_json")
    op.drop_column("template_versions", "fingerprint")
    op.drop_column("templates", "is_default")
