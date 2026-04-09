"""Add real auto-apply fields and ATS metadata.

Revision ID: 20260214_0009
Revises: 20260214_0008
Create Date: 2026-02-14 00:09:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "20260214_0009"
down_revision: Union[str, None] = "20260214_0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _column_names(table_name: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {col["name"] for col in inspector.get_columns(table_name)}


def _index_names(table_name: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {idx["name"] for idx in inspector.get_indexes(table_name)}


def upgrade() -> None:
    job_columns = _column_names("jobs")
    app_columns = _column_names("applications")

    if "is_india_job" not in job_columns:
        op.add_column(
            "jobs",
            sa.Column("is_india_job", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        )
    if "is_verified_company" not in job_columns:
        op.add_column(
            "jobs",
            sa.Column("is_verified_company", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        )
    if "ats_platform" not in job_columns:
        op.add_column("jobs", sa.Column("ats_platform", sa.String(length=50), nullable=True))

    if "submitted_at" not in app_columns:
        op.add_column("applications", sa.Column("submitted_at", sa.DateTime(), nullable=True))
    if "confirmation_screenshot_path" not in app_columns:
        op.add_column(
            "applications",
            sa.Column("confirmation_screenshot_path", sa.String(length=1000), nullable=True),
        )
    if "error_message" not in app_columns:
        op.add_column("applications", sa.Column("error_message", sa.Text(), nullable=True))
    if "ats_platform" not in app_columns:
        op.add_column("applications", sa.Column("ats_platform", sa.String(length=50), nullable=True))

    job_indexes = _index_names("jobs")
    app_indexes = _index_names("applications")

    if "ix_jobs_is_india_job" not in job_indexes:
        op.create_index("ix_jobs_is_india_job", "jobs", ["is_india_job"], unique=False)
    if "ix_jobs_is_verified_company" not in job_indexes:
        op.create_index("ix_jobs_is_verified_company", "jobs", ["is_verified_company"], unique=False)
    if "ix_jobs_ats_platform" not in job_indexes:
        op.create_index("ix_jobs_ats_platform", "jobs", ["ats_platform"], unique=False)

    if "ix_applications_submitted_at" not in app_indexes:
        op.create_index("ix_applications_submitted_at", "applications", ["submitted_at"], unique=False)
    if "ix_applications_ats_platform" not in app_indexes:
        op.create_index("ix_applications_ats_platform", "applications", ["ats_platform"], unique=False)

    op.execute(
        """
        UPDATE jobs
        SET is_india_job = COALESCE(is_india_focused, FALSE),
            is_verified_company = COALESCE(is_verified_job, FALSE)
        """
    )
    op.execute(
        """
        UPDATE jobs
        SET ats_platform = CASE
            WHEN lower(job_url) LIKE '%greenhouse.io%' THEN 'greenhouse'
            WHEN lower(job_url) LIKE '%lever.co%' THEN 'lever'
            WHEN lower(job_url) LIKE '%myworkdayjobs.com%' OR lower(job_url) LIKE '%workday.com%' THEN 'workday'
            WHEN lower(job_url) LIKE '%ashbyhq.com%' THEN 'ashby'
            WHEN lower(job_url) LIKE '%smartrecruiters.com%' THEN 'smartrecruiters'
            WHEN lower(job_url) LIKE '%linkedin.com%' THEN 'linkedin_easy_apply'
            WHEN lower(job_url) LIKE '%naukri.com%' THEN 'naukri'
            WHEN lower(job_url) LIKE '%indeed.com%' THEN 'indeed_india'
            WHEN lower(job_url) LIKE '%internshala.com%' THEN 'internshala'
            ELSE ats_platform
        END
        WHERE ats_platform IS NULL
        """
    )

    op.execute(
        """
        UPDATE job_sources
        SET is_active = FALSE
        WHERE name NOT IN (
            'LinkedIn India',
            'Naukri',
            'Indeed India',
            'Internshala',
            'Greenhouse ATS',
            'Lever ATS',
            'Workday ATS',
            'SmartRecruiters',
            'Ashby ATS'
        )
        """
    )
    op.execute(
        """
        UPDATE jobs
        SET is_active = FALSE
        WHERE COALESCE(source_name, '') <> ''
          AND source_name NOT IN (
            'LinkedIn India',
            'Naukri',
            'Indeed India',
            'Internshala',
            'Greenhouse ATS',
            'Lever ATS',
            'Workday ATS',
            'SmartRecruiters',
            'Ashby ATS'
        )
        """
    )

    op.execute(
        """
        ALTER TABLE applications
        ALTER COLUMN status SET DEFAULT 'queued'
        """
    )


def downgrade() -> None:
    job_indexes = _index_names("jobs")
    app_indexes = _index_names("applications")
    job_columns = _column_names("jobs")
    app_columns = _column_names("applications")

    op.execute(
        """
        ALTER TABLE applications
        ALTER COLUMN status SET DEFAULT 'applied'
        """
    )

    if "ix_applications_ats_platform" in app_indexes:
        op.drop_index("ix_applications_ats_platform", table_name="applications")
    if "ix_applications_submitted_at" in app_indexes:
        op.drop_index("ix_applications_submitted_at", table_name="applications")

    if "ix_jobs_ats_platform" in job_indexes:
        op.drop_index("ix_jobs_ats_platform", table_name="jobs")
    if "ix_jobs_is_verified_company" in job_indexes:
        op.drop_index("ix_jobs_is_verified_company", table_name="jobs")
    if "ix_jobs_is_india_job" in job_indexes:
        op.drop_index("ix_jobs_is_india_job", table_name="jobs")

    if "ats_platform" in app_columns:
        op.drop_column("applications", "ats_platform")
    if "error_message" in app_columns:
        op.drop_column("applications", "error_message")
    if "confirmation_screenshot_path" in app_columns:
        op.drop_column("applications", "confirmation_screenshot_path")
    if "submitted_at" in app_columns:
        op.drop_column("applications", "submitted_at")

    if "ats_platform" in job_columns:
        op.drop_column("jobs", "ats_platform")
    if "is_verified_company" in job_columns:
        op.drop_column("jobs", "is_verified_company")
    if "is_india_job" in job_columns:
        op.drop_column("jobs", "is_india_job")
