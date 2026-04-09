import { useQuery } from "@tanstack/react-query";

import { debugApi } from "@/lib/api";

export function useJobCounts(refetchMs = 30000) {
  return useQuery({
    queryKey: ["debug", "jobCounts"],
    queryFn: () => debugApi.jobCounts(),
    select: (response) => response.data,
    refetchInterval: refetchMs,
  });
}

export function useIngestionStatus(refetchMs = 30000) {
  return useQuery({
    queryKey: ["debug", "ingestionStatus"],
    queryFn: () => debugApi.ingestionStatus(),
    select: (response) => response.data,
    refetchInterval: refetchMs,
  });
}

