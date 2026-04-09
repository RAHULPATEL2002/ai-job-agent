"""
Production startup verification script.
Validates key modules/config before launch.
"""

import asyncio
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def verify_environment() -> bool:
    """Verify settings can be loaded."""
    try:
        from app.core.config import get_settings

        settings = get_settings()
        logger.info("[OK] Environment configuration loaded")
        logger.info("  App: %s v%s", settings.APP_NAME, settings.APP_VERSION)
        logger.info("  Environment: %s", settings.ENVIRONMENT)
        logger.info("  Database URL: %s", settings.DATABASE_URL)
        return True
    except Exception as exc:
        logger.error("[FAIL] Configuration error: %s", exc)
        return False


async def verify_models() -> bool:
    """Verify model imports."""
    try:
        from app.models import (  # noqa: F401
            AgentRun,
            Application,
            Base,
            Job,
            JobSource,
            Referral,
            Resume,
            ResumeSkill,
            User,
        )

        logger.info("[OK] All models imported")
        return True
    except Exception as exc:
        logger.error("[FAIL] Model import error: %s", exc)
        return False


def verify_services() -> bool:
    """Verify service module imports."""
    try:
        from app.services import (  # noqa: F401
            agent_run_service,
            application_service,
            auth_service,
            embedding_service,
            job_discovery_service,
            job_ingestion_service,
            job_match_service,
            matching_service,
            referral_service,
            referral_tracking_service,
            resume_service,
        )

        logger.info("[OK] All services imported")
        return True
    except Exception as exc:
        logger.error("[FAIL] Service import error: %s", exc)
        return False


def verify_api_routes() -> bool:
    """Verify API route module imports."""
    try:
        from app.api.v1 import admin, agents, applications, jobs, referrals, resumes, users  # noqa: F401

        logger.info("[OK] API routes imported")
        return True
    except Exception as exc:
        logger.error("[FAIL] API route import error: %s", exc)
        return False


def verify_celery() -> bool:
    """Verify Celery configuration import."""
    try:
        from app.workers.celery_app import celery_app

        logger.info("[OK] Celery initialized")
        logger.info("  Broker: %s", celery_app.conf.get("broker_url"))
        return True
    except Exception as exc:
        logger.error("[FAIL] Celery error: %s", exc)
        return False


def verify_utilities() -> bool:
    """Verify utility module imports."""
    try:
        from app.utils.embedding import EmbeddingService  # noqa: F401
        from app.utils.helpers import clean_text  # noqa: F401
        from app.utils.parser import DocumentParser  # noqa: F401

        logger.info("[OK] Utility modules imported")
        return True
    except Exception as exc:
        logger.error("[FAIL] Utility import error: %s", exc)
        return False


async def run_verification() -> bool:
    """Run startup checks."""
    logger.info("=" * 60)
    logger.info("Job Automation & Referral SaaS - Startup Verification")
    logger.info("=" * 60)

    checks = {
        "Environment": await verify_environment(),
        "Models": await verify_models(),
        "Services": verify_services(),
        "API Routes": verify_api_routes(),
        "Celery": verify_celery(),
        "Utilities": verify_utilities(),
    }

    passed = sum(1 for value in checks.values() if value)
    total = len(checks)
    logger.info("=" * 60)
    logger.info("Verification: %s/%s checks passed", passed, total)

    if passed == total:
        logger.info("[OK] All systems ready")
        logger.info("Start with: docker-compose up -d")
        logger.info("API docs: http://localhost:8000/docs")
        return True

    failed = [name for name, result in checks.items() if not result]
    logger.error("[FAIL] Failed checks: %s", ", ".join(failed))
    return False


if __name__ == "__main__":
    raise SystemExit(0 if asyncio.run(run_verification()) else 1)
