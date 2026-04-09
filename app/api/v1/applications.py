"""
Application tracking routes.
"""

import logging
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db_session
from app.models import User
from app.schemas.application import (
    ApplicationCreate,
    ApplicationList,
    ApplicationResponse,
    ApplicationStatusUpdate,
)
from app.services.application_service import ApplicationService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/applications", tags=["applications"])


@router.post("", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
async def apply_to_job(
    apply_data: ApplicationCreate,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> ApplicationResponse:
    """Create an application entry."""
    try:
        application = await ApplicationService.apply_to_job(
            session=session,
            user_id=current_user.id,
            apply_data=apply_data,
        )
        if application is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Application creation failed",
            )
        payload = await ApplicationService.get_application(
            session=session,
            application_id=application.id,
            user_id=current_user.id,
        )
        if payload is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Created application could not be loaded",
            )
        return ApplicationResponse.model_validate(payload)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("apply_to_job_error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Application failed",
        ) from exc


@router.get("", response_model=List[ApplicationList])
async def get_applications(
    status_filter: str | None = Query(default=None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> List[ApplicationList]:
    """Get the authenticated user's applications."""
    applications = await ApplicationService.get_user_applications(
        session=session,
        user_id=current_user.id,
        status=status_filter,
        skip=skip,
        limit=limit,
    )
    return [ApplicationList.model_validate(item) for item in applications]


@router.get("/stats/summary", status_code=status.HTTP_200_OK)
async def get_application_stats(
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Get application statistics."""
    return await ApplicationService.get_application_stats(session, current_user.id)


@router.get("/{application_id}", response_model=ApplicationResponse)
async def get_application(
    application_id: UUID,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> ApplicationResponse:
    """Get an application by ID."""
    application = await ApplicationService.get_application(
        session=session,
        application_id=application_id,
        user_id=current_user.id,
    )
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found",
        )
    return ApplicationResponse.model_validate(application)


@router.patch("/{application_id}/status", response_model=ApplicationResponse)
async def update_application_status(
    application_id: UUID,
    update_data: ApplicationStatusUpdate,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> ApplicationResponse:
    """Update application status."""
    try:
        application = await ApplicationService.update_application_status(
            session=session,
            application_id=application_id,
            user_id=current_user.id,
            update_data=update_data,
        )
        if application is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Application not found",
            )
        payload = await ApplicationService.get_application(
            session=session,
            application_id=application.id,
            user_id=current_user.id,
        )
        if payload is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Application not found",
            )
        return ApplicationResponse.model_validate(payload)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("application_status_update_error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Update failed",
        ) from exc


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_application(
    application_id: UUID,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
):
    """Delete an application."""
    success = await ApplicationService.delete_application(
        session=session,
        application_id=application_id,
        user_id=current_user.id,
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found",
        )
