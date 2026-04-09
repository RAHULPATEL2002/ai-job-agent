import { useQuery } from "@tanstack/react-query";

import { analyticsApi } from "@/lib/api";

const ANALYTICS_QUERY_KEY = ["analyticsDashboard"];

export function useAnalyticsDashboard() {
  return useQuery({
    queryKey: ANALYTICS_QUERY_KEY,
    queryFn: () => analyticsApi.dashboard(),
    select: (data) => data.data,
    staleTime: 60 * 1000,
    refetchInterval: 30 * 1000,
  });
}
