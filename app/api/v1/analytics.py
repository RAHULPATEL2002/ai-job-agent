"""
User analytics dashboard routes.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db_session
from app.models import User
from app.schemas.analytics import AnalyticsDashboardResponse
from app.services.analytics_service import AnalyticsService
from app.services.quota_service import QuotaService

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/dashboard", response_model=AnalyticsDashboardResponse)
async def get_analytics_dashboard(
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> AnalyticsDashboardResponse:
    include_advanced = QuotaService.can_access_advanced_analytics(current_user)
    payload = await AnalyticsService.get_dashboard_metrics(
        session=session,
        user_id=current_user.id,
        include_advanced=include_advanced,
    )
    return AnalyticsDashboardResponse(**payload)
