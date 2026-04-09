"use client";

import { useMemo, useState } from "react";
import { Bot, Loader2, PlayCircle, ShieldCheck } from "lucide-react";

import { AutoApplyJobItem } from "@/components/autoapply/auto-apply-job-item";
import { PageContainer } from "@/components/layout/page-container";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { useToast } from "@/components/ui/toast";
import { useApplications } from "@/hooks/useApplications";
import { useAuth } from "@/hooks/useAuth";
import { useJobs } from "@/hooks/useJobs";
import { agentsApi } from "@/lib/api";
import { getApiBaseUrl } from "@/lib/env";
import { getErrorMessage } from "@/lib/utils";

interface JobRecord {
  id: string;
  title: string;
  company: string;
  location?: string;
  salary_min_inr?: number;
  salary_max_inr?: number;
  is_verified_company?: boolean;
  is_verified_job?: boolean;
  is_india_job?: boolean;
  is_india_focused?: boolean;
  ats_platform?: string;
  skill_match_score?: number;
}

interface ApplicationRecord {
  id: string;
  job_id: string;
  job_title?: string;
  company_name?: string;
  job_location?: string;
  salary_min_inr?: number;
  salary_max_inr?: number;
  is_verified_company?: boolean;
  is_india_job?: boolean;
  status: string;
  match_score?: number;
  final_match_score?: number;
  ats_platform?: string;
  confirmation_screenshot_path?: string;
  error_message?: string;
  created_at?: string;
}

export default function AutoApplyPage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const apiOrigin = getApiBaseUrl().replace(/\/api\/v1\/?$/, "");
  const [enabled, setEnabled] = useState(true);
  const [fullyAuto, setFullyAuto] = useState(false);
  const [threshold, setThreshold] = useState(45);
  const [maxApplications, setMaxApplications] = useState(10);
  const [isStarting, setIsStarting] = useState(false);

  const { data: jobs, isLoading: jobsLoading, refetch: refetchJobs } = useJobs(0, 50);
  const { data: applications, isLoading: applicationsLoading, refetch: refetchApplications } = useApplications(
    undefined,
    0,
    100
  );

  const jobMap = useMemo(() => {
    const map = new Map<string, JobRecord>();
    ((jobs || []) as JobRecord[]).forEach((item) => map.set(item.id, item));
    return map;
  }, [jobs]);

  const cards = useMemo(() => {
    const appRows = ((applications || []) as ApplicationRecord[]).slice().sort((a, b) => {
      const left = new Date(a.created_at ?? 0).getTime();
      const right = new Date(b.created_at ?? 0).getTime();
      return right - left;
    });
    if (appRows.length > 0) {
      return appRows.map((row) => {
        const job = jobMap.get(row.job_id);
        const score = Number(row.final_match_score ?? row.match_score ?? job?.skill_match_score ?? 0) * 100;
        return {
          key: row.id,
          title: row.job_title ?? job?.title ?? "Untitled role",
          company: row.company_name ?? job?.company ?? "Unknown company",
          location: row.job_location ?? job?.location,
          salaryMinInr: row.salary_min_inr ?? job?.salary_min_inr,
          salaryMaxInr: row.salary_max_inr ?? job?.salary_max_inr,
          matchScore: Math.max(0, Math.min(100, score)),
          status: (row.status || "queued") as any,
          isVerifiedCompany: Boolean(row.is_verified_company ?? job?.is_verified_company ?? job?.is_verified_job),
          isIndiaJob: Boolean(row.is_india_job ?? job?.is_india_job ?? job?.is_india_focused),
          atsPlatform: row.ats_platform ?? job?.ats_platform,
          screenshotPath: row.confirmation_screenshot_path
            ? `${apiOrigin}${row.confirmation_screenshot_path}`
            : undefined,
          errorMessage: row.error_message,
        };
      });
    }
    return ((jobs || []) as JobRecord[]).slice(0, 12).map((job, idx) => {
      const score = Number(job.skill_match_score ?? 0.6 + (idx % 4) * 0.08) * 100;
      return {
        key: job.id,
        title: job.title,
        company: job.company,
        location: job.location,
        salaryMinInr: job.salary_min_inr,
        salaryMaxInr: job.salary_max_inr,
        matchScore: Math.max(0, Math.min(100, score)),
        status: "queued" as const,
        isVerifiedCompany: Boolean(job.is_verified_company ?? job.is_verified_job),
        isIndiaJob: Boolean(job.is_india_job ?? job.is_india_focused),
        atsPlatform: job.ats_platform,
          screenshotPath: undefined,
        errorMessage: undefined,
      };
    });
  }, [apiOrigin, applications, jobMap, jobs]);

  const dailyLimit = (user?.subscription_plan || "FREE").toUpperCase() === "PRO" ? 30 : 10;
  const submittedCount = cards.filter((item) => ["submitted", "applied", "auto_applied"].includes(item.status)).length;
  const inFlightCount = cards.filter((item) => ["queued", "processing"].includes(item.status)).length;
  const failedCount = cards.filter((item) => item.status === "failed").length;
  const readiness = cards.length ? Math.round((submittedCount / cards.length) * 100) : 0;

  const startAutoApply = async () => {
    if (!enabled) return;
    setIsStarting(true);
    try {
      const mode = fullyAuto ? "fully_auto" : "assisted";
      await agentsApi.runAutoApply({
        threshold: Number(threshold) / 100,
        max_applications: Math.max(1, Math.min(maxApplications, dailyLimit)),
        mode,
      });
      toast({
        title: "Auto Apply queued",
        description:
          mode === "fully_auto"
            ? "Fully Auto mode started. Submitted applications will include screenshot proof."
            : "Assisted mode started. Forms will be prefilled and kept for confirmation.",
        variant: "success",
      });
      await Promise.all([refetchApplications(), refetchJobs()]);
    } catch (error) {
      toast({
        title: "Failed to start Auto Apply",
        description: getErrorMessage(error),
        variant: "destructive",
      });
    } finally {
      setIsStarting(false);
    }
  };

  const loading = jobsLoading || applicationsLoading;

  return (
    <PageContainer className="space-y-6">
      <section className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="section-heading">Auto Apply Engine</h1>
          <p className="section-subtitle">Production ATS automation with safety controls and screenshot evidence.</p>
        </div>
        <Badge variant={enabled ? "success" : "secondary"}>{enabled ? "Enabled" : "Disabled"}</Badge>
      </section>

      <section className="grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader>
            <CardTitle>Automation Controls</CardTitle>
            <CardDescription>Assisted mode is default. Fully Auto mode requires PRO.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="flex items-center justify-between rounded-lg border bg-muted/40 px-4 py-3">
              <div>
                <p className="font-medium">Enable Auto Apply</p>
                <p className="text-sm text-muted-foreground">Queue ATS-compatible jobs for application workflow.</p>
              </div>
              <Switch checked={enabled} onCheckedChange={setEnabled} />
            </div>

            <div className="flex items-center justify-between rounded-lg border bg-muted/40 px-4 py-3">
              <div>
                <p className="font-medium">Fully Auto Mode</p>
                <p className="text-sm text-muted-foreground">Auto-submit forms and capture screenshot proof.</p>
              </div>
              <Switch
                checked={fullyAuto}
                onCheckedChange={(checked) => {
                  if (checked && (user?.subscription_plan || "FREE").toUpperCase() !== "PRO") {
                    toast({
                      title: "PRO required",
                      description: "Fully Auto mode is available for PRO plan only.",
                      variant: "default",
                    });
                    return;
                  }
                  setFullyAuto(checked);
                }}
              />
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between text-sm">
                <p className="font-medium">Match threshold</p>
                <p className="text-muted-foreground">{threshold}%</p>
              </div>
              <Input
                type="range"
                min={20}
                max={95}
                value={threshold}
                onChange={(event) => setThreshold(Number(event.target.value))}
                className="h-2 cursor-pointer p-0"
              />
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between text-sm">
                <p className="font-medium">Max applications this run</p>
                <p className="text-muted-foreground">
                  {Math.min(maxApplications, dailyLimit)} / {dailyLimit}
                </p>
              </div>
              <Input
                type="number"
                min={1}
                max={dailyLimit}
                value={maxApplications}
                onChange={(event) => {
                  const next = Number(event.target.value);
                  setMaxApplications(Number.isFinite(next) ? Math.max(1, Math.min(dailyLimit, next)) : 10);
                }}
              />
            </div>

            <Button
              onClick={startAutoApply}
              disabled={!enabled || isStarting}
              isLoading={isStarting}
              className="w-full sm:w-auto"
            >
              <PlayCircle className="mr-2 h-4 w-4" />
              Start Auto Apply
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Run Summary</CardTitle>
            <CardDescription>Live state of ATS processing.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="rounded-lg border bg-muted/40 px-3 py-2">
              <p className="text-xs text-muted-foreground">Queued / Processing</p>
              <p className="text-2xl font-semibold">{inFlightCount}</p>
            </div>
            <div className="rounded-lg border bg-muted/40 px-3 py-2">
              <p className="text-xs text-muted-foreground">Submitted</p>
              <p className="text-2xl font-semibold">{submittedCount}</p>
            </div>
            <div className="rounded-lg border bg-muted/40 px-3 py-2">
              <p className="text-xs text-muted-foreground">Failed</p>
              <p className="text-2xl font-semibold">{failedCount}</p>
            </div>
            <div className="space-y-1">
              <div className="flex items-center justify-between text-xs text-muted-foreground">
                <span>Submission ratio</span>
                <span>{readiness}%</span>
              </div>
              <Progress value={readiness} />
            </div>
            <p className="inline-flex items-center gap-1 text-xs text-muted-foreground">
              <ShieldCheck className="h-4 w-4 text-primary" />
              Daily limit: {dailyLimit} ({(user?.subscription_plan || "FREE").toUpperCase()})
            </p>
          </CardContent>
        </Card>
      </section>

      <section className="space-y-3">
        <h2 className="font-display text-xl font-semibold">Application Queue</h2>
        {loading ? (
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {Array.from({ length: 6 }).map((_, idx) => (
              <Skeleton key={idx} className="h-52" />
            ))}
          </div>
        ) : cards.length === 0 ? (
          <Card>
            <CardContent className="py-8 text-center text-muted-foreground">
              <p className="inline-flex items-center gap-2">
                <Bot className="h-4 w-4" />
                No jobs available for automation.
              </p>
            </CardContent>
          </Card>
        ) : (
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {cards.map((item) => (
              <AutoApplyJobItem
                key={item.key}
                title={item.title}
                company={item.company}
                location={item.location}
                salaryMinInr={item.salaryMinInr}
                salaryMaxInr={item.salaryMaxInr}
                matchScore={item.matchScore}
                status={item.status as any}
                isVerifiedCompany={item.isVerifiedCompany}
                isIndiaJob={item.isIndiaJob}
                atsPlatform={item.atsPlatform}
                screenshotPath={item.screenshotPath}
                errorMessage={item.errorMessage}
              />
            ))}
          </div>
        )}
      </section>

      {loading ? (
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading automation status...
        </div>
      ) : null}
    </PageContainer>
  );
}
