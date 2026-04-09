/**
 * Custom hooks for jobs API
 */

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { jobsApi } from "@/lib/api";
import { getErrorMessage } from "@/lib/utils";
import { logger } from "@/lib/logger";

const JOBS_QUERY_KEY = ["jobs"];
const MATCHED_JOBS_QUERY_KEY = ["matchedJobs"];

export function useJobsSearch(
  params: {
    skip?: number;
    limit?: number;
    q?: string;
    internshipMode?: boolean;
    enabled?: boolean;
  } = {}
) {
  const { skip = 0, limit = 50, q, internshipMode = false, enabled = true } = params;
  return useQuery({
    queryKey: [...JOBS_QUERY_KEY, "search", skip, limit, q, internshipMode],
    queryFn: () => jobsApi.list(skip, limit, false, q, internshipMode),
    select: (data) => {
      const payload = data.data || {};
      return {
        total: Number(payload.total ?? 0),
        skip: Number(payload.skip ?? skip),
        limit: Number(payload.limit ?? limit),
        items: Array.isArray(payload.items) ? payload.items : [],
      };
    },
    enabled,
    staleTime: 30 * 1000,
  });
}

export function useJobs(skip?: number, limit?: number, remoteOnly?: boolean, q?: string) {
  return useQuery({
    queryKey: [...JOBS_QUERY_KEY, skip, limit, remoteOnly, q],
    queryFn: () => jobsApi.list(skip, limit, remoteOnly, q),
    select: (data) => {
      if (Array.isArray(data.data?.items)) return data.data.items;
      if (Array.isArray(data.data)) return data.data;
      return [];
    },
    staleTime: 30 * 1000,
    refetchInterval: 30 * 1000,
  });
}

export function useJob(id: string) {
  return useQuery({
    queryKey: [...JOBS_QUERY_KEY, id],
    queryFn: () => jobsApi.get(id),
    select: (data) => data.data,
    enabled: !!id,
  });
}

export function useMatchedJobs(resumeText: string, limit?: number, internshipMode = false) {
  return useQuery({
    queryKey: [MATCHED_JOBS_QUERY_KEY, resumeText, limit, internshipMode],
    queryFn: () => jobsApi.getMatching(resumeText, limit, internshipMode),
    select: (data) => {
      if (Array.isArray(data.data.jobs)) {
        return data.data.jobs;
      }
      if (Array.isArray(data.data.matches)) {
        return data.data.matches.map((item: any) => ({
          id: item.job?.id,
          title: item.job?.title,
          company: item.job?.company,
          location: item.job?.location,
          apply_url: item.job?.apply_url ?? item.job?.job_url,
          job_city: item.job?.job_city,
          job_country: item.job?.job_country,
          salary_min_inr: item.job?.salary_min_inr,
          salary_max_inr: item.job?.salary_max_inr,
          experience_min: item.job?.experience_min,
          experience_max: item.job?.experience_max,
          is_internship: item.job?.is_internship ?? false,
          is_fresher_friendly: item.job?.is_fresher_friendly ?? false,
          is_verified_job: item.job?.is_verified_company ?? item.job?.is_verified_job ?? false,
          is_verified_company: item.job?.is_verified_company ?? item.job?.is_verified_job ?? false,
          is_india_job: item.job?.is_india_job ?? item.job?.is_india_focused ?? false,
          ats_platform: item.job?.ats_platform,
          similarity_score: item.similarity_score ?? item.job?.similarity_score ?? 0,
          match_score: item.job?.final_score ?? item.job?.skill_match_score ?? item.similarity_score ?? 0,
          final_score: item.job?.final_score ?? item.similarity_score ?? 0,
        }));
      }
      return [];
    },
    enabled: !!resumeText && resumeText.trim().length >= 2,
    staleTime: 20 * 1000,
    refetchInterval: 20 * 1000,
  });
}

export function useAddJob() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: any) => jobsApi.add(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: JOBS_QUERY_KEY });
    },
    onError: (error) => {
      logger.error("Failed to add job", getErrorMessage(error));
    },
  });
}
