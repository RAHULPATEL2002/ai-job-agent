"use client";

import { useMemo, useState } from "react";
import { FileText, Trash2 } from "lucide-react";

import { ResumeUpload } from "@/components/resume/resume-upload";
import { PageContainer } from "@/components/layout/page-container";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import { useDeleteResume, useResumes } from "@/hooks/useResumes";
import { agentsApi } from "@/lib/api";
import { getErrorMessage } from "@/lib/utils";

interface ResumeItem {
  id: string;
  file_name: string;
  experience_years: number;
  processing_status: "processing" | "completed" | "failed";
  has_embedding: boolean;
  uploaded_at: string;
  is_active: boolean;
  skills?: { skill_name: string }[];
}

interface ResumeAnalysisPayload {
  status: string;
  analysis?: {
    resume_score?: number;
    recommendations?: string[];
    summary_metrics?: {
      word_count?: number;
      skill_count?: number;
    };
  };
}

function statusBadge(status: ResumeItem["processing_status"]) {
  if (status === "completed") return <Badge variant="success">Completed</Badge>;
  if (status === "failed") return <Badge variant="destructive">Failed</Badge>;
  return <Badge variant="outline">Processing</Badge>;
}

export default function ResumesPage() {
  const { toast } = useToast();
  const { data: resumes, isLoading } = useResumes();
  const { mutate: deleteResume } = useDeleteResume();
  const [analyzingId, setAnalyzingId] = useState<string | null>(null);
  const [analysisByResumeId, setAnalysisByResumeId] = useState<Record<string, ResumeAnalysisPayload>>({});

  const items = useMemo(() => (resumes || []) as ResumeItem[], [resumes]);

  const runAnalysis = async (resumeId: string) => {
    setAnalyzingId(resumeId);
    try {
      const response = await agentsApi.analyzeResume(resumeId);
      setAnalysisByResumeId((prev) => ({ ...prev, [resumeId]: response.data as ResumeAnalysisPayload }));
      toast({
        title: "AI review completed",
        description: "Resume recommendations are ready.",
        variant: "success",
      });
    } catch (error) {
      toast({
        title: "AI review failed",
        description: getErrorMessage(error),
        variant: "destructive",
      });
    } finally {
      setAnalyzingId(null);
    }
  };

  return (
    <PageContainer className="space-y-6">
      <section>
        <h1 className="section-heading">Resume Vault</h1>
        <p className="section-subtitle">
          Upload your latest resume to trigger embedding and semantic job matching.
        </p>
      </section>

      <ResumeUpload />

      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {isLoading ? (
          Array.from({ length: 6 }).map((_, idx) => <Skeleton key={idx} className="h-48" />)
        ) : items.length === 0 ? (
          <Card className="md:col-span-2 xl:col-span-3">
            <CardContent className="py-10 text-center text-muted-foreground">
              <p className="inline-flex items-center gap-2">
                <FileText className="h-4 w-4" />
                No resume uploaded yet.
              </p>
            </CardContent>
          </Card>
        ) : (
          items.map((resume) => (
            <Card key={resume.id}>
              <CardHeader>
                <CardTitle className="text-base">{resume.file_name}</CardTitle>
                <CardDescription>{resume.experience_years} years experience</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="flex items-center gap-2">
                  {statusBadge(resume.processing_status)}
                  {resume.has_embedding ? <Badge variant="secondary">Embedded</Badge> : null}
                </div>
                <p className="text-xs text-muted-foreground">
                  Uploaded {new Date(resume.uploaded_at).toLocaleString()}
                </p>

                <Button
                  variant="secondary"
                  fullWidth
                  isLoading={analyzingId === resume.id}
                  onClick={() => void runAnalysis(resume.id)}
                >
                  AI Resume Review
                </Button>

                {analysisByResumeId[resume.id]?.analysis ? (
                  <div className="space-y-2 rounded-lg border bg-muted/30 p-3 text-sm">
                    <p className="font-medium">
                      Score: {analysisByResumeId[resume.id]?.analysis?.resume_score ?? 0}/100
                    </p>
                    <p className="text-xs text-muted-foreground">
                      Words: {analysisByResumeId[resume.id]?.analysis?.summary_metrics?.word_count ?? 0} | Skills:{" "}
                      {analysisByResumeId[resume.id]?.analysis?.summary_metrics?.skill_count ?? 0}
                    </p>
                    <ul className="list-disc space-y-1 pl-4 text-xs text-muted-foreground">
                      {(analysisByResumeId[resume.id]?.analysis?.recommendations ?? []).slice(0, 3).map((rec) => (
                        <li key={rec}>{rec}</li>
                      ))}
                    </ul>
                  </div>
                ) : null}

                <Button
                  variant="outline"
                  fullWidth
                  onClick={() => {
                    deleteResume(resume.id);
                    toast({ title: "Resume removed", description: "Entry deleted from your profile." });
                  }}
                >
                  <Trash2 className="mr-2 h-4 w-4" />
                  Remove
                </Button>
              </CardContent>
            </Card>
          ))
        )}
      </section>
    </PageContainer>
  );
}
