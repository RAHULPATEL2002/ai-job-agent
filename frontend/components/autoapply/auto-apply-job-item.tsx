"use client";

import { memo } from "react";
import { AlertTriangle, CheckCircle2, Clock3, Image as ImageIcon, ShieldCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";

export type AutoApplyStatus =
  | "queued"
  | "processing"
  | "submitted"
  | "failed"
  | "applied"
  | "auto_applied"
  | "viewed"
  | "interview"
  | "offer"
  | "rejected"
  | "accepted";

interface AutoApplyJobItemProps {
  title: string;
  company: string;
  location?: string;
  salaryMinInr?: number;
  salaryMaxInr?: number;
  matchScore: number;
  status: AutoApplyStatus;
  isVerifiedCompany?: boolean;
  isIndiaJob?: boolean;
  atsPlatform?: string;
  screenshotPath?: string;
  errorMessage?: string;
}

function formatSalary(min?: number, max?: number): string {
  if (min == null && max == null) return "Salary not disclosed";
  const format = (value: number) => new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(value);
  if (min != null && max != null) return `INR ${format(min)} - INR ${format(max)}`;
  if (min != null) return `INR ${format(min)}+`;
  return `Up to INR ${format(max as number)}`;
}

function statusVariant(status: AutoApplyStatus): "success" | "warning" | "destructive" | "secondary" | "outline" {
  if (status === "submitted" || status === "applied" || status === "auto_applied") return "success";
  if (status === "processing" || status === "queued") return "warning";
  if (status === "failed" || status === "rejected") return "destructive";
  if (status === "offer" || status === "accepted") return "secondary";
  return "outline";
}

function statusLabel(status: AutoApplyStatus): string {
  if (status === "auto_applied") return "Submitted";
  if (status === "applied") return "Submitted";
  return status.charAt(0).toUpperCase() + status.slice(1);
}

function AutoApplyJobItemComponent({
  title,
  company,
  location,
  salaryMinInr,
  salaryMaxInr,
  matchScore,
  status,
  isVerifiedCompany,
  isIndiaJob,
  atsPlatform,
  screenshotPath,
  errorMessage,
}: AutoApplyJobItemProps) {
  const normalizedScore = Math.max(0, Math.min(100, Number(matchScore || 0)));

  return (
    <Card>
      <CardContent className="space-y-3 pt-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="font-medium">{title}</p>
            <p className="text-sm text-muted-foreground">{company}</p>
          </div>
          <Badge variant={statusVariant(status)}>{statusLabel(status)}</Badge>
        </div>

        <div className="flex flex-wrap gap-2">
          {isVerifiedCompany ? (
            <Badge variant="success" className="inline-flex items-center gap-1">
              <ShieldCheck className="h-3 w-3" />
              Verified
            </Badge>
          ) : null}
          {isIndiaJob ? <Badge variant="secondary">India</Badge> : null}
          {atsPlatform ? <Badge variant="outline">{atsPlatform.toUpperCase()}</Badge> : null}
        </div>

        <div className="space-y-1 text-xs text-muted-foreground">
          {location ? <p>{location}</p> : null}
          <p>{formatSalary(salaryMinInr, salaryMaxInr)}</p>
        </div>

        <div className="space-y-1">
          <div className="flex items-center justify-between text-xs text-muted-foreground">
            <span>Match confidence</span>
            <span>{Math.round(normalizedScore)}%</span>
          </div>
          <Progress value={normalizedScore} />
        </div>

        <div className="flex flex-wrap gap-2">
          {status === "processing" || status === "queued" ? (
            <Button variant="outline" size="sm" disabled>
              <Clock3 className="mr-2 h-4 w-4" />
              {status === "queued" ? "Queued" : "Processing"}
            </Button>
          ) : null}
          {status === "submitted" || status === "applied" || status === "auto_applied" ? (
            <Button variant="outline" size="sm" disabled>
              <CheckCircle2 className="mr-2 h-4 w-4" />
              Submitted
            </Button>
          ) : null}
          {status === "failed" ? (
            <Button variant="outline" size="sm" disabled>
              <AlertTriangle className="mr-2 h-4 w-4" />
              Failed
            </Button>
          ) : null}
          {screenshotPath ? (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => window.open(screenshotPath, "_blank", "noopener,noreferrer")}
            >
              <ImageIcon className="mr-2 h-4 w-4" />
              View Screenshot
            </Button>
          ) : null}
        </div>

        {status === "failed" && errorMessage ? (
          <p className="text-xs text-destructive">{errorMessage}</p>
        ) : null}
      </CardContent>
    </Card>
  );
}

export const AutoApplyJobItem = memo(AutoApplyJobItemComponent);
