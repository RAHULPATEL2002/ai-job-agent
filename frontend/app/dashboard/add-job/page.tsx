"use client";

import { useCallback, useState } from "react";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { Loader2, PlusCircle } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/components/ui/toast";
import { jobsApi } from "@/lib/api";
import { logger } from "@/lib/logger";

const employmentTypes = ["Full-time", "Part-time", "Contract", "Internship"];

export default function AddJobPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [isLoading, setIsLoading] = useState(false);
  const [formData, setFormData] = useState({
    title: "",
    company: "",
    location: "",
    description: "",
    jobUrl: "",
    employmentType: "Full-time",
    salaryRange: "",
  });

  const handleSubmit = useCallback(
    async (event: React.FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      setIsLoading(true);
      try {
        await jobsApi.ingest({
          source_name: "Manual",
          source_base_url: "https://manual-entry.local",
          title: formData.title,
          company: formData.company,
          location: formData.location || undefined,
          description: formData.description,
          job_url: formData.jobUrl,
          employment_type: formData.employmentType,
          salary_range: formData.salaryRange || undefined,
        });

        queryClient.invalidateQueries({ queryKey: ["jobs"] });
        toast({
          title: "Job added",
          description: "Manual job entry was saved successfully.",
          variant: "success",
        });
        router.push("/dashboard/jobs");
      } catch (error) {
        logger.error("Failed to add job", error);
        toast({
          title: "Could not add job",
          description: "Please verify required fields and try again.",
          variant: "destructive",
        });
      } finally {
        setIsLoading(false);
      }
    },
    [formData, queryClient, router, toast]
  );

  return (
    <PageContainer className="space-y-6">
      <section>
        <h1 className="section-heading">Add Manual Job</h1>
        <p className="section-subtitle">Insert a role from external sources not yet ingested automatically.</p>
      </section>

      <Card>
        <CardHeader>
          <CardTitle>Job Details</CardTitle>
          <CardDescription>All required fields are marked by validation in the browser.</CardDescription>
        </CardHeader>
        <CardContent>
          <form className="space-y-4" onSubmit={handleSubmit}>
            <div className="grid gap-4 md:grid-cols-2">
              <div className="space-y-1.5">
                <label className="text-sm font-medium">Job title</label>
                <Input
                  required
                  value={formData.title}
                  onChange={(event) => setFormData((prev) => ({ ...prev, title: event.target.value }))}
                  placeholder="Senior Backend Engineer"
                />
              </div>
              <div className="space-y-1.5">
                <label className="text-sm font-medium">Company</label>
                <Input
                  required
                  value={formData.company}
                  onChange={(event) => setFormData((prev) => ({ ...prev, company: event.target.value }))}
                  placeholder="Company Inc."
                />
              </div>
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              <div className="space-y-1.5">
                <label className="text-sm font-medium">Location</label>
                <Input
                  value={formData.location}
                  onChange={(event) => setFormData((prev) => ({ ...prev, location: event.target.value }))}
                  placeholder="Remote / New York, NY"
                />
              </div>
              <div className="space-y-1.5">
                <label className="text-sm font-medium">Employment type</label>
                <Select
                  value={formData.employmentType}
                  onValueChange={(value) => setFormData((prev) => ({ ...prev, employmentType: value }))}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {employmentTypes.map((type) => (
                      <SelectItem key={type} value={type}>
                        {type}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="text-sm font-medium">Job URL</label>
              <Input
                required
                type="url"
                value={formData.jobUrl}
                onChange={(event) => setFormData((prev) => ({ ...prev, jobUrl: event.target.value }))}
                placeholder="https://company.com/careers/job-id"
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-sm font-medium">Salary range</label>
              <Input
                value={formData.salaryRange}
                onChange={(event) => setFormData((prev) => ({ ...prev, salaryRange: event.target.value }))}
                placeholder="$120k - $150k"
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-sm font-medium">Job description</label>
              <Textarea
                required
                value={formData.description}
                onChange={(event) => setFormData((prev) => ({ ...prev, description: event.target.value }))}
                placeholder="Paste full job description..."
                className="min-h-[180px]"
              />
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <Button type="button" variant="outline" onClick={() => router.back()}>
                Cancel
              </Button>
              <Button type="submit" isLoading={isLoading}>
                {isLoading ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <PlusCircle className="mr-2 h-4 w-4" />}
                Save job
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </PageContainer>
  );
}
