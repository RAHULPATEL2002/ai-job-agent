"""
Celery task package.
"""

from app.workers.tasks.core_tasks import (
    analyze_resume,
    auto_apply,
    debug_test_task,
    match_jobs_for_user,
    recalculate_all_matches,
    send_followup_emails,
)
from app.workers.tasks.automation_tasks import (
    run_auto_apply,
    run_job_discovery,
    run_referral_followups,
)
from app.workers.tasks.discovery_tasks import run_periodic_discovery
from app.workers.tasks.job_tasks import (
    backfill_job_embeddings_task,
    fetch_and_ingest_jobs,
    ingest_jobs_task,
    run_ingestion_pipeline,
    scrape_jobs,
)
from app.workers.tasks.scheduler_tasks import (
    schedule_daily_job_discovery,
    schedule_daily_referral_followups,
    schedule_weekly_resume_reanalysis,
)
from app.workers.tasks.resume_tasks import generate_resume_embedding_task

__all__ = [
    "analyze_resume",
    "auto_apply",
    "debug_test_task",
    "match_jobs_for_user",
    "recalculate_all_matches",
    "send_followup_emails",
    "run_job_discovery",
    "run_auto_apply",
    "run_referral_followups",
    "run_periodic_discovery",
    "ingest_jobs_task",
    "run_ingestion_pipeline",
    "backfill_job_embeddings_task",
    "fetch_and_ingest_jobs",
    "scrape_jobs",
    "schedule_daily_job_discovery",
    "schedule_weekly_resume_reanalysis",
    "schedule_daily_referral_followups",
    "generate_resume_embedding_task",
]
