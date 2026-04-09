/**
 * Custom hooks for resumes API
 */

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { resumeApi } from "@/lib/api";
import { getErrorMessage } from "@/lib/utils";
import { logger } from "@/lib/logger";

const RESUMES_QUERY_KEY = ["resumes"];

export function useResumes() {
  return useQuery({
    queryKey: RESUMES_QUERY_KEY,
    queryFn: () => resumeApi.list(),
    select: (data) => data.data,
  });
}

export function useResume(id: string) {
  return useQuery({
    queryKey: [...RESUMES_QUERY_KEY, id],
    queryFn: () => resumeApi.get(id),
    select: (data) => data.data,
    enabled: !!id,
  });
}

export function useUploadResume() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: { file: File; experienceYears: number }) =>
      resumeApi.upload(data.file, data.experienceYears),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: RESUMES_QUERY_KEY });
    },
    onError: (error) => {
      logger.error("Failed to upload resume", getErrorMessage(error));
    },
  });
}

export function useUpdateResume() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: { id: string; body: any }) =>
      resumeApi.update(data.id, data.body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: RESUMES_QUERY_KEY });
    },
    onError: (error) => {
      logger.error("Failed to update resume", getErrorMessage(error));
    },
  });
}

export function useDeleteResume() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => resumeApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: RESUMES_QUERY_KEY });
    },
    onError: (error) => {
      logger.error("Failed to delete resume", getErrorMessage(error));
    },
  });
}

export function useResumeMatches(resumeId: string | null, limit = 20) {
  return useQuery({
    queryKey: [...RESUMES_QUERY_KEY, "matches", resumeId, limit],
    queryFn: () => resumeApi.getMatches(resumeId as string, limit),
    select: (data) => data.data,
    enabled: Boolean(resumeId),
    refetchInterval: (query) => {
      const state = query.state.data as { processing_status?: string } | undefined;
      if (!state) return 1500;
      return state.processing_status === "processing" ? 1500 : false;
    },
  });
}
