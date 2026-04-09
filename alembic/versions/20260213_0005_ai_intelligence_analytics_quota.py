"""AI matching, analytics materialized view, and subscription quota fields

Revision ID: 20260213_0005
Revises: f9456c0488c6
Create Date: 2026-02-13 05:20:00.000000
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "20260213_0005"
down_revision = "f9456c0488c6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # applications: AI matching score breakdown
    op.add_column(
        "applications",
        sa.Column(
            "skill_match_score",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "applications",
        sa.Column(
            "embedding_similarity",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "applications",
        sa.Column(
            "experience_score",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "applications",
        sa.Column(
            "location_score",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "applications",
        sa.Column(
            "final_match_score",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.create_index(
        "ix_applications_final_match_score",
        "applications",
        ["final_match_score"],
        unique=False,
    )

    op.execute(
        """
        UPDATE applications
        SET
            final_match_score = COALESCE(match_score, 0),
            embedding_similarity = COALESCE(match_score, 0),
            skill_match_score = 0,
            experience_score = 0,
            location_score = 0
        """
    )

    # users: subscription + quota tracking
    op.add_column(
        "users",
        sa.Column(
            "subscription_plan",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'FREE'"),
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "discovery_quota_used",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "auto_apply_quota_used",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "quota_reset_date",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
    )
    op.create_index(
        "ix_users_subscription_plan",
        "users",
        ["subscription_plan"],
        unique=False,
    )
    op.create_index(
        "ix_users_quota_reset_date",
        "users",
        ["quota_reset_date"],
        unique=False,
    )

    # Analytics materialized view
    op.execute("DROP MATERIALIZED VIEW IF EXISTS user_performance_metrics")
    op.execute(
        """
        CREATE MATERIALIZED VIEW user_performance_metrics AS
        WITH application_stats AS (
            SELECT
                a.user_id,
                COUNT(*)::bigint AS total_applications,
                COUNT(*) FILTER (WHERE a.status = 'auto_applied')::bigint AS auto_applied_count,
                COUNT(*) FILTER (WHERE a.status <> 'auto_applied')::bigint AS manual_applied_count,
                ROUND(
                    AVG(COALESCE(a.final_match_score, a.match_score))::numeric,
                    4
                ) AS average_match_score,
                ROUND(
                    CASE
                        WHEN COUNT(*) = 0 THEN 0
                        ELSE (
                            COUNT(*) FILTER (WHERE a.status = 'interview')::numeric
                            / COUNT(*)::numeric
                        ) * 100
                    END,
                    2
                ) AS interview_rate,
                ROUND(
                    CASE
                        WHEN COUNT(*) = 0 THEN 0
                        ELSE (
                            COUNT(*) FILTER (
                                WHERE a.status IN ('viewed', 'interview', 'rejected', 'offer', 'accepted')
                            )::numeric
                            / COUNT(*)::numeric
                        ) * 100
                    END,
                    2
                ) AS response_rate
            FROM applications AS a
            GROUP BY a.user_id
        ),
        discovery_stats AS (
            SELECT
                ar.user_id,
                COALESCE(
                    SUM(
                        COALESCE(
                            NULLIF(
                                (regexp_match(ar.result_summary, '"total_created"\\s*:\\s*([0-9]+)'))[1],
                                ''
                            )::int,
                            0
                        )
                    ),
                    0
                )::bigint AS total_jobs_discovered
            FROM agent_runs AS ar
            WHERE ar.agent_type = 'job_discovery'
              AND ar.status = 'completed'
            GROUP BY ar.user_id
        ),
        referral_stats AS (
            SELECT
                r.user_id,
                ROUND(
                    CASE
                        WHEN COUNT(*) = 0 THEN 0
                        ELSE (
                            COUNT(*) FILTER (
                                WHERE COALESCE(r.conversion_stage, '') IN ('interview', 'offer', 'hired')
                            )::numeric
                            / COUNT(*)::numeric
                        ) * 100
                    END,
                    2
                ) AS referral_conversion_rate
            FROM referrals AS r
            GROUP BY r.user_id
        )
        SELECT
            u.id AS user_id,
            COALESCE(ds.total_jobs_discovered, 0)::bigint AS total_jobs_discovered,
            COALESCE(ap.total_applications, 0)::bigint AS total_applications,
            COALESCE(ap.auto_applied_count, 0)::bigint AS auto_applied_count,
            COALESCE(ap.manual_applied_count, 0)::bigint AS manual_applied_count,
            COALESCE(rs.referral_conversion_rate, 0)::numeric(5, 2) AS referral_conversion_rate,
            COALESCE(ap.interview_rate, 0)::numeric(5, 2) AS interview_rate,
            COALESCE(ap.response_rate, 0)::numeric(5, 2) AS response_rate,
            COALESCE(ap.average_match_score, 0)::numeric(6, 4) AS average_match_score,
            NOW() AT TIME ZONE 'UTC' AS refreshed_at
        FROM users AS u
        LEFT JOIN application_stats AS ap ON ap.user_id = u.id
        LEFT JOIN discovery_stats AS ds ON ds.user_id = u.id
        LEFT JOIN referral_stats AS rs ON rs.user_id = u.id
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX ix_user_performance_metrics_user_id ON user_performance_metrics (user_id)"
    )
    op.execute("REFRESH MATERIALIZED VIEW user_performance_metrics")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_user_performance_metrics_user_id")
    op.execute("DROP MATERIALIZED VIEW IF EXISTS user_performance_metrics")

    op.drop_index("ix_users_quota_reset_date", table_name="users")
    op.drop_index("ix_users_subscription_plan", table_name="users")
    op.drop_column("users", "quota_reset_date")
    op.drop_column("users", "auto_apply_quota_used")
    op.drop_column("users", "discovery_quota_used")
    op.drop_column("users", "subscription_plan")

    op.drop_index("ix_applications_final_match_score", table_name="applications")
    op.drop_column("applications", "final_match_score")
    op.drop_column("applications", "location_score")
    op.drop_column("applications", "experience_score")
    op.drop_column("applications", "embedding_similarity")
    op.drop_column("applications", "skill_match_score")
