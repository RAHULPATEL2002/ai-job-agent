"""Job finder module schema upgrade

Revision ID: 20260212_0002
Revises: 20260212_0001
Create Date: 2026-02-12 08:00:00.000000
"""

from __future__ import annotations

from uuid import uuid4

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "20260212_0002"
down_revision = "20260212_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    default_source_id = uuid4()

    op.create_table(
        "job_sources",
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("base_url", sa.String(length=500), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_job_sources_name", "job_sources", ["name"], unique=False)
    op.create_index("ix_job_sources_is_active", "job_sources", ["is_active"], unique=False)

    # Keep source IDs stable by copying from previous job_sites table.
    op.execute(
        """
        INSERT INTO job_sources (id, name, base_url, is_active, created_at, updated_at)
        SELECT id, name, base_url, is_active, created_at, updated_at
        FROM job_sites
        ON CONFLICT (id) DO NOTHING
        """
    )
    op.execute(
        sa.text(
            """
            INSERT INTO job_sources (id, name, base_url, is_active, created_at, updated_at)
            VALUES (:id, :name, :base_url, true, NOW(), NOW())
            ON CONFLICT (name) DO NOTHING
            """
        ).bindparams(
            id=default_source_id,
            name="legacy-manual",
            base_url="https://manual-entry.local",
        )
    )

    op.add_column("jobs", sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("jobs", sa.Column("company", sa.String(length=255), nullable=True))
    op.add_column("jobs", sa.Column("salary_range", sa.String(length=255), nullable=True))
    op.add_column("jobs", sa.Column("posted_at", sa.DateTime(), nullable=True))
    op.add_column("jobs", sa.Column("embedding", Vector(1536), nullable=True))

    op.execute("UPDATE jobs SET source_id = site_id WHERE source_id IS NULL")
    op.execute(
        sa.text(
            """
            UPDATE jobs
            SET source_id = :source_id
            WHERE source_id IS NULL
            """
        ).bindparams(source_id=default_source_id)
    )
    op.execute("UPDATE jobs SET company = company_name WHERE company IS NULL")
    op.execute("UPDATE jobs SET posted_at = posted_date WHERE posted_at IS NULL")
    op.execute("UPDATE jobs SET embedding = job_embedding WHERE embedding IS NULL")
    op.execute(
        """
        UPDATE jobs
        SET salary_range = CASE
            WHEN salary_min IS NOT NULL AND salary_max IS NOT NULL THEN CONCAT('$', salary_min, ' - $', salary_max)
            WHEN salary_min IS NOT NULL THEN CONCAT('From $', salary_min)
            WHEN salary_max IS NOT NULL THEN CONCAT('Up to $', salary_max)
            ELSE NULL
        END
        WHERE salary_range IS NULL
        """
    )

    op.alter_column("jobs", "source_id", nullable=False)
    op.alter_column("jobs", "company", nullable=False)

    op.create_foreign_key(
        "fk_jobs_source_id_job_sources",
        "jobs",
        "job_sources",
        ["source_id"],
        ["id"],
    )

    # Replace legacy indexes/constraints.
    op.drop_constraint("uq_site_source_job_id", "jobs", type_="unique")
    op.drop_index("ix_jobs_site_id", table_name="jobs")
    op.drop_index("ix_jobs_company_name", table_name="jobs")

    op.create_index("ix_jobs_company", "jobs", ["company"], unique=False)
    op.create_index("ix_jobs_posted_at", "jobs", ["posted_at"], unique=False)
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_jobs_embedding_ivfflat
        ON jobs
        USING ivfflat (embedding vector_cosine_ops)
        WITH (lists = 100)
        """
    )

    # Remove legacy columns after data migration.
    op.drop_constraint("jobs_site_id_fkey", "jobs", type_="foreignkey")
    op.drop_column("jobs", "site_id")
    op.drop_column("jobs", "company_name")
    op.drop_column("jobs", "posted_date")
    op.drop_column("jobs", "salary_min")
    op.drop_column("jobs", "salary_max")
    op.drop_column("jobs", "job_embedding")
    op.drop_column("jobs", "remote")
    op.drop_column("jobs", "source_job_id")

    op.drop_index("ix_job_sites_name", table_name="job_sites")
    op.drop_index("ix_job_sites_is_active", table_name="job_sites")
    op.drop_table("job_sites")


def downgrade() -> None:
    op.create_table(
        "job_sites",
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("base_url", sa.String(length=500), nullable=False),
        sa.Column("listing_selector", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("title_selector", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("company_selector", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("description_selector", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("location_selector", sa.String(length=500), nullable=True),
        sa.Column("salary_selector", sa.String(length=500), nullable=True),
        sa.Column("employment_type_selector", sa.String(length=500), nullable=True),
        sa.Column("pagination_type", sa.String(length=50), nullable=False, server_default="offset"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_job_sites_name", "job_sites", ["name"], unique=False)
    op.create_index("ix_job_sites_is_active", "job_sites", ["is_active"], unique=False)

    op.execute(
        """
        INSERT INTO job_sites (id, name, base_url, is_active, created_at, updated_at)
        SELECT id, name, base_url, is_active, created_at, updated_at
        FROM job_sources
        ON CONFLICT (id) DO NOTHING
        """
    )

    op.add_column("jobs", sa.Column("site_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("jobs", sa.Column("company_name", sa.String(length=255), nullable=True))
    op.add_column("jobs", sa.Column("posted_date", sa.DateTime(), nullable=True))
    op.add_column("jobs", sa.Column("salary_min", sa.Integer(), nullable=True))
    op.add_column("jobs", sa.Column("salary_max", sa.Integer(), nullable=True))
    op.add_column("jobs", sa.Column("job_embedding", Vector(1536), nullable=True))
    op.add_column("jobs", sa.Column("remote", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    op.add_column("jobs", sa.Column("source_job_id", sa.String(length=255), nullable=True))

    op.execute("UPDATE jobs SET site_id = source_id WHERE site_id IS NULL")
    op.execute("UPDATE jobs SET company_name = company WHERE company_name IS NULL")
    op.execute("UPDATE jobs SET posted_date = posted_at WHERE posted_date IS NULL")
    op.execute("UPDATE jobs SET job_embedding = embedding WHERE job_embedding IS NULL")

    op.alter_column("jobs", "site_id", nullable=False)
    op.alter_column("jobs", "company_name", nullable=False)

    op.create_foreign_key("jobs_site_id_fkey", "jobs", "job_sites", ["site_id"], ["id"])
    op.create_unique_constraint("uq_site_source_job_id", "jobs", ["site_id", "source_job_id"])
    op.create_index("ix_jobs_site_id", "jobs", ["site_id"], unique=False)
    op.create_index("ix_jobs_company_name", "jobs", ["company_name"], unique=False)
    op.create_index("ix_jobs_remote", "jobs", ["remote"], unique=False)

    op.drop_index("ix_jobs_embedding_ivfflat", table_name="jobs")
    op.drop_index("ix_jobs_posted_at", table_name="jobs")
    op.drop_index("ix_jobs_company", table_name="jobs")
    op.drop_constraint("fk_jobs_source_id_job_sources", "jobs", type_="foreignkey")

    op.drop_column("jobs", "source_id")
    op.drop_column("jobs", "company")
    op.drop_column("jobs", "salary_range")
    op.drop_column("jobs", "posted_at")
    op.drop_column("jobs", "embedding")

    op.drop_index("ix_job_sources_is_active", table_name="job_sources")
    op.drop_index("ix_job_sources_name", table_name="job_sources")
    op.drop_table("job_sources")
