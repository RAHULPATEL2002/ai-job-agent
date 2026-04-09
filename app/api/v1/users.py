"""
User authentication routes.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db_session
from app.models import User
from app.schemas.user import AuthResponse, UserCreate, UserLogin, UserResponse, UserUpdate
from app.services.auth_service import AuthService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserCreate,
    session: AsyncSession = Depends(get_db_session),
) -> AuthResponse:
    """Register a new user and issue auth tokens."""
    try:
        user = await AuthService.register_user(session, user_data)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already registered",
            )

        tokens = AuthService.create_user_tokens(str(user.id))
        return AuthResponse(
            access_token=tokens.access_token,
            refresh_token=tokens.refresh_token,
            token_type=tokens.token_type,
            user=UserResponse.model_validate(user, from_attributes=True),
        )
    except HTTPException:
        raise
    except Exception as exc:
        await session.rollback()
        logger.exception("registration_error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed",
        ) from exc


@router.post("/login", response_model=AuthResponse)
async def login(
    credentials: UserLogin,
    session: AsyncSession = Depends(get_db_session),
) -> AuthResponse:
    """Login user and return token pair + user profile."""
    try:
        user = await AuthService.login_user(session, credentials)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
            )

        tokens = AuthService.create_user_tokens(str(user.id))
        return AuthResponse(
            access_token=tokens.access_token,
            refresh_token=tokens.refresh_token,
            token_type=tokens.token_type,
            user=UserResponse.model_validate(user, from_attributes=True),
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("login_error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login failed",
        ) from exc


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    """Get current user profile."""
    return UserResponse.model_validate(current_user, from_attributes=True)


@router.put("/me", response_model=UserResponse)
async def update_profile(
    update_data: UserUpdate,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    """Update current user profile."""
    try:
        user = await AuthService.update_user_profile(session, current_user, update_data)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already in use",
            )
        return UserResponse.model_validate(user, from_attributes=True)
    except HTTPException:
        raise
    except Exception as exc:
        await session.rollback()
        logger.exception("profile_update_error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Update failed",
        ) from exc
