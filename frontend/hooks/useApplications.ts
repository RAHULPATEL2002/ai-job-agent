/**
 * Custom hooks for applications API
 */

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { applicationsApi } from "@/lib/api";
import { getErrorMessage } from "@/lib/utils";
import { logger } from "@/lib/logger";

const APPLICATIONS_QUERY_KEY = ["applications"];
const APPLICATION_STATS_QUERY_KEY = ["applicationStats"];

export function useApplications(status?: string, skip?: number, limit?: number) {
  return useQuery({
    queryKey: [...APPLICATIONS_QUERY_KEY, status, skip, limit],
    queryFn: () => applicationsApi.list(status, skip, limit),
    select: (data) => data.data,
    staleTime: 20 * 1000,
    refetchInterval: 20 * 1000,
  });
}

export function useApplication(id: string) {
  return useQuery({
    queryKey: [...APPLICATIONS_QUERY_KEY, id],
    queryFn: () => applicationsApi.get(id),
    select: (data) => data.data,
    enabled: !!id,
  });
}

export function useApplicationStats() {
  return useQuery({
    queryKey: [...APPLICATION_STATS_QUERY_KEY],
    queryFn: () => applicationsApi.getStats(),
    select: (data) => data.data,
    staleTime: 20 * 1000,
    refetchInterval: 20 * 1000,
  });
}

export function useCreateApplication() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: { jobId: string; resumeId: string }) =>
      applicationsApi.create(data.jobId, data.resumeId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: APPLICATIONS_QUERY_KEY });
      queryClient.invalidateQueries({ queryKey: APPLICATION_STATS_QUERY_KEY });
    },
    onError: (error) => {
      logger.error("Failed to create application", getErrorMessage(error));
    },
  });
}

export function useUpdateApplicationStatus() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: { id: string; status: string; notes?: string }) =>
      applicationsApi.updateStatus(data.id, data.status, data.notes),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: APPLICATIONS_QUERY_KEY });
      queryClient.invalidateQueries({ queryKey: APPLICATION_STATS_QUERY_KEY });
    },
    onError: (error) => {
      logger.error("Failed to update application", getErrorMessage(error));
    },
  });
}

export function useDeleteApplication() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => applicationsApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: APPLICATIONS_QUERY_KEY });
      queryClient.invalidateQueries({ queryKey: APPLICATION_STATS_QUERY_KEY });
    },
    onError: (error) => {
      logger.error("Failed to delete application", getErrorMessage(error));
    },
  });
}
