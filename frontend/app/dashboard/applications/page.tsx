"use client";

import { useMemo } from "react";
import { Loader2, Trash2 } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useApplications, useDeleteApplication, useUpdateApplicationStatus } from "@/hooks/useApplications";

const statuses = [
  "queued",
  "processing",
  "submitted",
  "auto_applied",
  "applied",
  "viewed",
  "interview",
  "offer",
  "accepted",
  "rejected",
] as const;
type ApplicationStatus = (typeof statuses)[number];

const statusLabelMap: Record<ApplicationStatus, string> = {
  queued: "Queued",
  processing: "Processing",
  submitted: "Submitted",
  auto_applied: "Auto Applied",
  applied: "Applied",
  viewed: "Viewed",
  interview: "Interview",
  offer: "Offer",
  accepted: "Accepted",
  rejected: "Rejected",
};

const statusVariantMap: Record<ApplicationStatus, "secondary" | "default" | "warning" | "success" | "destructive"> = {
  queued: "secondary",
  processing: "warning",
  submitted: "default",
  auto_applied: "success",
  applied: "secondary",
  viewed: "default",
  interview: "warning",
  offer: "success",
  accepted: "success",
  rejected: "destructive",
};

interface ApplicationRow {
  id: string;
  job_title?: string;
  company_name?: string;
  match_score?: number;
  status: ApplicationStatus;
}

export default function ApplicationsPage() {
  const { data: applications, isLoading } = useApplications();
  const { mutate: updateStatus } = useUpdateApplicationStatus();
  const { mutate: deleteApplication } = useDeleteApplication();

  const grouped = useMemo(() => {
    const initial = statuses.reduce<Record<ApplicationStatus, ApplicationRow[]>>(
      (acc, status) => {
        acc[status] = [];
        return acc;
      },
      {} as Record<ApplicationStatus, ApplicationRow[]>
    );

    ((applications || []) as ApplicationRow[]).forEach((item) => {
      if (initial[item.status]) {
        initial[item.status].push(item);
      }
    });

    return initial;
  }, [applications]);

  return (
    <PageContainer className="space-y-6">
      <section>
        <h1 className="section-heading">Applications</h1>
        <p className="section-subtitle">Track job pipeline stages with quick status updates.</p>
      </section>

      {isLoading ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 6 }).map((_, idx) => (
            <Skeleton key={idx} className="h-44" />
          ))}
        </div>
      ) : (
        <div className="grid gap-4 xl:grid-cols-3">
          {statuses.map((status) => (
            <Card key={status} className="min-h-[280px]">
              <CardHeader>
                <CardTitle className="flex items-center justify-between text-base">
                  {statusLabelMap[status]}
                  <Badge variant={statusVariantMap[status]}>{grouped[status].length}</Badge>
                </CardTitle>
                <CardDescription>Current stage workload</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {grouped[status].length === 0 ? (
                  <div className="rounded-lg border border-dashed p-4 text-sm text-muted-foreground">
                    No applications in this stage.
                  </div>
                ) : (
                  grouped[status].map((app) => {
                    const score = Math.round(Math.max(0, Math.min(1, Number(app.match_score ?? 0))) * 100);
                    return (
                      <div key={app.id} className="space-y-2 rounded-lg border bg-muted/30 p-3">
                        <div>
                          <p className="font-medium">{app.job_title || "Unknown role"}</p>
                          <p className="text-xs text-muted-foreground">{app.company_name || "Unknown company"}</p>
                        </div>

                        <div className="space-y-1">
                          <div className="flex justify-between text-xs text-muted-foreground">
                            <span>Match score</span>
                            <span>{score}%</span>
                          </div>
                          <Progress value={score} />
                        </div>

                        <div className="flex items-center gap-2">
                          <Select
                            value={app.status}
                            onValueChange={(nextStatus) =>
                              updateStatus({ id: app.id, status: nextStatus as ApplicationStatus })
                            }
                          >
                            <SelectTrigger className="h-8 text-xs">
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              {statuses.map((option) => (
                                <SelectItem key={option} value={option}>
                                  {statusLabelMap[option]}
                                </SelectItem>
                              ))}
                            </SelectContent>
                          </Select>
                          <Button
                            size="icon"
                            variant="ghost"
                            className="h-8 w-8"
                            onClick={() => deleteApplication(app.id)}
                            aria-label="Delete application"
                          >
                            <Trash2 className="h-4 w-4 text-destructive" />
                          </Button>
                        </div>
                      </div>
                    );
                  })
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {isLoading ? (
        <div className="inline-flex items-center gap-2 text-sm text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading applications...
        </div>
      ) : null}
    </PageContainer>
  );
}
