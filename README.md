# 🚀 Job Apply Portal - Complete SaaS Platform

**AI-Powered Job Automation & Referral Management Platform**

> Production-grade full-stack SaaS built with Python FastAPI backend and Next.js 14 React frontend. Comprehensive job search automation with semantic matching, auto-apply, and analytics.

---

## 📋 Project Overview

### What It Does
The Job Apply Portal is a comprehensive job search automation platform that:
- **Ingests** jobs from any URL or manual entry
- **Analyzes** user resumes with AI to extract skills and experience
- **Matches** jobs to resumes using semantic similarity (pgvector embeddings)
- **Auto-applies** to matched positions on behalf of users
- **Tracks** applications with CRM-style status management
- **Manages** referral contacts and networking
- **Provides** analytics dashboards for job search metrics
- **Schedules** automated tasks (job scraping, follow-ups, matching)

### Use Cases
- **Job Seekers**: Automate routine job applications and track progress
- **Career Changers**: Find relevant positions despite background differences
- **Network Builders**: Organize and track referral contacts
- **Data-Driven Job Search**: Analyze application trends and success rates

---

## 🏗 Architecture

### Backend (Python/FastAPI)
- **Database**: PostgreSQL 16 + pgvector (vector embeddings)
- **Cache/Queue**: Redis 7 + Celery workers
- **AI/ML**: OpenAI API + Sentence Transformers
- **Web Scraping**: Playwright
- **API**: 50+ endpoints with Swagger documentation
- **Auth**: JWT + bcrypt

### Frontend (Next.js 14/React)
- **Framework**: Next.js 14 with App Router
- **State**: Zustand + React Query
- **UI**: Tailwind CSS + shadcn components
- **Charts**: Recharts + Framer Motion animations
- **Pages**: 12 full-featured pages with responsive design

### Deployment
- Docker + docker-compose
- 3 services: API, Database, Cache

---

## 🎯 Key Features

✅ **Resume Management** - Upload, parse, extract skills, vector embeddings  
✅ **Job Discovery** - Manual entry + web scraping with Playwright  
✅ **Semantic Matching** - pgvector embeddings with cosine similarity  
✅ **Auto-Apply** - Automated job applications via Celery workers  
✅ **Application Tracking** - CRM-style pipeline with status management  
✅ **Referral Management** - Contact database with networking tools  
✅ **Analytics Dashboard** - Charts, metrics, conversion tracking  
✅ **AI Agents** - LangGraph orchestration for intelligent automation  
✅ **Kanban Board** - Visual application status tracking  
✅ **Dark Mode** - Full dark/light theme support

---

## 📁 Project Structure

```
job-apply-portal/
├── backend/                    # Python FastAPI (56+ files)
│   ├── app/
│   │   ├── core/              # Config, DB, security
│   │   ├── models/            # 8 SQLAlchemy models
│   │   ├── schemas/           # Pydantic validation
│   │   ├── services/          # Business logic (6 services)
│   │   ├── api/v1/            # 50+ API endpoints
│   │   ├── agents/            # 5 LangGraph agents
│   │   ├── workers/           # Celery tasks
│   │   ├── scrapers/          # Web scrapers
│   │   └── utils/             # Helpers & utilities
│   ├── docker-compose.yml
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── README.md
│   ├── ARCHITECTURE.md
│   └── FILE_REFERENCE.md
│
├── frontend/                   # Next.js 14 React (45+ files)
│   ├── app/
│   │   ├── login/             # Login page
│   │   ├── register/          # Register page
│   │   ├── dashboard/         # Dashboard pages (normalized)
│   │   ├── globals.css        # Theme & Tailwind config
│   │   ├── layout.tsx         # Root layout
│   │   └── page.tsx           # Landing page
│   ├── components/
│   │   ├── ui/                # 9 base UI components
│   │   └── dashboard/         # 2 layout components
│   ├── hooks/                 # 5 custom hooks
│   ├── store/                 # 3 Zustand stores
│   ├── lib/                   # API client & utilities
│   ├── types/                 # TypeScript interfaces
│   ├── middleware.ts          # Route protection
│   ├── package.json
│   ├── tsconfig.json
│   ├── next.config.js
│   ├── tailwind.config.ts
│   ├── postcss.config.js
│   └── README.md
│
├── README.md                  # This file
└── .gitignore
```

## 🚀 Quick Start

### Prerequisites
- Docker & Docker Compose
- Python 3.11+ (for local development)
- Node.js 18+ (for local frontend development)

### With Docker (Recommended)

```bash
# Backend
cd backend
docker-compose up
python -m app.main
# http://localhost:8000/docs

# Frontend (in separate terminal)
cd frontend
npm install
npm run dev
# http://localhost:3000
```

### Local Development Setup

**Backend:**
```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Update .env with OpenAI API key, etc.
uvicorn main:app --reload
```

**Frontend:**
```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

---

## 📊 Database Schema

8 Core Tables:
- `users` - User accounts with auth provider support
- `resumes` - Resume files with pgvector embeddings
- `resume_skills` - Extracted skills linked to resumes
- `jobs` - Job postings with pgvector embeddings
- `job_sites` - Job source configurations
- `applications` - Application tracking with CRM status
- `referrals` - Network contacts with status tracking
- `agent_runs` - AI agent execution logs

All tables include:
- ✅ UUID primary keys
- ✅ Timezone-aware timestamps
- ✅ pgvector embeddings (1536 dimensions)
- ✅ Proper indexing for performance
- ✅ Referential integrity constraints

---

## 🔌 API Endpoints (50+)

### Authentication (5)
```
POST   /api/v1/auth/register        - Create account
POST   /api/v1/auth/login           - Login with JWT
GET    /api/v1/auth/me              - Get current user
PUT    /api/v1/auth/me              - Update profile
POST   /api/v1/auth/refresh         - Refresh token
```

### Resumes (8)
```
POST   /api/v1/resumes/upload       - Upload PDF/DOCX/TXT
GET    /api/v1/resumes              - List user resumes
GET    /api/v1/resumes/{id}         - Get resume details
PUT    /api/v1/resumes/{id}         - Update resume
DELETE /api/v1/resumes/{id}         - Delete resume
GET    /api/v1/resumes/{id}/skills  - List resume skills
```

### Jobs (8)
```
POST   /api/v1/jobs                 - Add job by URL
GET    /api/v1/jobs                 - List all jobs
GET    /api/v1/jobs/{id}            - Get job details
POST   /api/v1/jobs/search          - Search with filters
GET    /api/v1/jobs/{id}/match/{rid} - Match resume to job
POST   /api/v1/jobs/scrape          - Scrape URL for job
DELETE /api/v1/jobs/{id}            - Delete job
```

### Applications (12)
```
POST   /api/v1/applications         - Create application
GET    /api/v1/applications         - List applications
GET    /api/v1/applications/{id}    - Get application
PATCH  /api/v1/applications/{id}/status - Update status
GET    /api/v1/applications/stats   - Get statistics
DELETE /api/v1/applications/{id}    - Delete application
```

### Referrals (10)
```
POST   /api/v1/referrals            - Add referral contact
GET    /api/v1/referrals            - List referrals
GET    /api/v1/referrals/{id}       - Get referral
PATCH  /api/v1/referrals/{id}/status - Update status
GET    /api/v1/referrals/{id}/message - Generate message
DELETE /api/v1/referrals/{id}       - Delete referral
```

### Agents (6)
```
POST   /api/v1/agents/resume/analyze     - Analyze resume
POST   /api/v1/agents/jobs/search        - Search jobs
POST   /api/v1/agents/match/{resume_id}  - Match jobs
POST   /api/v1/agents/apply/auto         - Auto-apply
POST   /api/v1/agents/followup/send      - Send follow-ups
GET    /api/v1/agents/{agent_id}/result  - Get result
```

Full interactive docs: http://localhost:8000/docs

---

## 🎨 Frontend Pages (12)

### Public Pages
- **Landing** - Hero, features, CTA buttons
- **Login** - Email/password authentication
- **Register** - Account creation with validation

### Dashboard Pages (Protected)
- **Overview** - Stats cards, charts, activity feed
- **Jobs** - Feed with search, filter, apply dialog
- **Applications** - Kanban board with 6 status columns
- **Referrals** - Contact grid with status management
- **Analytics** - Charts, metrics, conversion tracking
- **Agents** - AI control panel for 5 agents
- **Resumes** - Upload dialog, resume grid, skills
- **Settings** - Profile, automation, notifications, privacy
- **Add Job** - Manual job entry form

### Features
- ✅ Responsive design (mobile, tablet, desktop)
- ✅ Dark mode support
- ✅ Loading states & error handling
- ✅ Real-time data sync with React Query
- ✅ Smooth animations with Framer Motion
- ✅ Beautiful charts with Recharts

---

## 🧠 AI & ML Integration

### Semantic Job Matching
1. Parse resume → Extract text & skills
2. Generate embeddings (Sentence Transformers)
3. Store in pgvector (1536 dimensions)
4. Compare with job embeddings using cosine similarity
5. Calculate match score (0-1)
6. Rank results by relevance

### LangGraph Agents
- **Resume Agent** - Analyzes structure, extracts experience
- **Job Search Agent** - Discovers opportunities
- **Matching Agent** - Ranks jobs with scoring
- **Apply Agent** - Prepares applications
- **Followup Agent** - Generates personalized emails

### Background Tasks (Celery)
```
Every 1 hour:     scrape_jobs()
Every 6 hours:    recalculate_matches()
Daily @ 9 AM:     send_followup_emails()
On-demand:        analyze_resume()
                  match_jobs()
                  auto_apply()
```

---

## 🔒 Security

- ✅ JWT Authentication with refresh tokens
- ✅ Bcrypt password hashing (rounds: 12)
- ✅ Protected API routes requiring JWT
- ✅ Protected frontend routes (middleware)
- ✅ CORS configured appropriately
- ✅ Environment variable secrets
- ✅ SQL injection prevention (SQLAlchemy ORM)
- ✅ Input validation (Pydantic v2)
- ✅ Rate limiting ready
- ✅ HTTPS enforced in production

---

## 📈 Code Statistics

| Metric | Value |
|--------|-------|
| Backend Files | 56+ |
| Frontend Files | 45+ |
| Total Files | 100+ |
| API Endpoints | 50+ |
| Dashboard Pages | 12 |
| UI Components | 11 |
| Custom Hooks | 5 |
| Zustand Stores | 3 |
| Database Models | 8 |
| Services | 6 |
| Agents | 5 |
| TypeScript Files | 28+ |
| Total LOC | 9,000+ |
| Type Safe | 100% |

---

## 🚢 Deployment

### Docker Deployment
```bash
cd backend
docker-compose -f docker-compose.prod.yml up -d
```

### Cloud Deployment
- **Frontend**: Vercel, Netlify
- **Backend**: Railway, Heroku, AWS ECS
- **Database**: PostgreSQL managed service
- **Cache**: Redis managed service
