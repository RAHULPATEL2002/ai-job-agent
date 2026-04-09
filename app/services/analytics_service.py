"""
User analytics dashboard aggregation service.
"""

from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models import AgentRun, Application, Referral

logger = get_logger(__name__)


class AnalyticsService:
    """Serve dashboard-ready analytics from materialized view + fallback queries."""

    VIEW_NAME = "user_performance_metrics"

    @staticmethod
    async def refresh_user_metrics_view(session: AsyncSession) -> None:
        await session.execute(text(f"REFRESH MATERIALIZED VIEW {AnalyticsService.VIEW_NAME}"))
        await session.commit()

    @staticmethod
    async def get_dashboard_metrics(
        session: AsyncSession,
        *,
        user_id: UUID,
        include_advanced: bool,
    ) -> dict:
        try:
            await AnalyticsService.refresh_user_metrics_view(session)
        except Exception as exc:  # noqa: BLE001
            await session.rollback()
            logger.warning("analytics_view_refresh_failed user_id=%s error=%s", user_id, exc)

        metrics = await AnalyticsService._read_metrics_row(session, user_id=user_id)
        if metrics is None:
            metrics = await AnalyticsService._compute_fallback_metrics(session, user_id=user_id)

        job_stats = {
            "total_jobs_discovered": int(metrics.get("total_jobs_discovered", 0) or 0),
        }
        application_stats = {
            "total_applications": int(metrics.get("total_applications", 0) or 0),
            "auto_applied_count": int(metrics.get("auto_applied_count", 0) or 0),
            "manual_applied_count": int(metrics.get("manual_applied_count", 0) or 0),
        }

        if include_advanced:
            match_stats = {
                "average_match_score": float(metrics.get("average_match_score", 0.0) or 0.0),
                "interview_rate": float(metrics.get("interview_rate", 0.0) or 0.0),
                "response_rate": float(metrics.get("response_rate", 0.0) or 0.0),
                "advanced_analytics_enabled": True,
            }
            referral_stats = {
                "referral_conversion_rate": float(
                    metrics.get("referral_conversion_rate", 0.0) or 0.0
                ),
                "advanced_analytics_enabled": True,
            }
        else:
            match_stats = {
                "average_match_score": None,
                "interview_rate": None,
                "response_rate": None,
                "advanced_analytics_enabled": False,
            }
            referral_stats = {
                "referral_conversion_rate": None,
                "advanced_analytics_enabled": False,
            }

        return {
            "job_stats": job_stats,
            "application_stats": application_stats,
            "match_stats": match_stats,
            "referral_stats": referral_stats,
        }

    @staticmethod
    async def _read_metrics_row(
        session: AsyncSession,
        *,
        user_id: UUID,
    ) -> dict | None:
        try:
            query = text(
                """
                SELECT
                    user_id,
                    total_jobs_discovered,
                    total_applications,
                    auto_applied_count,
                    manual_applied_count,
                    referral_conversion_rate,
                    interview_rate,
                    response_rate,
                    average_match_score
                FROM user_performance_metrics
                WHERE user_id = :user_id
                """
            )
            row = (
                await session.execute(
                    query,
                    {"user_id": user_id},
                )
            ).mappings().one_or_none()
            if row is None:
                return None
            return dict(row)
        except Exception as exc:  # noqa: BLE001
            logger.warning("analytics_view_read_failed user_id=%s error=%s", user_id, exc)
            return None

    @staticmethod
    async def _compute_fallback_metrics(
        session: AsyncSession,
        *,
        user_id: UUID,
    ) -> dict:
        app_totals_query = select(
            func.count(Application.id).label("total_applications"),
            func.count().filter(Application.status == "auto_applied").label("auto_applied_count"),
            func.count().filter(Application.status != "auto_applied").label("manual_applied_count"),
            func.count().filter(Application.status == "interview").label("interview_count"),
            func.count()
            .filter(
                Application.status.in_(
                    ["viewed", "interview", "rejected", "offer", "accepted"]
                )
            )
            .label("response_count"),
            func.avg(func.coalesce(Application.final_match_score, Application.match_score)).label(
                "average_match_score"
            ),
        ).where(Application.user_id == user_id)
        app_totals = (await session.execute(app_totals_query)).mappings().one()

        referral_query = select(
            func.count(Referral.id).label("total_referrals"),
            func.count()
            .filter(Referral.conversion_stage.in_(["interview", "offer", "hired"]))
            .label("converted_referrals"),
        ).where(Referral.user_id == user_id)
        referral_totals = (await session.execute(referral_query)).mappings().one()

        discovery_runs_query = select(AgentRun.result_summary).where(
            AgentRun.user_id == user_id,
            AgentRun.agent_type == "job_discovery",
            AgentRun.status == "completed",
        )
        run_rows = (await session.execute(discovery_runs_query)).scalars().all()
        total_jobs_discovered = 0
        for raw in run_rows:
            if not raw:
                continue
            try:
                payload = json.loads(raw)
                total_jobs_discovered += int(payload.get("total_created", 0) or 0)
            except (json.JSONDecodeError, ValueError, TypeError):
                continue

        total_applications = int(app_totals["total_applications"] or 0)
        interview_count = int(app_totals["interview_count"] or 0)
        response_count = int(app_totals["response_count"] or 0)
        total_referrals = int(referral_totals["total_referrals"] or 0)
        converted_referrals = int(referral_totals["converted_referrals"] or 0)
        avg_score = app_totals["average_match_score"]

        interview_rate = (
            round((interview_count / total_applications) * 100.0, 2)
            if total_applications
            else 0.0
        )
        response_rate = (
            round((response_count / total_applications) * 100.0, 2)
            if total_applications
            else 0.0
        )
        referral_conversion_rate = (
            round((converted_referrals / total_referrals) * 100.0, 2)
            if total_referrals
            else 0.0
        )

        return {
            "total_jobs_discovered": total_jobs_discovered,
            "total_applications": total_applications,
            "auto_applied_count": int(app_totals["auto_applied_count"] or 0),
            "manual_applied_count": int(app_totals["manual_applied_count"] or 0),
            "referral_conversion_rate": referral_conversion_rate,
            "interview_rate": interview_rate,
            "response_rate": response_rate,
            "average_match_score": float(avg_score) if avg_score is not None else 0.0,
        }
