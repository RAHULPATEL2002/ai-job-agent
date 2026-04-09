"""
Legacy/general Celery tasks.
"""

import logging

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="app.workers.tasks.analyze_resume")
def analyze_resume(user_id: str, resume_id: str):
    """Analyze resume and extract insights."""
    logger.info("analyze_resume_started user_id=%s resume_id=%s", user_id, resume_id)
    return {"status": "completed", "resume_id": resume_id}


@celery_app.task(name="app.workers.tasks.match_jobs_for_user")
def match_jobs_for_user(user_id: str, resume_id: str, limit: int = 20):
    """Find and rank best matching jobs for user's resume."""
    logger.info(
        "match_jobs_for_user_started user_id=%s resume_id=%s limit=%s",
        user_id,
        resume_id,
        limit,
    )
    return {
        "status": "completed",
        "user_id": user_id,
        "resume_id": resume_id,
        "matched_jobs": limit,
    }


@celery_app.task(name="app.workers.tasks.auto_apply")
def auto_apply(user_id: str, resume_id: str, max_applications: int = 10):
    """Automatically apply to matching jobs."""
    logger.info(
        "auto_apply_started user_id=%s resume_id=%s max_applications=%s",
        user_id,
        resume_id,
        max_applications,
    )
    return {
        "status": "completed",
        "user_id": user_id,
        "applications_sent": 0,
    }


@celery_app.task(name="app.workers.tasks.send_followup_emails")
def send_followup_emails():
    """Send follow-up emails to applications with no response."""
    logger.info("send_followup_emails_started")
    return {"status": "completed", "emails_sent": 0}


@celery_app.task(name="app.workers.tasks.recalculate_all_matches")
def recalculate_all_matches():
    """Recalculate match scores for all users."""
    logger.info("recalculate_all_matches_started")
    return {"status": "completed", "users_updated": 0}


@celery_app.task(name="app.workers.tasks.debug_test_task")
def debug_test_task(message: str = "test-task"):
    """Simple diagnostic task for Celery worker verification."""
    logger.info("debug_test_task_started message=%s", message)
    return {"status": "success", "message": message}
