"""
Agent routes: AI agent orchestration.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db_session
from app.agents.job_search_agent import JobSearchAgent
from app.agents.resume_agent import ResumeAnalysisAgent
from app.models import User
from app.services.agent_run_service import AgentRunService
from app.services.resume_matching_service import ResumeMatchingService
from app.services.resume_service import ResumeService
from app.workers.tasks.resume_tasks import generate_resume_embedding_task
from app.workers.tasks.automation_tasks import run_auto_apply, run_job_discovery

router = APIRouter(prefix="/agents", tags=["agents"])


class ResumeAgentRequest(BaseModel):
    resume_id: UUID


class AutoApplyRequest(BaseModel):
    resume_id: UUID
    max_applications: int = Field(default=10, ge=1, le=50)
    mode: str = Field(default="assisted", pattern="^(assisted|fully_auto)$")


class DiscoverRequest(BaseModel):
    keyword: str = Field(..., min_length=2, max_length=255)
    location: str = Field(..., min_length=1, max_length=255)
    experience_level: str | None = Field(default=None, max_length=100)
    remote_preference: bool | None = None


class AutoApplyModeRequest(BaseModel):
    threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    max_applications: int | None = Field(default=None, ge=1, le=100)
    mode: str = Field(default="assisted", pattern="^(assisted|fully_auto)$")


@router.post("/resume/analyze", status_code=status.HTTP_202_ACCEPTED)
async def analyze_resume(
    payload: ResumeAgentRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Analyze resume text and return recommendations + preview matches."""
    resume = await ResumeService.get_resume(session, payload.resume_id, current_user.id)
    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found",
        )

    analysis = await ResumeAnalysisAgent().analyze(resume.resume_text, current_user.id)
    if resume.resume_embedding is None or resume.processing_status != "completed":
        task = generate_resume_embedding_task.delay(str(resume.id), limit=20)
        return {
            "status": "processing",
            "message": "Resume analysis completed. Embedding generation is in progress.",
            "resume_id": str(payload.resume_id),
            "task_id": task.id,
            "analysis": analysis,
            "match_preview": [],
        }

    preview_matches = await ResumeMatchingService.match_jobs_for_resume(
        session=session,
        resume_embedding=resume.resume_embedding,
        user_id=current_user.id,
        limit=10,
    )
    return {
        "status": "completed",
        "message": "Resume analysis completed",
        "resume_id": str(payload.resume_id),
        "analysis": analysis,
        "match_preview": preview_matches,
    }


@router.post("/jobs/search", status_code=status.HTTP_202_ACCEPTED)
async def search_and_match_jobs(
    payload: ResumeAgentRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Search and rank jobs for the selected resume."""
    resume = await ResumeService.get_resume(session, payload.resume_id, current_user.id)
    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found",
        )

    if resume.resume_embedding is None or resume.processing_status != "completed":
        task = generate_resume_embedding_task.delay(str(resume.id), limit=20)
        return {
            "status": "processing",
            "message": "Resume embedding is being generated. Retry shortly.",
            "resume_id": str(payload.resume_id),
            "task_id": task.id,
            "matches": [],
        }

    matches = await JobSearchAgent(session).search_and_rank(
        user_id=current_user.id,
        resume_embedding=resume.resume_embedding,
        filters={"limit": 25, "resume_text": resume.resume_text},
    )
    return {
        "status": "completed",
        "message": "Job search completed",
        "resume_id": str(payload.resume_id),
        "count": len(matches),
        "matches": matches,
    }


@router.post("/apply/auto", status_code=status.HTTP_202_ACCEPTED)
async def auto_apply_to_jobs(
    payload: AutoApplyRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Backward-compatible auto-apply endpoint."""
    run = await AgentRunService.create_run(
        session=session,
        user_id=current_user.id,
        agent_type="auto_apply",
        summary_payload={
            "source": "legacy_apply_auto_endpoint",
            "resume_id": str(payload.resume_id),
            "max_applications": payload.max_applications,
            "status": "queued",
        },
    )
    task = run_auto_apply.delay(
        user_id=str(current_user.id),
        max_applications=payload.max_applications,
        mode=payload.mode,
        agent_run_id=str(run.id),
    )
    await AgentRunService.update_summary(
        session=session,
        run_id=run.id,
        user_id=current_user.id,
        summary_payload={
            "source": "legacy_apply_auto_endpoint",
            "resume_id": str(payload.resume_id),
            "max_applications": payload.max_applications,
            "mode": payload.mode,
            "task_id": task.id,
            "status": "queued",
        },
    )
    return {
        "status": "queued",
        "message": "Auto-apply task queued",
        "task_id": task.id,
        "agent_run_id": str(run.id),
        "max_applications": payload.max_applications,
        "mode": payload.mode,
    }


@router.post("/discover", status_code=status.HTTP_202_ACCEPTED)
async def discover_jobs(
    payload: DiscoverRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Queue autonomous multi-source job discovery."""
    try:
        run = await AgentRunService.create_run(
            session=session,
            user_id=current_user.id,
            agent_type="job_discovery",
            summary_payload={
                "keyword": payload.keyword,
                "location": payload.location,
                "experience_level": payload.experience_level,
                "remote_preference": payload.remote_preference,
                "status": "queued",
            },
        )
        task = run_job_discovery.delay(
            user_id=str(current_user.id),
            keyword=payload.keyword,
            location=payload.location,
            experience_level=payload.experience_level,
            remote_preference=payload.remote_preference,
            agent_run_id=str(run.id),
        )
        await AgentRunService.update_summary(
            session=session,
            run_id=run.id,
            user_id=current_user.id,
            summary_payload={
                "keyword": payload.keyword,
                "location": payload.location,
                "experience_level": payload.experience_level,
                "remote_preference": payload.remote_preference,
                "task_id": task.id,
                "status": "queued",
            },
        )
        return {
            "status": "queued",
            "task_id": task.id,
            "agent_run_id": str(run.id),
        }
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Failed to queue discovery: {exc}") from exc


@router.post("/auto-apply", status_code=status.HTTP_202_ACCEPTED)
async def run_auto_apply_mode(
    payload: AutoApplyModeRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Queue autonomous auto-apply workflow for current user."""
    try:
        run = await AgentRunService.create_run(
            session=session,
            user_id=current_user.id,
            agent_type="auto_apply",
            summary_payload={
                "threshold": payload.threshold,
                "max_applications": payload.max_applications,
                "mode": payload.mode,
                "status": "queued",
            },
        )
        task = run_auto_apply.delay(
            user_id=str(current_user.id),
            threshold=payload.threshold,
            max_applications=payload.max_applications,
            mode=payload.mode,
            agent_run_id=str(run.id),
        )
        await AgentRunService.update_summary(
            session=session,
            run_id=run.id,
            user_id=current_user.id,
            summary_payload={
                "threshold": payload.threshold,
                "max_applications": payload.max_applications,
                "mode": payload.mode,
                "task_id": task.id,
                "status": "queued",
            },
        )
        return {
            "status": "queued",
            "task_id": task.id,
            "agent_run_id": str(run.id),
        }
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Failed to queue auto-apply: {exc}") from exc


@router.post("/followup/send", status_code=status.HTTP_202_ACCEPTED)
async def send_followup_emails(
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Queue tracked referral follow-up task."""
    from app.workers.tasks.automation_tasks import run_referral_followups

    run = await AgentRunService.create_run(
        session=session,
        user_id=current_user.id,
        agent_type="referral_followup",
        summary_payload={"status": "queued"},
    )
    task = run_referral_followups.delay(agent_run_id=str(run.id))
    await AgentRunService.update_summary(
        session=session,
        run_id=run.id,
        user_id=current_user.id,
        summary_payload={"task_id": task.id, "status": "queued"},
    )
    return {
        "status": "queued",
        "message": "Referral follow-up task queued",
        "task_id": task.id,
        "agent_run_id": str(run.id),
    }
