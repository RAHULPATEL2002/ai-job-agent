"""
Quick start guide and API example usage.
"""

# Installation
# docker-compose up -d

# API Examples using curl and Python

# 1. REGISTER USER
"""
curl -X POST "http://localhost:8000/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "John Doe",
    "email": "john@example.com",
    "password": "SecurePassword123!"
  }'
"""

# 2. LOGIN
"""
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "john@example.com",
    "password": "SecurePassword123!"
  }'
# Returns: {"access_token": "...", "refresh_token": "...", "token_type": "bearer"}
"""

# 3. UPLOAD RESUME
"""
curl -X POST "http://localhost:8000/api/v1/resumes/upload" \
  -H "Authorization: Bearer ACCESS_TOKEN" \
  -F "file=@resume.pdf" \
  -F "experience_years=5"
"""

# 4. ADD JOB
"""
curl -X POST "http://localhost:8000/api/v1/jobs" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ACCESS_TOKEN" \
  -d '{
    "title": "Senior Python Developer",
    "company_name": "Tech Corp",
    "description": "Looking for experienced Python developer...",
    "job_url": "https://example.com/jobs/123",
    "location": "San Francisco, CA",
    "remote": true,
    "employment_type": "Full-time"
  }'
"""

# 5. GET MATCHING JOBS
"""
curl -X GET "http://localhost:8000/api/v1/jobs/match/resume/{resume_id}?limit=20&threshold=0.3" \
  -H "Authorization: Bearer ACCESS_TOKEN"
"""

# 6. APPLY TO JOB
"""
curl -X POST "http://localhost:8000/api/v1/applications" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ACCESS_TOKEN" \
  -d '{
    "job_id": "...",
    "resume_id": "..."
  }'
"""

# 7. GET APPLICATION STATS
"""
curl -X GET "http://localhost:8000/api/v1/applications/stats/summary" \
  -H "Authorization: Bearer ACCESS_TOKEN"
"""

# 8. ADD REFERRAL
"""
curl -X POST "http://localhost:8000/api/v1/referrals" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ACCESS_TOKEN" \
  -d '{
    "job_id": "...",
    "contact_name": "Jane Smith",
    "contact_email": "jane@company.com",
    "contact_link": "https://linkedin.com/in/janesmith"
  }'
"""

# PYTHON EXAMPLE CLIENT
"""
import asyncio
import httpx
from pathlib import Path

async def main():
    async with httpx.AsyncClient(base_url="http://localhost:8000") as client:
        # Register
        register_resp = await client.post(
            "/api/v1/auth/register",
            json={
                "name": "John Doe",
                "email": "john@example.com",
                "password": "SecurePassword123!"
            }
        )
        print("Register:", register_resp.json())
        
        # Login
        login_resp = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "john@example.com",
                "password": "SecurePassword123!"
            }
        )
        token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Upload resume
        with open("resume.pdf", "rb") as f:
            upload_resp = await client.post(
                "/api/v1/resumes/upload",
                files={"file": f},
                data={"experience_years": "5"},
                headers=headers
            )
        resume_id = upload_resp.json()["id"]
        print("Resume uploaded:", resume_id)
        
        # Get matching jobs
        match_resp = await client.get(
            f"/api/v1/jobs/match/resume/{resume_id}",
            headers=headers
        )
        matched_jobs = match_resp.json()
        print(f"Found {len(matched_jobs)} matching jobs")
        
        # Apply to top job
        if matched_jobs:
            job_id = matched_jobs[0]["job"]["id"]
            apply_resp = await client.post(
                "/api/v1/applications",
                json={"job_id": job_id, "resume_id": resume_id},
                headers=headers
            )
            print("Applied to job:", apply_resp.json()["id"])

if __name__ == "__main__":
    asyncio.run(main())
"""

print("🚀 Job Automation & Referral SaaS Platform is ready!")
print("📖 See README.md for full documentation")
print("🔗 API Docs: http://localhost:8000/docs")
