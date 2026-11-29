"""add template library"""

import sqlalchemy as sa

from alembic import op

revision = "0003_templates"
down_revision = "0002_recordings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "templates",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(512), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("source_path", sa.Text(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("follow_latest", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("current_version_id", sa.Integer(), sa.ForeignKey("template_versions.id", ondelete="SET NULL")),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_templates_status", "templates", ["status"])
    op.create_index(
        "uq_templates_draft_source_path",
        "templates",
        ["source_path"],
        unique=True,
        sqlite_where=sa.text("kind = 'draft_project'"),
    )
    op.create_table(
        "template_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("template_id", sa.String(36), sa.ForeignKey("templates.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("snapshot_path", sa.Text(), nullable=False),
        sa.Column("format_version", sa.String(64), nullable=True),
        sa.Column("app_version", sa.String(64), nullable=True),
        sa.Column("analysis_json", sa.Text(), nullable=False),
        sa.Column("mapping_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("template_id", "version", name="uq_template_versions_version"),
    )
    op.create_index("ix_template_versions_template_id", "template_versions", ["template_id"])


def downgrade() -> None:
    op.drop_index("ix_template_versions_template_id", table_name="template_versions")
    op.drop_table("template_versions")
    op.drop_index("uq_templates_draft_source_path", table_name="templates")
    op.drop_index("ix_templates_status", table_name="templates")
    op.drop_table("templates")
