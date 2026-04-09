"use client";

import { useCallback, useMemo, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { AlertCircle, Search } from "lucide-react";
import type { AxiosError } from "axios";

import { JobMatchCard, type MatchedJobItem } from "@/components/jobs/job-match-card";
import { JobMatchSkeletonList } from "@/components/jobs/job-match-skeleton-list";
import { PageContainer } from "@/components/layout/page-container";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useJobsSearch, useMatchedJobs } from "@/hooks/useJobs";
import { useResumeMatches } from "@/hooks/useResumes";
import { useDebouncedValue } from "@/hooks/useDebouncedValue";

const PAGE_SIZE = 5;
const CATALOG_PAGE_SIZE = 50;

function getErrorMessage(error: unknown): string {
  const axiosError = error as AxiosError<{ detail?: string }>;
  if (axiosError?.response?.data?.detail) return axiosError.response.data.detail;
  if (axiosError?.message) return axiosError.message;
  return "Failed to fetch matched jobs.";
}

export default function JobsPage() {
  const searchParams = useSearchParams();
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const [resumeDraft, setResumeDraft] = useState("");
  const [submittedQuery, setSubmittedQuery] = useState("");
  const [limit, setLimit] = useState(10);
  const [internshipMode, setInternshipMode] = useState(false);
  const [viewMode, setViewMode] = useState<"match" | "catalog">("match");
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE);
  const [catalogPage, setCatalogPage] = useState(0);
  const uploadedResumeId = searchParams.get("resume_id");

  const debouncedQuery = useDebouncedValue(submittedQuery, 350);
  const catalogQuery = useDebouncedValue(resumeDraft.trim(), 350);
  const { data: matches = [], isLoading, isFetching, error } = useMatchedJobs(
    debouncedQuery,
    limit,
    internshipMode
  );
  const {
    data: catalogData,
    isLoading: catalogLoading,
    isFetching: catalogFetching,
    error: catalogError,
  } = useJobsSearch({
    skip: catalogPage * CATALOG_PAGE_SIZE,
    limit: CATALOG_PAGE_SIZE,
    q: catalogQuery || undefined,
    internshipMode,
    enabled: viewMode === "catalog",
  });
  const {
    data: resumeMatchPayload,
    isFetching: isPollingResumeMatches,
  } = useResumeMatches(uploadedResumeId, 20);

  const normalizedMatches = useMemo(() => {
    return (matches as MatchedJobItem[]).map((item) => ({
      ...item,
      similarity_score: Math.max(0, Math.min(1, Number(item.similarity_score ?? 0))),
      match_score: Math.max(0, Math.min(2, Number(item.match_score ?? item.similarity_score ?? 0))),
      final_score: Math.max(0, Math.min(2, Number(item.final_score ?? item.match_score ?? 0))),
    }));
  }, [matches]);

  const uploadedResumeMatches = useMemo(() => {
    const payload = (resumeMatchPayload as {
      matches?: Array<{
        job_id: string;
        title: string;
        company: string;
        location?: string;
        job_url?: string;
        job_city?: string;
        job_country?: string;
        salary_min_inr?: number;
        salary_max_inr?: number;
        experience_min?: number;
        experience_max?: number;
        is_internship?: boolean;
        is_fresher_friendly?: boolean;
        is_verified_job?: boolean;
        similarity_score: number;
        match_score?: number;
        final_score?: number;
      }>;
    } | null);
    const rawMatches = payload?.matches ?? [];
    const normalized = rawMatches.map((item) => ({
      id: item.job_id,
      title: item.title,
      company: item.company,
      location: item.location,
      apply_url: item.job_url,
      job_city: item.job_city,
      job_country: item.job_country,
      salary_min_inr: item.salary_min_inr,
      salary_max_inr: item.salary_max_inr,
      experience_min: item.experience_min,
      experience_max: item.experience_max,
      is_internship: Boolean(item.is_internship),
      is_fresher_friendly: Boolean(item.is_fresher_friendly),
      is_verified_job: Boolean(item.is_verified_job),
      similarity_score: Math.max(0, Math.min(1, Number(item.similarity_score ?? 0))),
      match_score: Math.max(0, Math.min(2, Number(item.match_score ?? item.final_score ?? item.similarity_score ?? 0))),
      final_score: Math.max(0, Math.min(2, Number(item.final_score ?? item.match_score ?? item.similarity_score ?? 0))),
    })) as MatchedJobItem[];
    if (!internshipMode) return normalized;
    return normalized.filter((item) => item.is_internship);
  }, [internshipMode, resumeMatchPayload]);

  const hasQuery = debouncedQuery.trim().length >= 2;
  const activeMatches = useMemo(() => {
    if (hasQuery) return normalizedMatches;
    if (uploadedResumeId) return uploadedResumeMatches;
    return [];
  }, [hasQuery, normalizedMatches, uploadedResumeId, uploadedResumeMatches]);

  const visibleMatches = useMemo(
    () => activeMatches.slice(0, visibleCount),
    [activeMatches, visibleCount]
  );

  const hasMore = visibleCount < activeMatches.length;
  const catalogItems = useMemo(() => {
    const rows = (catalogData?.items ?? []) as MatchedJobItem[];
    return rows.map((item) => ({
      ...item,
      apply_url: item.apply_url ?? (item as { job_url?: string }).job_url,
      similarity_score: Math.max(0, Math.min(1, Number(item.similarity_score ?? 0))),
      match_score: Math.max(0, Math.min(2, Number(item.match_score ?? item.final_score ?? 0.5))),
      final_score: Math.max(0, Math.min(2, Number(item.final_score ?? item.match_score ?? 0.5))),
    }));
  }, [catalogData?.items]);
  const totalCatalogJobs = Number(catalogData?.total ?? 0);
  const totalCatalogPages = Math.max(1, Math.ceil(totalCatalogJobs / CATALOG_PAGE_SIZE));
  const canPrevCatalog = catalogPage > 0;
  const canNextCatalog = catalogPage + 1 < totalCatalogPages;
  const resumeProcessing = (resumeMatchPayload as { processing_status?: string } | null)?.processing_status === "processing";
  const resumeFailed = (resumeMatchPayload as { processing_status?: string } | null)?.processing_status === "failed";
  const resumeFailureMessage = (resumeMatchPayload as { processing_error?: string } | null)?.processing_error;
  const loading = isLoading || isFetching || (!!uploadedResumeId && !resumeMatchPayload && isPollingResumeMatches);
  const catalogPending = catalogLoading || catalogFetching;

  const autoResizeTextarea = useCallback(() => {
    const element = textareaRef.current;
    if (!element) return;
    element.style.height = "0px";
    element.style.height = `${element.scrollHeight}px`;
  }, []);

  const handleQueryChange = useCallback(
    (event: React.ChangeEvent<HTMLTextAreaElement>) => {
      setResumeDraft(event.target.value);
      setCatalogPage(0);
      autoResizeTextarea();
    },
    [autoResizeTextarea]
  );

  const runMatch = useCallback(() => {
    const trimmed = resumeDraft.trim();
    if (trimmed.length < 2) return;
    setVisibleCount(PAGE_SIZE);
    setSubmittedQuery(trimmed);
    setViewMode("match");
  }, [resumeDraft]);

  const errorMessage = useMemo(() => getErrorMessage(error), [error]);
  const catalogErrorMessage = useMemo(() => getErrorMessage(catalogError), [catalogError]);

  return (
    <PageContainer className="space-y-6">
      <section>
        <h1 className="section-heading">AI Job Finder</h1>
        <p className="section-subtitle">Match your resume with ingested jobs using semantic vector search.</p>
      </section>

      <Card>
        <CardHeader>
          <CardTitle>Resume Input</CardTitle>
          <CardDescription>Paste your resume summary, stack, or target role keywords.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Textarea
            ref={textareaRef}
            value={resumeDraft}
            onChange={handleQueryChange}
            placeholder="Example: Backend engineer with FastAPI, PostgreSQL, Redis, Celery, and cloud deployment experience..."
            className="max-h-[360px] min-h-[140px] resize-none overflow-y-auto"
          />

          <div className="flex flex-wrap items-center gap-3">
            <div className="inline-flex rounded-lg border p-1">
              <Button
                variant={viewMode === "match" ? "secondary" : "ghost"}
                size="sm"
                onClick={() => setViewMode("match")}
              >
                AI Match
              </Button>
              <Button
                variant={viewMode === "catalog" ? "secondary" : "ghost"}
                size="sm"
                onClick={() => setViewMode("catalog")}
              >
                Browse Jobs
              </Button>
            </div>
            <div className="inline-flex rounded-lg border p-1">
              <Button
                variant={internshipMode ? "ghost" : "secondary"}
                size="sm"
                onClick={() => {
                  setInternshipMode(false);
                  setVisibleCount(PAGE_SIZE);
                  setCatalogPage(0);
                }}
              >
                Jobs
              </Button>
              <Button
                variant={internshipMode ? "secondary" : "ghost"}
                size="sm"
                onClick={() => {
                  setInternshipMode(true);
                  setVisibleCount(PAGE_SIZE);
                  setCatalogPage(0);
                }}
              >
                Internships
              </Button>
            </div>
            <div className="w-24">
              <Input
                type="number"
                min={1}
                max={100}
                value={limit}
                onChange={(event) => {
                  const next = Number(event.target.value);
                  if (!Number.isFinite(next)) {
                    setLimit(10);
                    return;
                  }
                  setLimit(Math.min(100, Math.max(1, next)));
                }}
              />
            </div>
              <Button onClick={runMatch} disabled={resumeDraft.trim().length < 2 || loading} isLoading={loading}>
                <Search className="mr-2 h-4 w-4" />
                Find Matches
              </Button>
            <Badge variant="outline">Min 2 chars</Badge>
            {viewMode === "catalog" ? (
              <Badge variant="secondary">
                {catalogPending ? "Loading..." : `${totalCatalogJobs.toLocaleString()} jobs available`}
              </Badge>
            ) : null}
          </div>
        </CardContent>
      </Card>

      <section className="space-y-3">
        {viewMode === "catalog" ? (
          catalogPending ? (
            <JobMatchSkeletonList count={6} />
          ) : catalogError ? (
            <Card>
              <CardContent className="flex items-start gap-3 py-5 text-destructive">
                <AlertCircle className="mt-0.5 h-4 w-4" />
                <div>
                  <p className="font-medium">Catalog request failed</p>
                  <p className="text-sm opacity-90">{catalogErrorMessage}</p>
                </div>
              </CardContent>
            </Card>
          ) : catalogItems.length === 0 ? (
            <Card>
              <CardContent className="py-8 text-center text-muted-foreground">
                No jobs found for this filter.
              </CardContent>
            </Card>
          ) : (
            <>
              {catalogItems.map((item) => (
                <JobMatchCard key={item.id} item={item} />
              ))}
              <div className="flex items-center justify-between gap-3">
                <p className="text-sm text-muted-foreground">
                  Page {catalogPage + 1} of {totalCatalogPages}
                </p>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    onClick={() => setCatalogPage((value) => Math.max(0, value - 1))}
                    disabled={!canPrevCatalog || catalogPending}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="outline"
                    onClick={() => setCatalogPage((value) => value + 1)}
                    disabled={!canNextCatalog || catalogPending}
                  >
                    Next
                  </Button>
                </div>
              </div>
            </>
          )
        ) : !hasQuery && uploadedResumeId && resumeProcessing ? (
          <Card>
            <CardContent className="py-8 text-center text-muted-foreground">
              Processing uploaded resume and generating matches...
            </CardContent>
          </Card>
        ) : loading ? (
          <JobMatchSkeletonList count={4} />
        ) : !hasQuery && uploadedResumeId && resumeFailed ? (
          <Card>
            <CardContent className="flex items-start gap-3 py-5 text-destructive">
              <AlertCircle className="mt-0.5 h-4 w-4" />
              <div>
                <p className="font-medium">Resume processing failed</p>
                <p className="text-sm opacity-90">{resumeFailureMessage ?? "Embedding generation failed."}</p>
              </div>
            </CardContent>
          </Card>
        ) : error ? (
          <Card>
            <CardContent className="flex items-start gap-3 py-5 text-destructive">
              <AlertCircle className="mt-0.5 h-4 w-4" />
              <div>
                <p className="font-medium">Request failed</p>
                <p className="text-sm opacity-90">{errorMessage}</p>
              </div>
            </CardContent>
          </Card>
        ) : (hasQuery || uploadedResumeId) && activeMatches.length === 0 ? (
          <Card>
            <CardContent className="py-8 text-center text-muted-foreground">
              No matching jobs were found for this input.
            </CardContent>
          </Card>
        ) : (
          <>
            {visibleMatches.map((item) => (
              <JobMatchCard key={item.id} item={item} />
            ))}
            {hasMore ? (
              <Button variant="outline" onClick={() => setVisibleCount((count) => count + PAGE_SIZE)}>
                Load more results
              </Button>
            ) : null}
          </>
        )}
      </section>
    </PageContainer>
  );
}
