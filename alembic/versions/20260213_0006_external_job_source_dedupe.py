"""Add external_id for source-level deduplication

Revision ID: 20260213_0006
Revises: 683e040e9673
Create Date: 2026-02-13 06:35:00.000000
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "20260213_0006"
down_revision = "683e040e9673"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("external_id", sa.String(length=255), nullable=True))
    op.create_index("ix_jobs_external_id", "jobs", ["external_id"], unique=False)
    op.create_unique_constraint(
        "uq_jobs_source_external_id",
        "jobs",
        ["source_id", "external_id"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_jobs_source_external_id", "jobs", type_="unique")
    op.drop_index("ix_jobs_external_id", table_name="jobs")
    op.drop_column("jobs", "external_id")
