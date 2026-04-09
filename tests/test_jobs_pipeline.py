from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI

from app.api.dependencies import get_current_user, get_db_session
from app.api.v1.jobs import router as jobs_router
from app.models import Job
from app.repositories.job_repository import JobRepository
from app.services.job_matching_service import JobMatchingService


def _build_test_app() -> FastAPI:
    app = FastAPI()
    app.include_router(jobs_router, prefix="/api/v1")
    return app


def _dummy_user() -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid4(),
        total_experience_years=1,
        internship_only=False,
        is_student=False,
        preferred_cities=[],
        expected_salary_inr=None,
    )


def _make_job(index: int, *, country: str | None, embedding: list[float] | None = None) -> Job:
    now = datetime.now(timezone.utc)
    return Job(
        id=uuid4(),
        source_id=uuid4(),
        source_name="Naukri",
        title=f"Backend Engineer {index}",
        company=f"Company {index}",
        location="Bengaluru" if country == "India" else None,
        description="FastAPI SQLAlchemy Redis Celery role",
        job_url=f"https://example.com/jobs/{index}",
        external_id=f"ext-{index}",
        employment_type="Full-time",
        salary_range=None,
        salary_min_inr=None,
        salary_max_inr=None,
        posted_at=now,
        search_keyword="backend",
        search_location="bengaluru",
        job_country=country,
        job_city=None,
        experience_min=None,
        experience_max=None,
        is_internship=False,
        is_fresher_friendly=False,
        is_verified_job=False,
        is_india_focused=(country == "India"),
        is_india_job=(country == "India") if country is not None else False,
        is_verified_company=False,
        ats_platform=None,
        company_reputation_score=0.5,
        discovered_at=now,
        skill_match_score=0.3,
        embedding=embedding,
        is_active=True,
        created_at=now,
        updated_at=now,
    )


@pytest.mark.asyncio
async def test_jobs_recent_returns_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _build_test_app()

    async def _override_db():
        yield object()

    async def _recent(_session, *, limit: int = 20):
        jobs = [
            _make_job(1, country="India"),
            _make_job(2, country=None),
            _make_job(3, country="India"),
        ]
        return jobs[:limit]

    app.dependency_overrides[get_current_user] = lambda: _dummy_user()
    app.dependency_overrides[get_db_session] = _override_db
    monkeypatch.setattr(JobRepository, "get_recent_jobs", staticmethod(_recent))

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/api/v1/jobs/recent")
        assert response.status_code == 200
        payload = response.json()
        assert len(payload) == 3
        assert payload[0]["title"].startswith("Backend Engineer")
        assert "job_country" in payload[0]


@pytest.mark.asyncio
async def test_jobs_match_returns_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _build_test_app()

    async def _override_db():
        yield object()

    now = datetime.now(timezone.utc)

    async def _matches(*, session, resume_text, user, limit, internship_mode):  # noqa: ANN001
        return [
            {
                "id": str(uuid4()),
                "source_id": str(uuid4()),
                "source_name": "Naukri",
                "title": "Software Engineer",
                "company": "Acme",
                "location": "Bengaluru",
                "description": "Backend role",
                "job_url": "https://example.com/jobs/1",
                "external_id": "a1",
                "employment_type": "Full-time",
                "salary_range": None,
                "salary_min_inr": None,
                "salary_max_inr": None,
                "posted_at": now.isoformat(),
                "search_keyword": "software",
                "search_location": "bengaluru",
                "job_country": "India",
                "job_city": "Bengaluru",
                "experience_min": None,
                "experience_max": None,
                "is_internship": False,
                "is_fresher_friendly": True,
                "is_verified_job": False,
                "is_india_focused": True,
                "is_india_job": True,
                "is_verified_company": False,
                "ats_platform": None,
                "ats_supported": None,
                "company_reputation_score": 0.5,
                "discovered_at": now.isoformat(),
                "skill_match_score": 0.3,
                "created_at": now.isoformat(),
                "updated_at": now.isoformat(),
                "similarity_score": 0.61,
                "match_score": 0.61,
                "final_score": 0.61,
                "embedding": [0.1, 0.2, 0.3],
            }
        ][:limit]

    app.dependency_overrides[get_current_user] = lambda: _dummy_user()
    app.dependency_overrides[get_db_session] = _override_db
    monkeypatch.setattr(JobMatchingService, "find_matches", staticmethod(_matches))

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post(
            "/api/v1/jobs/match",
            json={"resume_text": "python fastapi redis", "limit": 10},
        )
        assert response.status_code == 200
        payload = response.json()
        assert len(payload["matches"]) == 1
        job = payload["matches"][0]["job"]
        assert job["title"] == "Software Engineer"
        assert "embedding" in job
        assert "ats_supported" in job


@pytest.mark.asyncio
async def test_matching_service_fallback_returns_jobs(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _embedding(_: str) -> list[float]:
        return [0.01] * 1536

    async def _semantic(session, *, query_embedding, limit, internship_mode):  # noqa: ANN001
        # below threshold (<5) should trigger fallback
        return [
            {"id": "s1", "title": "Semantic 1", "similarity_score": 0.8},
            {"id": "s2", "title": "Semantic 2", "similarity_score": 0.7},
        ]

    fallback_jobs = [
        {
            "id": "f1",
            "title": "Recent 1",
            "company": "A",
            "location": None,
            "job_country": None,
            "match_score": 0.2,
            "similarity_score": 0.0,
            "final_score": 0.2,
            "ats_platform": None,
            "ats_supported": None,
            "is_verified_company": None,
            "embedding": None,
        },
        {
            "id": "f2",
            "title": "Recent 2",
            "company": "B",
            "location": "Pune",
            "job_country": "India",
            "match_score": 0.3,
            "similarity_score": 0.0,
            "final_score": 0.3,
            "ats_platform": "lever",
            "ats_supported": True,
            "is_verified_company": False,
            "embedding": None,
        },
        {
            "id": "f3",
            "title": "Recent 3",
            "company": "C",
            "location": "Hyderabad",
            "job_country": "India",
            "match_score": 0.4,
            "similarity_score": 0.0,
            "final_score": 0.4,
            "ats_platform": None,
            "ats_supported": None,
            "is_verified_company": None,
            "embedding": None,
        },
    ]

    async def _fallback(session, *, limit, internship_mode):  # noqa: ANN001
        return fallback_jobs[:limit]

    monkeypatch.setattr("app.services.job_matching_service.generate_embedding", _embedding)
    monkeypatch.setattr(JobMatchingService, "_semantic_vector_search", staticmethod(_semantic))
    monkeypatch.setattr(JobMatchingService, "_fallback_recent_jobs", staticmethod(_fallback))

    results = await JobMatchingService.find_matches(
        session=object(),  # not used due monkeypatch
        resume_text="software engineer fastapi",
        user=_dummy_user(),
        limit=10,
        internship_mode=False,
    )
    assert len(results) == 3
    assert results[0]["id"] == "f1"


@pytest.mark.asyncio
async def test_matching_service_embedding_failure_uses_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _embedding(_: str) -> list[float]:
        raise RuntimeError("embedding provider unavailable")

    async def _fallback(session, *, limit, internship_mode):  # noqa: ANN001
        return [
            {
                "id": "f9",
                "title": "Fallback Job",
                "company": "Fallback Co",
                "location": None,
                "job_country": None,
                "match_score": 0.25,
                "similarity_score": 0.0,
                "final_score": 0.25,
                "ats_platform": None,
                "ats_supported": None,
                "is_verified_company": None,
                "embedding": None,
            }
        ][:limit]

    monkeypatch.setattr("app.services.job_matching_service.generate_embedding", _embedding)
    monkeypatch.setattr(JobMatchingService, "_fallback_recent_jobs", staticmethod(_fallback))

    results = await JobMatchingService.find_matches(
        session=object(),
        resume_text="machine learning",
        user=_dummy_user(),
        limit=10,
        internship_mode=False,
    )
    assert len(results) == 1
    assert results[0]["id"] == "f9"
