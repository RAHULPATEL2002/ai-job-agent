"""Add discovery metadata columns to jobs

Revision ID: 20260212_0003
Revises: 20260212_0002
Create Date: 2026-02-12 09:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "20260212_0003"
down_revision = "20260212_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("source_name", sa.String(length=255), nullable=True))
    op.add_column("jobs", sa.Column("search_keyword", sa.String(length=255), nullable=True))
    op.add_column("jobs", sa.Column("search_location", sa.String(length=255), nullable=True))
    op.add_column("jobs", sa.Column("discovered_at", sa.DateTime(timezone=True), nullable=True))

    op.execute(
        """
        UPDATE jobs AS j
        SET source_name = s.name
        FROM job_sources AS s
        WHERE s.id = j.source_id
          AND j.source_name IS NULL
        """
    )
    op.execute(
        """
        UPDATE jobs
        SET discovered_at = COALESCE(posted_at, created_at)
        WHERE discovered_at IS NULL
        """
    )

    op.create_index("ix_jobs_source_name", "jobs", ["source_name"], unique=False)
    op.create_index("ix_jobs_search_keyword", "jobs", ["search_keyword"], unique=False)
    op.create_index("ix_jobs_search_location", "jobs", ["search_location"], unique=False)
    op.create_index("ix_jobs_discovered_at", "jobs", ["discovered_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_jobs_discovered_at", table_name="jobs")
    op.drop_index("ix_jobs_search_location", table_name="jobs")
    op.drop_index("ix_jobs_search_keyword", table_name="jobs")
    op.drop_index("ix_jobs_source_name", table_name="jobs")

    op.drop_column("jobs", "discovered_at")
    op.drop_column("jobs", "search_location")
    op.drop_column("jobs", "search_keyword")
    op.drop_column("jobs", "source_name")
