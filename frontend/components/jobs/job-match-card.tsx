"use client";

import { memo } from "react";
import { Briefcase, ExternalLink, IndianRupee, MapPin, Sparkles } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

export interface MatchedJobItem {
  id: string;
  title: string;
  company: string;
  location?: string;
  apply_url?: string;
  job_city?: string;
  job_country?: string;
  salary_min_inr?: number;
  salary_max_inr?: number;
  experience_min?: number;
  experience_max?: number;
  is_internship?: boolean;
  is_fresher_friendly?: boolean;
  is_verified_job?: boolean;
  is_verified_company?: boolean;
  is_india_job?: boolean;
  ats_platform?: string;
  similarity_score?: number;
  match_score?: number;
  final_score?: number;
}

interface JobMatchCardProps {
  item: MatchedJobItem;
}

function formatSalary(min?: number, max?: number): string {
  if (min == null && max == null) return "Salary not disclosed";
  const fmt = (value: number) =>
    new Intl.NumberFormat("en-IN", {
      maximumFractionDigits: 0,
    }).format(value);
  if (min != null && max != null) return `INR ${fmt(min)} - INR ${fmt(max)}`;
  if (min != null) return `INR ${fmt(min)}+`;
  return `Up to INR ${fmt(max as number)}`;
}

function formatExperience(min?: number, max?: number): string {
  if (min == null && max == null) return "Experience not specified";
  if (min != null && max != null) return `${min}-${max} years`;
  if (min != null) return `${min}+ years`;
  return `Up to ${max} years`;
}

function JobMatchCardComponent({ item }: JobMatchCardProps) {
  const similarity = Math.max(0, Math.min(1, Number(item.similarity_score ?? 0)));
  const match = Math.max(0, Math.min(2, Number(item.match_score ?? similarity)));
  const locationLabel =
    item.job_city && item.job_country
      ? `${item.job_city}, ${item.job_country}`
      : item.location || "India";

  return (
    <Card className="transition-transform duration-200 hover:-translate-y-0.5 hover:shadow-surface-md">
      <CardContent className="pt-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-lg font-semibold leading-tight">{item.title}</h3>
              {item.is_verified_job ? <Badge variant="success">Verified</Badge> : null}
              {item.is_internship ? <Badge variant="secondary">Internship</Badge> : null}
              {item.is_fresher_friendly ? <Badge variant="outline">Fresher Friendly</Badge> : null}
            </div>

            <p className="font-medium text-muted-foreground">{item.company}</p>

            <div className="flex flex-wrap items-center gap-3 text-sm text-muted-foreground">
              <p className="inline-flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5" />
                {locationLabel}
              </p>
              <p className="inline-flex items-center gap-1">
                <IndianRupee className="h-3.5 w-3.5" />
                {formatSalary(item.salary_min_inr, item.salary_max_inr)}
              </p>
              <p className="inline-flex items-center gap-1">
                <Briefcase className="h-3.5 w-3.5" />
                {formatExperience(item.experience_min, item.experience_max)}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3 text-sm">
              <p className="inline-flex items-center gap-1 font-medium">
                <Sparkles className="h-4 w-4 text-accent" />
                Similarity {(similarity * 100).toFixed(1)}%
              </p>
              <p className="font-medium text-muted-foreground">Final Score {match.toFixed(2)}</p>
            </div>
          </div>

          <Button
            variant="accent"
            disabled={!item.apply_url}
            onClick={() => {
              if (!item.apply_url) return;
              window.open(item.apply_url, "_blank", "noopener,noreferrer");
            }}
          >
            Apply on Company Website
            <ExternalLink className="ml-2 h-4 w-4" />
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

export const JobMatchCard = memo(JobMatchCardComponent);
