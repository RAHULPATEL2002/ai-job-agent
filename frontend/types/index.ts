/**
 * Type definitions for the Job Automation SaaS Platform
 */

// Auth & User
export interface User {
  id: string;
  name: string;
  email: string;
  is_active: boolean;
  is_verified: boolean;
  preferred_country?: string;
  preferred_cities?: string[];
  internship_only?: boolean;
  is_fresher?: boolean;
  is_student?: boolean;
  total_experience_years?: number;
  expected_salary_inr?: number;
  preferred_work_mode?: "remote" | "hybrid" | "onsite";
  subscription_plan?: "FREE" | "PRO" | string;
  discovery_quota_used?: number;
  auto_apply_quota_used?: number;
  created_at: string;
  updated_at: string;
}

export interface AuthTokens {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

// Resume
export interface Resume {
  id: string;
  user_id: string;
  file_name: string;
  resume_text?: string;
  experience_years: number;
  uploaded_at: string;
  processing_status: "processing" | "completed" | "failed";
  has_embedding: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  skills?: ResumeSkill[];
}

export interface ResumeSkill {
  id: string;
  resume_id: string;
  skill_name: string;
  skill_level: "beginner" | "intermediate" | "expert";
}

// Jobs
export interface Job {
  id: string;
  source_id: string;
  source_name?: string;
  title: string;
  company: string;
  location?: string;
  job_city?: string;
  job_country?: string;
  employment_type?: string;
  description: string;
  job_url: string;
  apply_url?: string;
  posted_at?: string;
  salary_range?: string;
  salary_min_inr?: number;
  salary_max_inr?: number;
  experience_min?: number;
  experience_max?: number;
  is_internship?: boolean;
  is_fresher_friendly?: boolean;
  is_verified_job?: boolean;
  is_india_focused?: boolean;
  company_reputation_score?: number;
  final_score?: number;
  similarity_score?: number;
  created_at: string;
  updated_at: string;
}

export interface JobMatch {
  job: Job;
  match_score: number;
  match_percentage: string;
}

// Applications
export type ApplicationStatus =
  | "queued"
  | "processing"
  | "submitted"
  | "failed"
  | "applied"
  | "auto_applied"
  | "viewed"
  | "interview"
  | "offer"
  | "rejected"
  | "accepted";

export interface Application {
  id: string;
  user_id: string;
  job_id: string;
  job_title?: string;
  company_name?: string;
  job_location?: string;
  salary_min_inr?: number;
  salary_max_inr?: number;
  is_verified_company?: boolean;
  is_india_job?: boolean;
  resume_id: string;
  match_score: number;
  final_match_score?: number;
  status: ApplicationStatus;
  applied_at?: string;
  submitted_at?: string;
  confirmation_screenshot_path?: string;
  error_message?: string;
  ats_platform?: string;
  notes?: string;
  created_at: string;
  updated_at: string;
}

export interface ApplicationStats {
  total: number;
  applied: number;
  viewed: number;
  interview: number;
  rejected: number;
  offer: number;
  accepted: number;
  avg_match_score: number;
}

// Referrals
export type ReferralStatus = "requested" | "replied" | "agreed" | "rejected" | "referred";

export interface Referral {
  id: string;
  user_id: string;
  job_id: string;
  contact_name: string;
  contact_email?: string;
  contact_link?: string;
  status: ReferralStatus;
  message_template?: string;
  last_contact_at?: string;
  notes?: string;
  created_at: string;
  updated_at: string;
}

// Agents
export interface AgentRun {
  id: string;
  user_id: string;
  agent_type: string;
  started_at: string;
  ended_at?: string;
  status: "running" | "completed" | "failed";
  result_summary?: string;
  error_message?: string;
}

// API Responses
export interface ApiResponse<T = unknown> {
  data?: T;
  error?: string;
  detail?: string;
  message?: string;
}

// Filter & Query Types
export interface JobFilters {
  search?: string;
  location?: string;
  remoteOnly?: boolean;
  employmentType?: string;
  matchThreshold?: number;
  sortBy?: "match" | "recent";
}

export interface UserSettings {
  preferredRoles: string[];
  preferredLocations: string[];
  remoteOnly: boolean;
  automationLevel: "manual" | "semi-auto" | "fully-auto";
  dailyApplicationLimit: number;
  notificationsEnabled: boolean;
}
