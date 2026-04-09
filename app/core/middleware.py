"""
Application middleware: request logging and rate limiting.
"""

import time
from collections import defaultdict, deque
from typing import Deque
from uuid import uuid4

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import get_settings
from app.core.security import decode_token
from app.core.logging import get_logger
from app.core.database import db
from app.models import User
from app.services.quota_service import QuotaAction, QuotaService

logger = get_logger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Logs every request with latency and request id."""

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = str(uuid4())
        request.state.request_id = request_id
        start = time.perf_counter()

        try:
            response = await call_next(request)
        except Exception:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.exception(
                "request_failed method=%s path=%s request_id=%s duration_ms=%s",
                request.method,
                request.url.path,
                request_id,
                duration_ms,
            )
            raise

        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request_completed method=%s path=%s status=%s request_id=%s duration_ms=%s",
            request.method,
            request.url.path,
            response.status_code,
            request_id,
            duration_ms,
        )
        return response


class InMemoryRateLimitMiddleware(BaseHTTPMiddleware):
    """
    In-memory rate limiter to keep API rate-limiting ready.
    Use Redis-based limiting in horizontally scaled deployments.
    """

    def __init__(self, app):
        super().__init__(app)
        settings = get_settings()
        self.limit = settings.RATE_LIMIT_REQUESTS
        self.window_seconds = settings.RATE_LIMIT_WINDOW_SECONDS
        self._events: dict[str, Deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next) -> Response:
        key = self._client_key(request)
        now = time.monotonic()
        bucket = self._events[key]

        while bucket and now - bucket[0] > self.window_seconds:
            bucket.popleft()

        if len(bucket) >= self.limit:
            retry_after = int(self.window_seconds - (now - bucket[0])) if bucket else 0
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded",
                    "request_id": getattr(request.state, "request_id", None),
                },
                headers={"Retry-After": str(max(retry_after, 1))},
            )

        bucket.append(now)
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self.limit)
        response.headers["X-RateLimit-Remaining"] = str(max(self.limit - len(bucket), 0))
        return response

    @staticmethod
    def _client_key(request: Request) -> str:
        # Basic per-IP key; can be extended to include authenticated user id.
        if request.client and request.client.host:
            return request.client.host
        return "unknown"


class QuotaEnforcementMiddleware(BaseHTTPMiddleware):
    """Checks plan quotas before discovery and auto-apply endpoints."""

    _ACTION_ROUTES: dict[tuple[str, str], QuotaAction] = {
        ("POST", "/api/v1/agents/discover"): QuotaAction.DISCOVERY,
        ("POST", "/api/v1/agents/auto-apply"): QuotaAction.AUTO_APPLY,
        ("POST", "/api/v1/agents/apply/auto"): QuotaAction.AUTO_APPLY,
    }

    async def dispatch(self, request: Request, call_next) -> Response:
        action = self._resolve_action(request)
        if action is None:
            return await call_next(request)

        auth_header = request.headers.get("authorization", "")
        token = self._extract_bearer_token(auth_header)
        if not token:
            return await call_next(request)

        token_data = decode_token(token, token_type="access")
        if token_data is None:
            return await call_next(request)

        async for session in db.get_session():
            user = await session.get(User, token_data.sub)
            if user is None or not user.is_active:
                break
            has_quota, remaining = await QuotaService.has_quota(session, user, action)
            if has_quota:
                break
            detail = (
                "Discovery quota exceeded for today."
                if action == QuotaAction.DISCOVERY
                else "Auto-apply quota exceeded for today."
            )
            return JSONResponse(
                status_code=429,
                content={
                    "detail": detail,
                    "quota": {
                        "plan": QuotaService.normalize_plan(user.subscription_plan),
                        "action": action.value,
                        "remaining": remaining,
                    },
                    "request_id": getattr(request.state, "request_id", None),
                },
            )
        return await call_next(request)

    @staticmethod
    def _resolve_action(request: Request) -> QuotaAction | None:
        method = request.method.upper()
        path = request.url.path.rstrip("/") or "/"
        return QuotaEnforcementMiddleware._ACTION_ROUTES.get((method, path))

    @staticmethod
    def _extract_bearer_token(auth_header: str) -> str | None:
        if not auth_header:
            return None
        parts = auth_header.strip().split(" ", 1)
        if len(parts) != 2:
            return None
        scheme, token = parts
        if scheme.lower() != "bearer" or not token:
            return None
        return token
