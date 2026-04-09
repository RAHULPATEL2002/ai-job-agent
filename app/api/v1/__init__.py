"""
API v1 routers initialization.
"""

from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.agents import router as agents_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.applications import router as applications_router
from app.api.v1.debug import router as debug_router
from app.api.v1.health import router as health_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.resume import router as resume_router
from app.api.v1.referrals import router as referrals_router
from app.api.v1.resumes import router as resumes_router
from app.api.v1.users import router as users_router

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(admin_router)
api_router.include_router(health_router)
api_router.include_router(users_router)
api_router.include_router(resume_router)
api_router.include_router(resumes_router)
api_router.include_router(jobs_router)
api_router.include_router(applications_router)
api_router.include_router(referrals_router)
api_router.include_router(agents_router)
api_router.include_router(analytics_router)
api_router.include_router(debug_router)

__all__ = ["api_router"]
