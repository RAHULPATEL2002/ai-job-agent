"""
Singular resume endpoints for upload + async match retrieval.
"""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db_session
from app.models import User
from app.schemas.resume import ResumeMatchItem, ResumeMatchResponse, ResumeUploadResponse
from app.services.resume_matching_service import ResumeMatchingService
from app.services.resume_service import ResumeService
from app.workers.tasks.resume_tasks import generate_resume_embedding_task

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/resume", tags=["resume"])

MAX_RESUME_FILE_SIZE = 5 * 1024 * 1024  # 5MB
ALLOWED_EXTENSIONS = {"pdf", "docx"}
ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _validate_upload(file: UploadFile, file_size: int) -> str:
    file_name = file.filename or ""
    extension = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Invalid file format. Only PDF and DOCX are supported.",
        )

    if file.content_type and file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Invalid content type. Only PDF and DOCX are supported.",
        )

    if file_size > MAX_RESUME_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File too large. Maximum file size is 5MB.",
        )

    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    return file_name


@router.post("/upload", response_model=ResumeUploadResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_resume(
    file: UploadFile = File(...),
    experience_years: int = 0,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> ResumeUploadResponse:
    """
    Upload resume, extract text, persist record, and enqueue async embedding generation.
    """
    try:
        file_bytes = await file.read()
        file_name = _validate_upload(file, len(file_bytes))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid upload payload: {exc}",
        ) from exc

    try:
        resume_text = await ResumeService.extract_resume_text(file_name, file_bytes)
        resume = await ResumeService.upsert_user_resume(
            session,
            user_id=current_user.id,
            file_name=file_name,
            resume_text=resume_text,
            experience_years=experience_years,
        )
    except ValueError as exc:
        detail = str(exc)
        status_code = (
            status.HTTP_408_REQUEST_TIMEOUT
            if "timed out" in detail.lower()
            else status.HTTP_422_UNPROCESSABLE_ENTITY
        )
        raise HTTPException(status_code=status_code, detail=detail) from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception("resume_upload_db_failure user_id=%s", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to store resume.",
        ) from exc

    try:
        task = generate_resume_embedding_task.delay(str(resume.id), limit=20)
        return ResumeUploadResponse(
            resume_id=resume.id,
            file_name=resume.file_name,
            processing_status="processing",
            task_id=task.id,
            message="Resume uploaded. Embedding and matching are in progress.",
        )
    except Exception:  # noqa: BLE001
        logger.exception("resume_embedding_task_dispatch_failed resume_id=%s", resume.id)
        # Fallback for local/dev if Celery is unavailable.
        try:
            await ResumeService.complete_resume_embedding_and_match(
                session,
                resume_id=resume.id,
                limit=20,
            )
            return ResumeUploadResponse(
                resume_id=resume.id,
                file_name=resume.file_name,
                processing_status="completed",
                task_id=None,
                message="Resume uploaded and processed synchronously.",
            )
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Embedding generation failed: {exc}",
            ) from exc


@router.get("/{resume_id}/matches", response_model=ResumeMatchResponse)
async def get_resume_matches(
    resume_id: UUID,
    limit: int = 20,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> ResumeMatchResponse:
    """Poll resume processing status and return top semantic matches when ready."""
    resume = await ResumeService.get_resume(session, resume_id, current_user.id)
    if resume is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")

    if resume.processing_status == "failed":
        return ResumeMatchResponse(
            resume_id=resume.id,
            processing_status="failed",
            processing_error=resume.processing_error,
            matches=[],
        )

    if resume.processing_status != "completed" or resume.resume_embedding is None:
        return ResumeMatchResponse(
            resume_id=resume.id,
            processing_status="processing",
            processing_error=None,
            matches=[],
        )

    matches = await ResumeMatchingService.match_jobs_for_resume(
        session,
        resume_embedding=resume.resume_embedding,
        user_id=current_user.id,
        limit=limit,
    )
    return ResumeMatchResponse(
        resume_id=resume.id,
        processing_status="completed",
        processing_error=None,
        matches=[ResumeMatchItem(**item) for item in matches],
    )
