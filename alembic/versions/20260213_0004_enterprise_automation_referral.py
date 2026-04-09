"""Enterprise automation and referral tracking columns

Revision ID: 20260213_0004
Revises: ba62d63c112d
Create Date: 2026-02-13 02:10:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "20260213_0004"
down_revision = "ba62d63c112d"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # jobs
    op.add_column("jobs", sa.Column("skill_match_score", sa.Float(), nullable=True))
    op.create_index("ix_jobs_skill_match_score", "jobs", ["skill_match_score"], unique=False)

    # applications
    op.add_column("applications", sa.Column("tailored_summary", sa.Text(), nullable=True))
    op.add_column("applications", sa.Column("cover_letter", sa.Text(), nullable=True))
    op.add_column("applications", sa.Column("auto_applied_at", sa.DateTime(), nullable=True))
    op.create_index("ix_applications_auto_applied_at", "applications", ["auto_applied_at"], unique=False)

    # referrals
    op.add_column("referrals", sa.Column("referred_job_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("referrals", sa.Column("referral_status", sa.String(length=50), nullable=True))
    op.add_column("referrals", sa.Column("next_followup_date", sa.DateTime(timezone=True), nullable=True))
    op.add_column("referrals", sa.Column("followup_notes", sa.String(length=1000), nullable=True))
    op.add_column("referrals", sa.Column("conversion_stage", sa.String(length=100), nullable=True))

    op.create_foreign_key(
        "fk_referrals_referred_job_id_jobs",
        "referrals",
        "jobs",
        ["referred_job_id"],
        ["id"],
    )
    op.create_index("ix_referrals_referred_job_id", "referrals", ["referred_job_id"], unique=False)
    op.create_index("ix_referrals_referral_status", "referrals", ["referral_status"], unique=False)
    op.create_index("ix_referrals_next_followup_date", "referrals", ["next_followup_date"], unique=False)
    op.create_index("ix_referrals_conversion_stage", "referrals", ["conversion_stage"], unique=False)

    op.execute(
        """
        UPDATE referrals
        SET referral_status = CASE status
            WHEN 'requested' THEN 'pending'
            WHEN 'replied' THEN 'contacted'
            WHEN 'agreed' THEN 'interviewed'
            WHEN 'referred' THEN 'interviewed'
            WHEN 'rejected' THEN 'rejected'
            ELSE 'pending'
        END
        WHERE referral_status IS NULL
        """
    )
    op.execute(
        """
        UPDATE referrals
        SET conversion_stage = CASE status
            WHEN 'rejected' THEN 'rejected'
            WHEN 'agreed' THEN 'interview'
            WHEN 'referred' THEN 'interview'
            ELSE 'pending'
        END
        WHERE conversion_stage IS NULL
        """
    )
    op.alter_column(
        "referrals",
        "referral_status",
        existing_type=sa.String(length=50),
        nullable=False,
        server_default=sa.text("'pending'"),
    )


def downgrade() -> None:
    op.alter_column(
        "referrals",
        "referral_status",
        existing_type=sa.String(length=50),
        nullable=True,
        server_default=None,
    )

    op.drop_index("ix_referrals_conversion_stage", table_name="referrals")
    op.drop_index("ix_referrals_next_followup_date", table_name="referrals")
    op.drop_index("ix_referrals_referral_status", table_name="referrals")
    op.drop_index("ix_referrals_referred_job_id", table_name="referrals")
    op.drop_constraint("fk_referrals_referred_job_id_jobs", "referrals", type_="foreignkey")

    op.drop_column("referrals", "conversion_stage")
    op.drop_column("referrals", "followup_notes")
    op.drop_column("referrals", "next_followup_date")
    op.drop_column("referrals", "referral_status")
    op.drop_column("referrals", "referred_job_id")

    op.drop_index("ix_applications_auto_applied_at", table_name="applications")
    op.drop_column("applications", "auto_applied_at")
    op.drop_column("applications", "cover_letter")
    op.drop_column("applications", "tailored_summary")

    op.drop_index("ix_jobs_skill_match_score", table_name="jobs")
    op.drop_column("jobs", "skill_match_score")
