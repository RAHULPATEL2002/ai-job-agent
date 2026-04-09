"""
Central Celery beat schedule configuration.
"""

from __future__ import annotations

from datetime import timedelta

from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()


CELERY_BEAT_SCHEDULE = {
    "run-periodic-discovery": {
        "task": "app.workers.tasks.discovery_tasks.run_periodic_discovery",
        "schedule": timedelta(minutes=30),
    },
    "ingestion-pipeline-every-6-hours": {
        "task": "app.workers.tasks.run_ingestion_pipeline",
        "schedule": timedelta(hours=6),
    },
    "job-embedding-backfill-hourly": {
        "task": "app.workers.tasks.backfill_job_embeddings_task",
        "schedule": timedelta(hours=1),
    },
    "send-followup-emails-daily": {
        "task": "app.workers.tasks.send_followup_emails",
        "schedule": crontab(hour=9, minute=0),
    },
    "recalculate-matches-every-6-hours": {
        "task": "app.workers.tasks.recalculate_all_matches",
        "schedule": timedelta(hours=6),
    },
    "daily-job-discovery-per-user": {
        "task": "app.workers.tasks.schedule_daily_job_discovery",
        "schedule": crontab(
            hour=settings.SCHEDULER_DAILY_DISCOVERY_HOUR_UTC,
            minute=settings.SCHEDULER_DAILY_DISCOVERY_MINUTE_UTC,
        ),
    },
    "weekly-resume-reanalysis": {
        "task": "app.workers.tasks.schedule_weekly_resume_reanalysis",
        "schedule": crontab(
            day_of_week=settings.SCHEDULER_WEEKLY_RESUME_REANALYSIS_DAY_OF_WEEK,
            hour=settings.SCHEDULER_WEEKLY_RESUME_REANALYSIS_HOUR_UTC,
            minute=settings.SCHEDULER_WEEKLY_RESUME_REANALYSIS_MINUTE_UTC,
        ),
    },
    "daily-referral-followup-check": {
        "task": "app.workers.tasks.schedule_daily_referral_followups",
        "schedule": crontab(
            hour=settings.SCHEDULER_DAILY_REFERRAL_HOUR_UTC,
            minute=settings.SCHEDULER_DAILY_REFERRAL_MINUTE_UTC,
        ),
    },
}
