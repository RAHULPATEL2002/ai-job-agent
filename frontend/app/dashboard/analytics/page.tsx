"use client";

import dynamic from "next/dynamic";
import { useCallback, useMemo } from "react";
import { Activity, CheckSquare, Loader2, Medal, Trophy } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAnalyticsDashboard } from "@/hooks/useAnalytics";
import { useApplicationStats } from "@/hooks/useApplications";
import { useIngestionStatus, useJobCounts } from "@/hooks/useDebug";

const AnalyticsCharts = dynamic(
  () => import("@/components/dashboard/analytics-charts").then((mod) => mod.AnalyticsCharts),
  {
    ssr: false,
    loading: () => <Skeleton className="h-[420px] w-full" />,
  }
);

export default function AnalyticsPage() {
  const { data: stats, isLoading: isStatsLoading } = useApplicationStats();
  const { data: dashboard, isLoading: isDashboardLoading } = useAnalyticsDashboard();
  const { data: jobCounts } = useJobCounts();
  const { data: ingestion } = useIngestionStatus();
  const isLoading = isStatsLoading || isDashboardLoading;

  const formatPercent = useCallback((value: unknown): string => {
    const numeric = Number(value ?? 0);
    if (!Number.isFinite(numeric) || numeric <= 0) return "0%";
    if (numeric <= 1) return `${Math.round(numeric * 100)}%`;
    return `${Math.round(numeric)}%`;
  }, []);

  const metricCards = useMemo(
    () => [
      {
        label: "Total Applications",
        value: dashboard?.application_stats?.total_applications ?? stats?.total ?? 0,
        note: "All tracked submissions",
        icon: CheckSquare,
      },
      {
        label: "Interview Rate",
        value: formatPercent(dashboard?.match_stats?.interview_rate),
        note: `${stats?.interview ?? 0} interviews`,
        icon: Activity,
      },
      {
        label: "Response Rate",
        value: formatPercent(dashboard?.match_stats?.response_rate),
        note: `${stats?.viewed ?? 0} viewed`,
        icon: Trophy,
      },
      {
        label: "Average Match Score",
        value: Number(dashboard?.match_stats?.average_match_score ?? stats?.avg_match_score ?? 0).toFixed(2),
        note:
          dashboard?.match_stats?.advanced_analytics_enabled === false
            ? "Upgrade to PRO for advanced analytics"
            : "Across submitted applications",
        icon: Medal,
      },
    ],
    [dashboard, stats, formatPercent]
  );

  const applicationData = useMemo(
    () => [
      { status: "Applied", count: stats?.applied ?? 0 },
      { status: "Viewed", count: stats?.viewed ?? 0 },
      { status: "Interview", count: stats?.interview ?? 0 },
      { status: "Offer", count: stats?.offer ?? 0 },
      { status: "Accepted", count: stats?.accepted ?? 0 },
    ],
    [stats]
  );

  const conversionData = useMemo(
    () => [
      { name: "Applied", value: stats?.applied ?? 0 },
      { name: "Interview", value: stats?.interview ?? 0 },
      { name: "Offer", value: stats?.offer ?? 0 },
    ],
    [stats]
  );

  return (
    <PageContainer className="space-y-6">
      <section>
        <h1 className="section-heading">Analytics</h1>
        <p className="section-subtitle">Measure conversion quality and job-search velocity.</p>
      </section>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {isLoading
          ? Array.from({ length: 4 }).map((_, idx) => <Skeleton key={idx} className="h-28" />)
          : metricCards.map((metric) => {
              const Icon = metric.icon;
              return (
                <Card key={metric.label}>
                  <CardContent className="flex items-start justify-between pt-5">
                    <div>
                      <p className="text-sm text-muted-foreground">{metric.label}</p>
                      <p className="mt-1 text-2xl font-semibold">{metric.value}</p>
                      <p className="text-xs text-muted-foreground">{metric.note}</p>
                    </div>
                    <div className="rounded-lg bg-secondary p-2 text-secondary-foreground">
                      <Icon className="h-4 w-4" />
                    </div>
                  </CardContent>
                </Card>
              );
            })}
      </section>

      <Card>
        <CardHeader>
          <CardTitle>Insights</CardTitle>
          <CardDescription>Stage-wise application outcomes and trendline.</CardDescription>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <div className="inline-flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" />
              Loading analytics...
            </div>
          ) : (
            <AnalyticsCharts applications={applicationData} conversion={conversionData} />
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Live Platform Metrics</CardTitle>
          <CardDescription>Auto-refresh every 30 seconds.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <div className="rounded-lg border bg-muted/30 p-3">
            <p className="text-xs text-muted-foreground">Total Jobs</p>
            <p className="text-xl font-semibold">{jobCounts?.total_jobs ?? ingestion?.total_jobs ?? 0}</p>
          </div>
          <div className="rounded-lg border bg-muted/30 p-3">
            <p className="text-xs text-muted-foreground">Jobs With Embeddings</p>
            <p className="text-xl font-semibold">{jobCounts?.jobs_with_embedding ?? ingestion?.jobs_with_embeddings ?? 0}</p>
          </div>
          <div className="rounded-lg border bg-muted/30 p-3">
            <p className="text-xs text-muted-foreground">Active Sources</p>
            <p className="text-xl font-semibold">{ingestion?.sources_active ?? 0}</p>
          </div>
          <div className="rounded-lg border bg-muted/30 p-3">
            <p className="text-xs text-muted-foreground">Jobs Last 24h</p>
            <p className="text-xl font-semibold">{ingestion?.jobs_last_24h ?? 0}</p>
          </div>
        </CardContent>
      </Card>
    </PageContainer>
  );
}
