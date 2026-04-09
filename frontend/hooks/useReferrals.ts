/**
 * Custom hooks for referrals API
 */

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { referralsApi } from "@/lib/api";
import { getErrorMessage } from "@/lib/utils";
import { logger } from "@/lib/logger";

const REFERRALS_QUERY_KEY = ["referrals"];

export function useReferrals(status?: string, skip?: number, limit?: number) {
  return useQuery({
    queryKey: [...REFERRALS_QUERY_KEY, status, skip, limit],
    queryFn: () => referralsApi.list(status, skip, limit),
    select: (data) => data.data,
  });
}

export function useReferral(id: string) {
  return useQuery({
    queryKey: [...REFERRALS_QUERY_KEY, id],
    queryFn: () => referralsApi.get(id),
    select: (data) => data.data,
    enabled: !!id,
  });
}

export function useCreateReferral() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: {
      jobId: string;
      contactName: string;
      contactEmail?: string;
      contactLink?: string;
    }) => referralsApi.create(data.jobId, data.contactName, data.contactEmail, data.contactLink),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: REFERRALS_QUERY_KEY });
    },
    onError: (error) => {
      logger.error("Failed to create referral", getErrorMessage(error));
    },
  });
}

export function useUpdateReferralStatus() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: { id: string; status: string; notes?: string }) =>
      referralsApi.updateStatus(data.id, data.status, data.notes),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: REFERRALS_QUERY_KEY });
    },
    onError: (error) => {
      logger.error("Failed to update referral", getErrorMessage(error));
    },
  });
}

export function useDeleteReferral() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => referralsApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: REFERRALS_QUERY_KEY });
    },
    onError: (error) => {
      logger.error("Failed to delete referral", getErrorMessage(error));
    },
  });
}

export function useReferralMessage(id: string) {
  return useQuery({
    queryKey: [...REFERRALS_QUERY_KEY, id, "message"],
    queryFn: () => referralsApi.getMessage(id),
    select: (data) => data.data,
    enabled: !!id,
  });
}
