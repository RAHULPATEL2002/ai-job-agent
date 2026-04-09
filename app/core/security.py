"""
Security utilities: JWT, password hashing, OAuth-ready structure.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional, Any
import uuid

from pydantic import BaseModel
from passlib.context import CryptContext
from jose import JWTError, jwt

from app.core.config import get_settings


# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class TokenData(BaseModel):
    """JWT token payload."""
    sub: str  # user_id
    exp: int  # expiration time
    iat: int  # issued at
    type: str  # "access" or "refresh"


class TokenResponse(BaseModel):
    """Token response model."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


def hash_password(password: str) -> str:
    """Hash password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against hash."""
    return pwd_context.verify(plain_password, hashed_password)


def create_token(
    data: dict,
    token_type: str = "access",
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create JWT token."""
    settings = get_settings()

    to_encode = data.copy()
    now = datetime.now(timezone.utc)

    if expires_delta:
        expire = now + expires_delta
    else:
        if token_type == "access":
            expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        elif token_type == "refresh":
            expire = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        else:
            expire = now + timedelta(hours=1)

    to_encode.update({
        "exp": int(expire.timestamp()),
        "iat": int(now.timestamp()),
        "type": token_type,
    })

    encoded_jwt = jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    return encoded_jwt


def decode_token(token: str, token_type: str = "access") -> Optional[TokenData]:
    """Decode and verify JWT token."""
    settings = get_settings()

    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
        
        # Verify token type
        if payload.get("type") != token_type:
            return None

        user_id: str = payload.get("sub")
        if user_id is None:
            return None

        return TokenData(
            sub=user_id,
            exp=payload.get("exp"),
            iat=payload.get("iat"),
            type=payload.get("type"),
        )
    except JWTError:
        return None


def create_access_token(user_id: str) -> str:
    """Create access token for user."""
    return create_token({"sub": str(user_id)}, token_type="access")


def create_refresh_token(user_id: str) -> str:
    """Create refresh token for user."""
    return create_token({"sub": str(user_id)}, token_type="refresh")


def create_token_pair(user_id: str) -> TokenResponse:
    """Create access and refresh token pair."""
    return TokenResponse(
        access_token=create_access_token(user_id),
        refresh_token=create_refresh_token(user_id),
    )


def generate_password() -> str:
    """Generate random password for OAuth providers."""
    return str(uuid.uuid4())
