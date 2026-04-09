# Architecture Documentation

## Overview

This is a **production-grade AI-powered Job Automation & Referral SaaS platform** built with modern Python and async/await patterns. The architecture follows clean architecture principles with clear separation of concerns.

## Core Design Principles

### 1. Clean Architecture Layers

```
┌─────────────────────────────────────────────────────┐
│  Presentation Layer (API Routes)                     │
│  - FastAPI endpoints (@app.post, @app.get, etc.)    │
│  - Request/response validation (Pydantic)           │
│  - Authentication & CORS handling                    │
└──────────────┬──────────────────────────────────────┘
               │
┌──────────────▼──────────────────────────────────────┐
│  Service Layer (Business Logic)                     │
│  - ResumeService, JobService, MatchingService       │
│  - ApplicationService, ReferralService              │
│  - No HTTP details, pure business logic             │
└──────────────┬──────────────────────────────────────┘
               │
┌──────────────▼──────────────────────────────────────┐
│  Data Access Layer (Database & Cache)               │
│  - SQLAlchemy ORM models                            │
│  - Database queries (async)                         │
│  - Redis caching                                     │
└─────────────────────────────────────────────────────┘
```

### 2. Async/Await Pattern

All I/O operations are async:
- Database queries: `AsyncSession`
- HTTP requests: `httpx.AsyncClient`
- File operations: `aiofiles`
- No blocking calls in request handlers

**Example:**
```python
@app.get("/resumes/{resume_id}")
async def get_resume(
    resume_id: UUID,
    session: AsyncSession = Depends(get_session),  # Async dependency
    current_user: User = Depends(get_current_user),
) -> dict:
    # All DB calls are async
    resume = await ResumeService.get_resume(session, resume_id, current_user.id)
    return resume
```

### 3. Dependency Injection

FastAPI's dependency injection ensures proper resource management:

```python
# Database session
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async for session in db.get_session():
        yield session

# Current user
async def get_current_user(
    token: str = Depends(get_token_from_header),
    session: AsyncSession = Depends(get_session),
) -> User:
    # Verify token and get user
    return user

# Usage in routes
@app.get("/me")
async def get_profile(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    # Everything is injected, no manual setup
    pass
```

## Database Design

### PostgreSQL with pgvector

**Embeddings:**
- Resume embeddings: Store resume content as vectors (1536 dims)
- Job embeddings: Store job descriptions as vectors (1536 dims)
- Enable fast semantic similarity search using pgvector operators

**Example Similarity Query:**
```python
# Find jobs similar to resume using cosine distance
query = select(Job).where(
    Job.job_embedding.op("<->")(resume_embedding) < 0.3
).order_by(
    Job.job_embedding.op("<->").asc()
)
```

### Key Indexes

```python
# Performance critical indexes
Index("ix_users_email", User.email)
Index("ix_jobs_job_url", Job.job_url)
Index("ix_applications_user_job", Application.user_id, Application.job_id)
UniqueConstraint("site_id", "source_job_id", ...)  # Prevent duplicate jobs
```

## Authentication & Security

### JWT Token Flow

```
User Login
    │
    ├─ Verify credentials (bcrypt)
    │
    ├─ Create token pair:
    │  • access_token (30 min expiry)
    │  • refresh_token (7 days expiry)
    │
    └─ Return tokens to client

Client Request
    │
    ├─ Include Authorization: Bearer ACCESS_TOKEN
    │
    ├─ API validates token
    │  • Check signature
    │  • Check expiry
    │  • Check token type
    │
    ├─ Extract user_id from payload
    │
    └─ Inject User into request context
```

### Password Hashing

- Algorithm: bcrypt (via passlib)
- Automatic salt generation
- Time-constant comparison to prevent timing attacks

## Service Layer Architecture

### Pattern: Service-Based Organization

Each service handles a domain:

```python
# ResumeService: All resume operations
class ResumeService:
    @staticmethod
    async def create_resume(...) -> Resume:
        # Parse file
        # Generate embedding
        # Extract skills
        # Store in DB
        
    @staticmethod
    async def get_resume(...) -> Resume:
        # Fetch from DB
        
    @staticmethod
    async def update_embedding(...) -> bool:
        # Regenerate embedding

# Usage in routes (no business logic in routes!)
@app.post("/resumes/upload")
async def upload_resume(...):
    resume = await ResumeService.create_resume(...)
    return resume
```

### Benefits

1. **Testability**: Easy to unit test services without HTTP layer
2. **Reusability**: Services used by routes and background tasks
3. **Maintainability**: Changes to logic don't affect API contracts
4. **Scalability**: Services can be extracted to microservices later

## Semantic Matching Engine

### How It Works

```
1. Resume Upload
   ├─ Parse text
   ├─ Generate embedding (Sentence Transformers)
   └─ Store in pgvector

2. Job Ingestion
   ├─ Scrape/Add job
   ├─ Generate embedding from title + description
   └─ Store in pgvector

3. Matching
   ├─ Retrieve user's resume embedding
   ├─ Query: Find jobs within cosine distance
   ├─ Calculate similarity: 1 - cosine_distance
   ├─ Rank by score
   └─ Return top N matches

4. Application
   ├─ User selects job
   ├─ Calculate actual match score
   ├─ Create application record
   └─ Track for future reference
```

### Embeddings

**Model**: `text-embedding-3-small` (1536 dimensions)
- Fast inference
- Good quality for job domain
- Optimized for cost

**Similarity Threshold**: 0.3 (customizable)
- Score: 1.0 = identical
- Score: 0.5 = similar
- Score: 0.0 = unrelated

## Background Task Processing

### Celery Architecture

```
FastAPI App
    │
    ├─ Receives request
    ├─ Creates Celery task
    ├─ Returns 202 Accepted immediately
    │
    └─ Task queue (Redis)
        │
        └─ Celery Worker
            ├─ Receive task
            ├─ Process (scrape, email, etc.)
            └─ Store result (Redis)

Client
    └─ Poll for result via task_id
```

### Task Types

1. **Job Scraping** (Hourly)
   - Scrape jobs from configured sites
   - Generate embeddings
   - Store in DB

2. **Resume Analysis** (On-demand)
   - Extract skills with LLM
   - Analyze experience level
   - Generate insights

3. **Job Matching** (Scheduled)
   - Recalculate match scores
   - After new jobs added
   - Every 6 hours

4. **Email Generation** (Daily at 9 AM)
   - Find applications needing follow-up
   - Generate personalized emails
   - Send via email service

## API Design

### RESTful with Async Handlers

**Standard CRUD:**
```
POST   /api/v1/resumes           → Create
GET    /api/v1/resumes           → List
GET    /api/v1/resumes/{id}      → Retrieve
PUT    /api/v1/resumes/{id}      → Update
DELETE /api/v1/resumes/{id}      → Delete
```

**Custom Endpoints:**
```
POST   /api/v1/applications       → Create application
PATCH  /api/v1/applications/{id}/status → Update status
GET    /api/v1/applications/stats/summary → Analytics
GET    /api/v1/jobs/match/resume/{id} → Matching
```

### Response Format

```json
{
  "id": "uuid",
  "title": "...",
  "status": "...",
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-01-02T00:00:00Z"
}
```

### Error Handling

```python
# Standard HTTP status codes
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    # 400: Bad Request
    # 401: Unauthorized
    # 403: Forbidden (user exists but inactive)
    # 404: Not Found
    # 409: Conflict (duplicate)
    # 422: Validation Error
    # 500: Internal Error
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )
```

## AI Agent Orchestration

### LangGraph Workflow

```
Resume Analysis
    ↓
Job Matching
    ↓
Application Generation
    ↓
Email Composition
    ↓
Referral Identification
```

### Agent Responsibilities

1. **Resume Agent**: Analyze resume, extract insights
2. **Job Search Agent**: Find matching jobs
3. **Matching Agent**: Rank jobs by relevance
4. **Apply Agent**: Generate applications
5. **Follow-up Agent**: Send follow-up emails

## Scaling Architecture

### Horizontal Scaling

```
Load Balancer
    ├─ API Instance 1
    ├─ API Instance 2
    └─ API Instance 3
        │
        └─ PostgreSQL (shared)
        └─ Redis (shared)
        └─ Celery Workers (multiple)
```

### Database Optimization

1. **Connection Pooling**: 20 connections per instance
2. **Query Optimization**: Proper indexes
3. **Vector Search**: pgvector with HNSW indexing
4. **Caching**: Redis for frequently accessed data

### Celery Scaling

```
Multiple Workers:
├─ Worker 1: Scraping tasks
├─ Worker 2: Email tasks
└─ Worker 3: Analysis tasks

Separate queues for priority routing
```

## Security Measures

1. **Authentication**: JWT with bcrypt
2. **Authorization**: User ownership checks on all operations
3. **Input Validation**: Pydantic models
4. **SQL Injection**: SQLAlchemy ORM (parameterized queries)
5. **CORS**: Whitelist allowed origins
6. **Rate Limiting**: (to be implemented with Slowapi)
7. **Environment Secrets**: Via .env file
8. **HTTPS**: Required in production

## Monitoring & Logging

### Logging Levels

- DEBUG: Development debugging
- INFO: Application events (startup, task completion)
- WARNING: Unexpected but recoverable issues
- ERROR: Serious problems (failed tasks, crashes)

### Log Destinations

- Console: For local development
- Files: `/logs/app_YYYYMMDD.log`
- Error File: `/logs/error_YYYYMMDD.log`
- (Optional) Sentry for production

## Testing Strategy

```
Unit Tests
├─ Services (mock database)
├─ Utilities (embeddings, parsing)
└─ Schemas (validation)

Integration Tests
├─ API endpoints
├─ Database operations
└─ Service interactions

E2E Tests
├─ Full workflows (upload → match → apply)
└─ User scenarios
```

## Deployment

### Docker-based

1. **Development**: `docker-compose up`
2. **Production**: Multi-container with proper resource limits
3. **Monitoring**: Container health checks
4. **Backup**: Database volume backups

### Environment Configuration

- Development: DEBUG=true, fast iteration
- Staging: Full feature testing
- Production: DEBUG=false, performance optimized

## Future Enhancements

1. **GraphQL**: For more flexible querying
2. **Event Sourcing**: Audit trail for applications
3. **Machine Learning**: Custom job scoring model
4. **Real-time Updates**: WebSockets for live job notifications
5. **Analytics**: Dashboard with application metrics
6. **Notifications**: Email, SMS, push notifications
7. **Integration**: LinkedIn, Indeed, Glassdoor APIs
8. **Multi-tenancy**: Support for staffing agencies

---

**This architecture ensures the platform is production-ready, scalable, and maintainable.**
