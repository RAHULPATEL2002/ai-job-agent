"use client";

import { useMemo, useState } from "react";
import { Bot, CheckCircle2, Loader2, PlayCircle } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import { useResumes } from "@/hooks/useResumes";
import { agentsApi } from "@/lib/api";
import { logger } from "@/lib/logger";

interface AgentSpec {
  id: "resume_analyzer" | "job_searcher" | "auto_applier" | "followup_agent";
  title: string;
  description: string;
}

const agents: AgentSpec[] = [
  {
    id: "resume_analyzer",
    title: "Resume Analyzer",
    description: "Extracts normalized skills, experience and profile signals.",
  },
  {
    id: "job_searcher",
    title: "Job Discovery",
    description: "Fetches and ranks new opportunities for your profile.",
  },
  {
    id: "auto_applier",
    title: "Auto Apply",
    description: "Submits high-confidence matches automatically.",
  },
  {
    id: "followup_agent",
    title: "Followup Agent",
    description: "Runs followup workflow for pending referral/application threads.",
  },
];

interface ResumeLite {
  id: string;
  file_name?: string;
  file_url?: string;
}

export default function AgentsPage() {
  const { toast } = useToast();
  const { data: resumes, isLoading } = useResumes();

  const [selectedResumeId, setSelectedResumeId] = useState("");
  const [runningAgent, setRunningAgent] = useState<string | null>(null);
  const [results, setResults] = useState<Record<string, unknown>>({});

  const resumeItems = useMemo(() => (resumes || []) as ResumeLite[], [resumes]);

  const runAgent = async (agent: AgentSpec) => {
    if (!selectedResumeId && agent.id !== "followup_agent") {
      toast({
        title: "Select a resume first",
        description: "Agents require a resume context to run.",
        variant: "destructive",
      });
      return;
    }

    setRunningAgent(agent.id);
    try {
      let response;
      switch (agent.id) {
        case "resume_analyzer":
          response = await agentsApi.analyzeResume(selectedResumeId);
          break;
        case "job_searcher":
          response = await agentsApi.searchJobs(selectedResumeId);
          break;
        case "auto_applier":
          response = await agentsApi.autoApply(selectedResumeId);
          break;
        case "followup_agent":
          response = await agentsApi.sendFollowups();
          break;
        default:
          return;
      }

      setResults((prev) => ({ ...prev, [agent.id]: response.data }));
      toast({
        title: `${agent.title} completed`,
        description: "Run finished successfully.",
        variant: "success",
      });
    } catch (error) {
      logger.error("agent_run_failed", error);
      toast({
        title: `${agent.title} failed`,
        description: "Check backend logs for details.",
        variant: "destructive",
      });
    } finally {
      setRunningAgent(null);
    }
  };

  return (
    <PageContainer className="space-y-6">
      <section>
        <h1 className="section-heading">AI Agents</h1>
        <p className="section-subtitle">Run orchestration modules manually and inspect output snapshots.</p>
      </section>

      <Card>
        <CardHeader>
          <CardTitle>Execution Context</CardTitle>
          <CardDescription>Pick the resume profile used for analysis and discovery agents.</CardDescription>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <Skeleton className="h-10 w-full" />
          ) : (
            <Select value={selectedResumeId} onValueChange={setSelectedResumeId}>
              <SelectTrigger>
                <SelectValue placeholder="Select resume profile" />
              </SelectTrigger>
              <SelectContent>
                {resumeItems.map((resume) => (
                  <SelectItem key={resume.id} value={resume.id}>
                    {(resume.file_name ?? resume.file_url ?? "Resume").split("/").pop()}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}
        </CardContent>
      </Card>

      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {agents.map((agent) => {
          const isRunning = runningAgent === agent.id;
          const hasResult = results[agent.id] !== undefined;

          return (
            <Card key={agent.id}>
              <CardHeader>
                <CardTitle className="inline-flex items-center gap-2 text-base">
                  <Bot className="h-4 w-4 text-primary" />
                  {agent.title}
                </CardTitle>
                <CardDescription>{agent.description}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {hasResult ? (
                  <Badge variant="success" className="inline-flex items-center gap-1">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Completed
                  </Badge>
                ) : (
                  <Badge variant="outline">Not run yet</Badge>
                )}

                <Button fullWidth disabled={isRunning} isLoading={isRunning} onClick={() => void runAgent(agent)}>
                  {isRunning ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <PlayCircle className="mr-2 h-4 w-4" />}
                  {isRunning ? "Running" : "Run Agent"}
                </Button>

                {hasResult ? (
                  <pre className="max-h-44 overflow-auto rounded-lg border bg-muted/40 p-2 text-[11px] text-muted-foreground">
                    {JSON.stringify(results[agent.id], null, 2)}
                  </pre>
                ) : null}
              </CardContent>
            </Card>
          );
        })}
      </section>
    </PageContainer>
  );
}
