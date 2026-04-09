"""
Celery application and task configuration.
"""

import logging
import os

from celery import Celery

from app.core.config import get_settings
from app.workers.scheduler import CELERY_BEAT_SCHEDULE

logger = logging.getLogger(__name__)

settings = get_settings()

# Initialize Celery app
celery_app = Celery(
    "job_portal",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND_URL,
    include=["app.workers.tasks"],
)

# Configure Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
)

# Windows workers should run with solo pool.
if os.name == "nt":
    celery_app.conf.worker_pool = "solo"

# Periodic tasks schedule
celery_app.conf.beat_schedule = CELERY_BEAT_SCHEDULE

# Ensure task modules are imported for registration.
import app.workers.tasks  # noqa: E402,F401

logger.info("Celery app configured")
