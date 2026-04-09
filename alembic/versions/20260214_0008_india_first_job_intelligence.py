"""Add India-first job intelligence and user preference fields.

Revision ID: 20260214_0008
Revises: 20260214_0007
Create Date: 2026-02-14 00:08:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "20260214_0008"
down_revision: Union[str, None] = "20260214_0007"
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
    user_columns = _column_names("users")

    # Jobs table: India-focused metadata.
    if "salary_min_inr" not in job_columns:
        op.add_column("jobs", sa.Column("salary_min_inr", sa.Float(), nullable=True))
    if "salary_max_inr" not in job_columns:
        op.add_column("jobs", sa.Column("salary_max_inr", sa.Float(), nullable=True))
    if "job_country" not in job_columns:
        op.add_column("jobs", sa.Column("job_country", sa.String(length=100), nullable=True))
    if "job_city" not in job_columns:
        op.add_column("jobs", sa.Column("job_city", sa.String(length=100), nullable=True))
    if "experience_min" not in job_columns:
        op.add_column("jobs", sa.Column("experience_min", sa.Float(), nullable=True))
    if "experience_max" not in job_columns:
        op.add_column("jobs", sa.Column("experience_max", sa.Float(), nullable=True))
    if "is_internship" not in job_columns:
        op.add_column(
            "jobs",
            sa.Column(
                "is_internship",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
        )
    if "is_fresher_friendly" not in job_columns:
        op.add_column(
            "jobs",
            sa.Column(
                "is_fresher_friendly",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
        )
    if "is_verified_job" not in job_columns:
        op.add_column(
            "jobs",
            sa.Column(
                "is_verified_job",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
        )
    if "is_india_focused" not in job_columns:
        op.add_column(
            "jobs",
            sa.Column(
                "is_india_focused",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
        )
    if "company_reputation_score" not in job_columns:
        op.add_column(
            "jobs",
            sa.Column(
                "company_reputation_score",
                sa.Float(),
                nullable=False,
                server_default=sa.text("0.5"),
            ),
        )

    # Users table: India onboarding + preference profile.
    if "preferred_country" not in user_columns:
        op.add_column(
            "users",
            sa.Column(
                "preferred_country",
                sa.String(length=100),
                nullable=False,
                server_default="India",
            ),
        )
    if "preferred_cities" not in user_columns:
        op.add_column(
            "users",
            sa.Column(
                "preferred_cities",
                sa.JSON(),
                nullable=False,
                server_default=sa.text("'[]'::json"),
            ),
        )
    if "internship_only" not in user_columns:
        op.add_column(
            "users",
            sa.Column(
                "internship_only",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
        )
    if "is_fresher" not in user_columns:
        op.add_column(
            "users",
            sa.Column(
                "is_fresher",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("true"),
            ),
        )
    if "is_student" not in user_columns:
        op.add_column(
            "users",
            sa.Column(
                "is_student",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
        )
    if "total_experience_years" not in user_columns:
        op.add_column(
            "users",
            sa.Column(
                "total_experience_years",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("0"),
            ),
        )
    if "expected_salary_inr" not in user_columns:
        op.add_column("users", sa.Column("expected_salary_inr", sa.Integer(), nullable=True))
    if "preferred_work_mode" not in user_columns:
        op.add_column(
            "users",
            sa.Column(
                "preferred_work_mode",
                sa.String(length=20),
                nullable=False,
                server_default="hybrid",
            ),
        )

    job_indexes = _index_names("jobs")
    user_indexes = _index_names("users")

    if "ix_jobs_job_country" not in job_indexes:
        op.create_index("ix_jobs_job_country", "jobs", ["job_country"], unique=False)
    if "ix_jobs_job_city" not in job_indexes:
        op.create_index("ix_jobs_job_city", "jobs", ["job_city"], unique=False)
    if "ix_jobs_is_india_focused" not in job_indexes:
        op.create_index("ix_jobs_is_india_focused", "jobs", ["is_india_focused"], unique=False)
    if "ix_jobs_is_internship" not in job_indexes:
        op.create_index("ix_jobs_is_internship", "jobs", ["is_internship"], unique=False)
    if "ix_jobs_is_fresher_friendly" not in job_indexes:
        op.create_index("ix_jobs_is_fresher_friendly", "jobs", ["is_fresher_friendly"], unique=False)
    if "ix_jobs_is_verified_job" not in job_indexes:
        op.create_index("ix_jobs_is_verified_job", "jobs", ["is_verified_job"], unique=False)
    if "ix_jobs_experience_min" not in job_indexes:
        op.create_index("ix_jobs_experience_min", "jobs", ["experience_min"], unique=False)
    if "ix_jobs_experience_max" not in job_indexes:
        op.create_index("ix_jobs_experience_max", "jobs", ["experience_max"], unique=False)
    if "ix_jobs_salary_min_inr" not in job_indexes:
        op.create_index("ix_jobs_salary_min_inr", "jobs", ["salary_min_inr"], unique=False)
    if "ix_jobs_salary_max_inr" not in job_indexes:
        op.create_index("ix_jobs_salary_max_inr", "jobs", ["salary_max_inr"], unique=False)
    if "ix_jobs_company_reputation_score" not in job_indexes:
        op.create_index(
            "ix_jobs_company_reputation_score",
            "jobs",
            ["company_reputation_score"],
            unique=False,
        )

    if "ix_users_preferred_country" not in user_indexes:
        op.create_index("ix_users_preferred_country", "users", ["preferred_country"], unique=False)
    if "ix_users_internship_only" not in user_indexes:
        op.create_index("ix_users_internship_only", "users", ["internship_only"], unique=False)
    if "ix_users_is_fresher" not in user_indexes:
        op.create_index("ix_users_is_fresher", "users", ["is_fresher"], unique=False)
    if "ix_users_is_student" not in user_indexes:
        op.create_index("ix_users_is_student", "users", ["is_student"], unique=False)
    if "ix_users_preferred_work_mode" not in user_indexes:
        op.create_index("ix_users_preferred_work_mode", "users", ["preferred_work_mode"], unique=False)

    # Backfill non-null defaults for existing rows.
    op.execute("UPDATE users SET preferred_country = 'India' WHERE preferred_country IS NULL OR preferred_country = ''")
    op.execute("UPDATE users SET preferred_cities = '[]'::json WHERE preferred_cities IS NULL")
    op.execute("UPDATE users SET internship_only = FALSE WHERE internship_only IS NULL")
    op.execute("UPDATE users SET is_fresher = TRUE WHERE is_fresher IS NULL")
    op.execute("UPDATE users SET is_student = FALSE WHERE is_student IS NULL")
    op.execute("UPDATE users SET total_experience_years = 0 WHERE total_experience_years IS NULL")
    op.execute("UPDATE users SET preferred_work_mode = 'hybrid' WHERE preferred_work_mode IS NULL OR preferred_work_mode = ''")

    op.execute("UPDATE jobs SET company_reputation_score = 0.5 WHERE company_reputation_score IS NULL")
    op.execute("UPDATE jobs SET is_internship = FALSE WHERE is_internship IS NULL")
    op.execute("UPDATE jobs SET is_fresher_friendly = FALSE WHERE is_fresher_friendly IS NULL")
    op.execute("UPDATE jobs SET is_verified_job = FALSE WHERE is_verified_job IS NULL")
    op.execute("UPDATE jobs SET is_india_focused = FALSE WHERE is_india_focused IS NULL")

    # Deactivate legacy global-only sources/jobs.
    op.execute(
        """
        UPDATE job_sources
        SET is_active = FALSE
        WHERE lower(name) IN ('remoteok', 'remote ok', 'remotive')
           OR lower(base_url) LIKE '%remoteok%'
           OR lower(base_url) LIKE '%remotive%'
        """
    )
    op.execute(
        """
        UPDATE jobs AS j
        SET is_active = FALSE,
            is_india_focused = FALSE
        WHERE lower(coalesce(j.source_name, '')) LIKE '%remoteok%'
           OR lower(coalesce(j.source_name, '')) LIKE '%remotive%'
           OR j.source_id IN (
                SELECT s.id
                FROM job_sources AS s
                WHERE lower(s.name) IN ('remoteok', 'remote ok', 'remotive')
                   OR lower(s.base_url) LIKE '%remoteok%'
                   OR lower(s.base_url) LIKE '%remotive%'
           )
        """
    )

    # Best-effort backfill India focus for existing eligible jobs.
    op.execute(
        """
        UPDATE jobs
        SET job_country = 'India',
            is_india_focused = TRUE
        WHERE (
            lower(coalesce(location, '')) LIKE '%india%'
            OR lower(coalesce(location, '')) LIKE '%bengaluru%'
            OR lower(coalesce(location, '')) LIKE '%bangalore%'
            OR lower(coalesce(location, '')) LIKE '%hyderabad%'
            OR lower(coalesce(location, '')) LIKE '%pune%'
            OR lower(coalesce(location, '')) LIKE '%mumbai%'
            OR lower(coalesce(location, '')) LIKE '%delhi%'
            OR lower(coalesce(location, '')) LIKE '%chennai%'
            OR lower(coalesce(location, '')) LIKE '%gurgaon%'
            OR lower(coalesce(location, '')) LIKE '%gurugram%'
            OR lower(coalesce(location, '')) LIKE '%noida%'
            OR lower(coalesce(description, '')) LIKE '%hiring in india%'
        )
        AND is_active = TRUE
        """
    )

    op.execute(
        """
        UPDATE jobs
        SET job_city = CASE
            WHEN lower(coalesce(location, '')) LIKE '%bengaluru%' OR lower(coalesce(location, '')) LIKE '%bangalore%' THEN 'Bengaluru'
            WHEN lower(coalesce(location, '')) LIKE '%hyderabad%' THEN 'Hyderabad'
            WHEN lower(coalesce(location, '')) LIKE '%pune%' THEN 'Pune'
            WHEN lower(coalesce(location, '')) LIKE '%mumbai%' THEN 'Mumbai'
            WHEN lower(coalesce(location, '')) LIKE '%delhi%' THEN 'Delhi NCR'
            WHEN lower(coalesce(location, '')) LIKE '%chennai%' THEN 'Chennai'
            WHEN lower(coalesce(location, '')) LIKE '%gurgaon%' OR lower(coalesce(location, '')) LIKE '%gurugram%' THEN 'Gurgaon'
            WHEN lower(coalesce(location, '')) LIKE '%noida%' THEN 'Noida'
            ELSE job_city
        END
        WHERE job_city IS NULL
        """
    )


def downgrade() -> None:
    job_indexes = _index_names("jobs")
    user_indexes = _index_names("users")

    if "ix_jobs_company_reputation_score" in job_indexes:
        op.drop_index("ix_jobs_company_reputation_score", table_name="jobs")
    if "ix_jobs_salary_max_inr" in job_indexes:
        op.drop_index("ix_jobs_salary_max_inr", table_name="jobs")
    if "ix_jobs_salary_min_inr" in job_indexes:
        op.drop_index("ix_jobs_salary_min_inr", table_name="jobs")
    if "ix_jobs_experience_max" in job_indexes:
        op.drop_index("ix_jobs_experience_max", table_name="jobs")
    if "ix_jobs_experience_min" in job_indexes:
        op.drop_index("ix_jobs_experience_min", table_name="jobs")
    if "ix_jobs_is_verified_job" in job_indexes:
        op.drop_index("ix_jobs_is_verified_job", table_name="jobs")
    if "ix_jobs_is_fresher_friendly" in job_indexes:
        op.drop_index("ix_jobs_is_fresher_friendly", table_name="jobs")
    if "ix_jobs_is_internship" in job_indexes:
        op.drop_index("ix_jobs_is_internship", table_name="jobs")
    if "ix_jobs_is_india_focused" in job_indexes:
        op.drop_index("ix_jobs_is_india_focused", table_name="jobs")
    if "ix_jobs_job_city" in job_indexes:
        op.drop_index("ix_jobs_job_city", table_name="jobs")
    if "ix_jobs_job_country" in job_indexes:
        op.drop_index("ix_jobs_job_country", table_name="jobs")

    if "ix_users_preferred_work_mode" in user_indexes:
        op.drop_index("ix_users_preferred_work_mode", table_name="users")
    if "ix_users_is_student" in user_indexes:
        op.drop_index("ix_users_is_student", table_name="users")
    if "ix_users_is_fresher" in user_indexes:
        op.drop_index("ix_users_is_fresher", table_name="users")
    if "ix_users_internship_only" in user_indexes:
        op.drop_index("ix_users_internship_only", table_name="users")
    if "ix_users_preferred_country" in user_indexes:
        op.drop_index("ix_users_preferred_country", table_name="users")

    job_columns = _column_names("jobs")
    user_columns = _column_names("users")

    if "company_reputation_score" in job_columns:
        op.drop_column("jobs", "company_reputation_score")
    if "is_india_focused" in job_columns:
        op.drop_column("jobs", "is_india_focused")
    if "is_verified_job" in job_columns:
        op.drop_column("jobs", "is_verified_job")
    if "is_fresher_friendly" in job_columns:
        op.drop_column("jobs", "is_fresher_friendly")
    if "is_internship" in job_columns:
        op.drop_column("jobs", "is_internship")
    if "experience_max" in job_columns:
        op.drop_column("jobs", "experience_max")
    if "experience_min" in job_columns:
        op.drop_column("jobs", "experience_min")
    if "job_city" in job_columns:
        op.drop_column("jobs", "job_city")
    if "job_country" in job_columns:
        op.drop_column("jobs", "job_country")
    if "salary_max_inr" in job_columns:
        op.drop_column("jobs", "salary_max_inr")
    if "salary_min_inr" in job_columns:
        op.drop_column("jobs", "salary_min_inr")

    if "preferred_work_mode" in user_columns:
        op.drop_column("users", "preferred_work_mode")
    if "expected_salary_inr" in user_columns:
        op.drop_column("users", "expected_salary_inr")
    if "total_experience_years" in user_columns:
        op.drop_column("users", "total_experience_years")
    if "is_student" in user_columns:
        op.drop_column("users", "is_student")
    if "is_fresher" in user_columns:
        op.drop_column("users", "is_fresher")
    if "internship_only" in user_columns:
        op.drop_column("users", "internship_only")
    if "preferred_cities" in user_columns:
        op.drop_column("users", "preferred_cities")
    if "preferred_country" in user_columns:
        op.drop_column("users", "preferred_country")
