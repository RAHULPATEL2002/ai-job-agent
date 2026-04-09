"""
Resume management routes.
"""

import logging
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db_session
from app.models import User
from app.schemas.resume import ResumeResponse, ResumeUpdate, ResumeUploadResponse
from app.services.resume_service import ResumeService
from app.workers.tasks.resume_tasks import generate_resume_embedding_task

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/resumes", tags=["resumes"])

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
    """Backward-compatible upload endpoint mirroring /resume/upload behavior."""
    try:
        file_bytes = await file.read()
        file_name = _validate_upload(file, len(file_bytes))
        resume_text = await ResumeService.extract_resume_text(file_name, file_bytes)
        resume = await ResumeService.upsert_user_resume(
            session,
            user_id=current_user.id,
            file_name=file_name,
            resume_text=resume_text,
            experience_years=experience_years,
        )
        task = generate_resume_embedding_task.delay(str(resume.id), limit=20)
        return ResumeUploadResponse(
            resume_id=resume.id,
            file_name=resume.file_name,
            processing_status="processing",
            task_id=task.id,
            message="Resume uploaded. Embedding and matching are in progress.",
        )
    except ValueError as exc:
        detail = str(exc)
        status_code = (
            status.HTTP_408_REQUEST_TIMEOUT
            if "timed out" in detail.lower()
            else status.HTTP_422_UNPROCESSABLE_ENTITY
        )
        raise HTTPException(status_code=status_code, detail=detail) from exc
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("resume_upload_error user_id=%s", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Upload failed",
        ) from exc


@router.get("", response_model=List[ResumeResponse])
async def get_resumes(
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> List[ResumeResponse]:
    """Get all resumes for current user."""
    resumes = await ResumeService.get_user_resumes(session, current_user.id)
    return [ResumeResponse.model_validate(item, from_attributes=True) for item in resumes]


@router.get("/{resume_id}", response_model=ResumeResponse)
async def get_resume(
    resume_id: UUID,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> ResumeResponse:
    """Get resume by id."""
    resume = await ResumeService.get_resume(session, resume_id, current_user.id)
    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found",
        )
    return ResumeResponse.model_validate(resume, from_attributes=True)


@router.put("/{resume_id}", response_model=ResumeResponse)
async def update_resume(
    resume_id: UUID,
    update_data: ResumeUpdate,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> ResumeResponse:
    """Update resume metadata."""
    resume = await ResumeService.update_resume(
        session=session,
        resume_id=resume_id,
        user_id=current_user.id,
        update_data=update_data,
    )
    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found",
        )
    return ResumeResponse.model_validate(resume, from_attributes=True)


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resume(
    resume_id: UUID,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
):
    """Delete resume."""
    success = await ResumeService.delete_resume(session, resume_id, current_user.id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found",
        )
