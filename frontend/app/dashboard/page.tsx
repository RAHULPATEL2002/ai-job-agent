"use client";

import Link from "next/link";
import dynamic from "next/dynamic";
import { useMemo } from "react";
import {
  ArrowRight,
  Briefcase,
  CheckSquare,
  Sparkles,
  Users,
} from "lucide-react";

import { MetricCard } from "@/components/dashboard/metric-card";
import { PageContainer } from "@/components/layout/page-container";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useApplicationStats } from "@/hooks/useApplications";
import { useJobs } from "@/hooks/useJobs";
import { useResumes } from "@/hooks/useResumes";

const WeeklyActivityChart = dynamic(
  () => import("@/components/dashboard/weekly-activity-chart").then((mod) => mod.WeeklyActivityChart),
  {
    ssr: false,
    loading: () => <Skeleton className="h-[290px] w-full" />,
  }
);

export default function DashboardPage() {
  const { data: stats, isLoading: isStatsLoading } = useApplicationStats();
  const { data: jobs, isLoading: isJobsLoading } = useJobs(0, 20);
  const { data: resumes, isLoading: isResumesLoading } = useResumes();

  const metrics = useMemo(
    () => [
      {
        label: "Discovered Jobs",
        value: jobs?.length ?? 0,
        note: "Last 20 ingested opportunities",
        icon: Briefcase,
      },
      {
        label: "Applications",
        value: stats?.total ?? 0,
        note: "Across all tracked statuses",
        icon: CheckSquare,
      },
      {
        label: "Interview Pipeline",
        value: stats?.interview ?? 0,
        note: "Active interview rounds",
        icon: Users,
      },
      {
        label: "Resume Profiles",
        value: resumes?.length ?? 0,
        note: "Used for semantic matching",
        icon: Sparkles,
      },
    ],
    [jobs?.length, resumes?.length, stats?.interview, stats?.total]
  );

  const isLoading = isStatsLoading || isJobsLoading || isResumesLoading;

  return (
    <PageContainer className="space-y-6">
      <section className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="section-heading">Control Center</h1>
          <p className="section-subtitle">Track matching performance and automate next actions.</p>
        </div>
        <div className="flex items-center gap-2">
          <Link href="/dashboard/jobs">
            <Button>
              Open Job Finder
              <ArrowRight className="ml-2 h-4 w-4" />
            </Button>
          </Link>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {isLoading
          ? Array.from({ length: 4 }).map((_, idx) => <Skeleton key={idx} className="h-28" />)
          : metrics.map((metric) => (
              <MetricCard
                key={metric.label}
                label={metric.label}
                value={metric.value}
                note={metric.note}
                icon={metric.icon}
              />
            ))}
      </section>

      <section className="grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader>
            <CardTitle>Weekly Activity</CardTitle>
            <CardDescription>Matches found vs applications sent in the last 7 days.</CardDescription>
          </CardHeader>
          <CardContent>
            <WeeklyActivityChart />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Operational Status</CardTitle>
            <CardDescription>Current automation and referral readiness.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="rounded-lg border bg-muted/40 p-3">
              <div className="flex items-center justify-between">
                <p className="text-sm font-medium">Auto Apply</p>
                <Badge variant="secondary">Ready</Badge>
              </div>
              <p className="mt-1 text-xs text-muted-foreground">Threshold and quotas are configured.</p>
            </div>

            <div className="rounded-lg border bg-muted/40 p-3">
              <div className="flex items-center justify-between">
                <p className="text-sm font-medium">Referral Followups</p>
                <Badge variant="secondary">Daily</Badge>
              </div>
              <p className="mt-1 text-xs text-muted-foreground">Scheduler checks followup queues every morning.</p>
            </div>

            <div className="space-y-2">
              <Link href="/dashboard/auto-apply" className="block">
                <Button variant="outline" fullWidth>
                  Configure Auto Apply
                </Button>
              </Link>
              <Link href="/dashboard/referrals" className="block">
                <Button variant="outline" fullWidth>
                  Open Referral Tracker
                </Button>
              </Link>
            </div>
          </CardContent>
        </Card>
      </section>
    </PageContainer>
  );
}
