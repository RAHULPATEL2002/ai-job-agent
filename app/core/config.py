"""
Application configuration and environment validation.
"""

from functools import lru_cache
from secrets import token_urlsafe
from typing import Any

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Main application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="ignore",
    )

    # App
    APP_NAME: str = "Job Automation SaaS"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "development"  # development | staging | production | test

    # Database
    DATABASE_URL: str = Field(..., alias="DATABASE_URL")
    DATABASE_ECHO: bool = False
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20
    DATABASE_POOL_TIMEOUT: int = 30
    DATABASE_POOL_RECYCLE: int = 3600

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # JWT & Security
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # OpenAI
    OPENAI_API_KEY: str | None = None
    OPENAI_MODEL: str = "gpt-4o-mini"
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_DIMENSION: int = 1536

    # File Upload
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE: int = 50 * 1024 * 1024  # 50MB
    ALLOWED_EXTENSIONS: set[str] = {"pdf", "docx", "txt"}

    # Celery
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND_URL: str = "redis://localhost:6379/2"
    JOB_FETCH_INTERVAL_MINUTES: int = 15
    JOB_SOURCE_FETCH_TIMEOUT_SECONDS: int = 45
    JOB_QUALITY_MAX_AGE_DAYS: int = 120
    JOB_DEACTIVATE_DAYS: int = 120
    JOB_INGEST_SYNC_EMBEDDING: bool = False
    JOB_EMBEDDING_BACKFILL_BATCH_SIZE: int = 300
    JOB_EMBEDDING_BACKFILL_CONCURRENCY: int = 8
    PLAYWRIGHT_HEADLESS: bool = True
    PLAYWRIGHT_PROXY_SERVER: str | None = None
    CAREER_SCRAPER_TIMEOUT_MS: int = 45000
    CAREER_PAGE_URLS: list[str] = []
    CAREER_PAGE_URLS_FILE: str = "app/data/career_urls.txt"
    CAREER_SCRAPER_CONCURRENCY: int = 20
    CAREER_SCRAPER_MAX_URLS_PER_RUN: int = 2000
    CAREER_SCRAPER_USE_PLAYWRIGHT_FALLBACK: bool = False
    CAREER_SCRAPER_HTTP_TIMEOUT_SECONDS: int = 20
    CAREER_SCRAPER_DISCOVER_ATS_LINKS: bool = True

    # External Job APIs
    ADZUNA_APP_ID: str | None = None
    ADZUNA_APP_KEY: str | None = None
    ADZUNA_COUNTRY: str = "in"
    ADZUNA_RESULTS_PER_PAGE: int = 50
    ADZUNA_MAX_PAGES: int = 2

    RAPIDAPI_KEY: str | None = None
    RAPIDAPI_JSEARCH_HOST: str = "jsearch.p.rapidapi.com"
    RAPIDAPI_JSEARCH_MAX_PAGES: int = 1

    ARBEITNOW_API_URL: str = "https://www.arbeitnow.com/api/job-board-api"
    ARBEITNOW_MAX_PAGES: int = 2
    REMOTIVE_API_URL: str = "https://remotive.com/api/remote-jobs"
    INTERNSHALA_RSS_URL: str = "https://internshala.com/internships/rss"
    INTERNSHALA_MAX_PAGES: int = 25
    INTERNSHALA_QUERY_TERMS: list[str] = [
        "software-development",
        "python",
        "machine-learning",
        "data-science",
        "web-development",
        "backend-development",
        "frontend-development",
        "full-stack-development",
        "devops",
        "cloud-computing",
        "data-engineering",
        "ai",
        "cyber-security",
        "java",
        "react",
        "nodejs",
        "django",
        "flask",
        "artificial-intelligence",
        "data-analytics",
        "mobile-app-development",
        "software-testing",
        "cybersecurity",
        "product-management",
        "computer-vision",
        "deep-learning",
        "nlp",
        "web3-blockchain",
    ]
    SERPAPI_API_KEY: str | None = None
    SERPAPI_MAX_PAGES: int = 2
    SERPAPI_QUERY_TERMS: list[str] = [
        "software engineer",
        "machine learning engineer",
        "data analyst",
        "data scientist",
        "python developer",
        "backend developer",
        "frontend developer",
        "internship software",
        "fresher developer",
    ]
    SERPAPI_CITIES: list[str] = [
        "Bengaluru",
        "Hyderabad",
        "Pune",
        "Mumbai",
        "Delhi NCR",
        "Chennai",
        "Gurgaon",
        "Noida",
    ]

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_JSON: bool = True

    # Discovery Agent
    DISCOVERY_QUERIES: list[str] = [
        "Software Engineer|Bengaluru",
        "Internship|Hyderabad",
        "Fresher Developer|Pune",
    ]
    DISCOVERY_TIMEOUT_MS: int = 30000
    DISCOVERY_RATE_LIMIT_DELAY_SECONDS: float = 1.0
    DISCOVERY_MAX_LISTINGS_PER_AGENT: int = 25
    DISCOVERY_BROWSER_HEADLESS: bool = True
    DISCOVERY_DEFAULT_EXPERIENCE_LEVEL: str = "mid"
    DISCOVERY_DEFAULT_REMOTE_PREFERENCE: bool = True
    INDIA_DEFAULT_COUNTRY: str = "India"
    INDIA_ALLOWED_LOCATIONS: list[str] = [
        "India",
        "Bengaluru",
        "Hyderabad",
        "Pune",
        "Mumbai",
        "Delhi NCR",
        "Chennai",
        "Gurgaon",
        "Noida",
    ]
    INDIA_PRIORITY_SOURCES: list[str] = [
        "Naukri",
        "LinkedIn India",
        "Indeed India",
        "Internshala",
        "Greenhouse ATS",
        "Lever ATS",
        "Workday ATS",
        "SmartRecruiters",
        "Ashby ATS",
    ]
    USD_TO_INR_RATE: float = 83.0

    # Auto-Apply
    AUTO_APPLY_MATCH_THRESHOLD: float = 0.45
    AUTO_APPLY_MAX_APPLICATIONS: int = 10
    AUTO_APPLY_SUPPORTED_SOURCES: list[str] = [
        "LinkedIn India",
        "Indeed India",
        "Naukri",
        "Internshala",
        "Greenhouse ATS",
        "Lever ATS",
        "Workday ATS",
        "SmartRecruiters",
        "Ashby ATS",
    ]

    # AI Matching
    AI_MATCHING_SKILLS_MODEL: str = "gpt-4o-mini"
    AI_MATCHING_MAX_SKILLS: int = 40

    # Subscription & Quotas
    DEFAULT_SUBSCRIPTION_PLAN: str = "FREE"
    FREE_DAILY_DISCOVERY_LIMIT: int = 20
    FREE_DAILY_AUTO_APPLY_LIMIT: int = 10
    PRO_DAILY_DISCOVERY_LIMIT: int = 200
    PRO_DAILY_AUTO_APPLY_LIMIT: int = 30

    # Celery Scheduler (UTC)
    SCHEDULER_DAILY_DISCOVERY_HOUR_UTC: int = 9
    SCHEDULER_DAILY_DISCOVERY_MINUTE_UTC: int = 0
    SCHEDULER_WEEKLY_RESUME_REANALYSIS_DAY_OF_WEEK: str = "sun"
    SCHEDULER_WEEKLY_RESUME_REANALYSIS_HOUR_UTC: int = 11
    SCHEDULER_WEEKLY_RESUME_REANALYSIS_MINUTE_UTC: int = 0
    SCHEDULER_DAILY_REFERRAL_HOUR_UTC: int = 10
    SCHEDULER_DAILY_REFERRAL_MINUTE_UTC: int = 0

    # CORS
    ALLOWED_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]
    ADMIN_EMAILS: list[str] = ["rahulpatelanuppur@gmail.com"]

    # Rate Limiting (middleware-ready)
    RATE_LIMIT_ENABLED: bool = False
    RATE_LIMIT_REQUESTS: int = 120
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    @field_validator("ENVIRONMENT")
    @classmethod
    def validate_environment(cls, value: str) -> str:
        allowed = {"development", "staging", "production", "test"}
        normalized = value.lower().strip()
        if normalized not in allowed:
            raise ValueError(f"ENVIRONMENT must be one of {sorted(allowed)}")
        return normalized

    @field_validator("DEFAULT_SUBSCRIPTION_PLAN")
    @classmethod
    def validate_default_subscription_plan(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized not in {"FREE", "PRO"}:
            raise ValueError("DEFAULT_SUBSCRIPTION_PLAN must be FREE or PRO")
        return normalized

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def parse_allowed_origins(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(origin).strip() for origin in value if str(origin).strip()]
        raise ValueError("ALLOWED_ORIGINS must be a list or comma-separated string")

    @field_validator("ADMIN_EMAILS", mode="before")
    @classmethod
    def parse_admin_emails(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [entry.strip().lower() for entry in value.split(",") if entry.strip()]
        if isinstance(value, list):
            return [str(entry).strip().lower() for entry in value if str(entry).strip()]
        raise ValueError("ADMIN_EMAILS must be a list or comma-separated string")

    @field_validator("DISCOVERY_QUERIES", mode="before")
    @classmethod
    def parse_discovery_queries(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [entry.strip() for entry in value.split(",") if entry.strip()]
        if isinstance(value, list):
            return [str(entry).strip() for entry in value if str(entry).strip()]
        raise ValueError("DISCOVERY_QUERIES must be a list or comma-separated string")

    @field_validator("AUTO_APPLY_SUPPORTED_SOURCES", mode="before")
    @classmethod
    def parse_auto_apply_sources(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [entry.strip() for entry in value.split(",") if entry.strip()]
        if isinstance(value, list):
            return [str(entry).strip() for entry in value if str(entry).strip()]
        raise ValueError("AUTO_APPLY_SUPPORTED_SOURCES must be a list or comma-separated string")

    @field_validator("INDIA_ALLOWED_LOCATIONS", mode="before")
    @classmethod
    def parse_india_allowed_locations(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [entry.strip() for entry in value.split(",") if entry.strip()]
        if isinstance(value, list):
            return [str(entry).strip() for entry in value if str(entry).strip()]
        raise ValueError("INDIA_ALLOWED_LOCATIONS must be a list or comma-separated string")

    @field_validator("INDIA_PRIORITY_SOURCES", mode="before")
    @classmethod
    def parse_india_priority_sources(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [entry.strip() for entry in value.split(",") if entry.strip()]
        if isinstance(value, list):
            return [str(entry).strip() for entry in value if str(entry).strip()]
        raise ValueError("INDIA_PRIORITY_SOURCES must be a list or comma-separated string")

    @field_validator("CAREER_PAGE_URLS", mode="before")
    @classmethod
    def parse_career_page_urls(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [entry.strip() for entry in value.split(",") if entry.strip()]
        if isinstance(value, list):
            return [str(entry).strip() for entry in value if str(entry).strip()]
        raise ValueError("CAREER_PAGE_URLS must be a list or comma-separated string")

    @field_validator("SERPAPI_QUERY_TERMS", mode="before")
    @classmethod
    def parse_serpapi_query_terms(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [entry.strip() for entry in value.split(",") if entry.strip()]
        if isinstance(value, list):
            return [str(entry).strip() for entry in value if str(entry).strip()]
        raise ValueError("SERPAPI_QUERY_TERMS must be a list or comma-separated string")

    @field_validator("SERPAPI_CITIES", mode="before")
    @classmethod
    def parse_serpapi_cities(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [entry.strip() for entry in value.split(",") if entry.strip()]
        if isinstance(value, list):
            return [str(entry).strip() for entry in value if str(entry).strip()]
        raise ValueError("SERPAPI_CITIES must be a list or comma-separated string")

    @field_validator("INTERNSHALA_QUERY_TERMS", mode="before")
    @classmethod
    def parse_internshala_query_terms(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [entry.strip() for entry in value.split(",") if entry.strip()]
        if isinstance(value, list):
            return [str(entry).strip() for entry in value if str(entry).strip()]
        raise ValueError("INTERNSHALA_QUERY_TERMS must be a list or comma-separated string")

    @model_validator(mode="after")
    def validate_production_safety(self) -> "Settings":
        if not self.SECRET_KEY:
            # Ephemeral key in non-production to keep local dev unblocked.
            self.SECRET_KEY = token_urlsafe(48)

        if self.ENVIRONMENT == "production":
            if self.DEBUG:
                raise ValueError("DEBUG must be false in production")
            if len(self.SECRET_KEY) < 32:
                raise ValueError("SECRET_KEY must be at least 32 chars in production")
            if any("localhost" in origin for origin in self.ALLOWED_ORIGINS):
                raise ValueError(
                    "ALLOWED_ORIGINS must not include localhost in production"
                )

        return self


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
