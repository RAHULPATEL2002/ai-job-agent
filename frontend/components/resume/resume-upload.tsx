"use client";

import { useCallback, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { FileText, Loader2, UploadCloud, X } from "lucide-react";

import { resumeApi } from "@/lib/api";
import { getErrorMessage } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { useToast } from "@/components/ui/toast";

const MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024;
const ACCEPTED_EXTENSIONS = [".pdf", ".docx"];

function formatBytes(value: number): string {
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / (1024 * 1024)).toFixed(2)} MB`;
}

export function ResumeUpload() {
  const router = useRouter();
  const { toast } = useToast();
  const inputRef = useRef<HTMLInputElement | null>(null);

  const [file, setFile] = useState<File | null>(null);
  const [experienceYears, setExperienceYears] = useState("3");
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const preview = useMemo(() => {
    if (!file) return null;
    return {
      name: file.name,
      size: formatBytes(file.size),
    };
  }, [file]);

  const reset = useCallback(() => {
    setFile(null);
    setProgress(0);
    setErrorMessage(null);
    setSuccessMessage(null);
    if (inputRef.current) inputRef.current.value = "";
  }, []);

  const validateFile = useCallback((candidate: File | null): string | null => {
    if (!candidate) return "Please select a resume file.";
    const lowerName = candidate.name.toLowerCase();
    const validExtension = ACCEPTED_EXTENSIONS.some((ext) => lowerName.endsWith(ext));
    if (!validExtension) return "Only PDF and DOCX files are supported.";
    if (candidate.size > MAX_FILE_SIZE_BYTES) return "File too large. Max 5MB allowed.";
    return null;
  }, []);

  const assignFile = useCallback(
    (candidate: File | null) => {
      const validationError = validateFile(candidate);
      if (validationError) {
        setFile(null);
        setErrorMessage(validationError);
        return;
      }
      setFile(candidate);
      setErrorMessage(null);
      setSuccessMessage(null);
    },
    [validateFile]
  );

  const handleUpload = useCallback(async () => {
    const validationError = validateFile(file);
    if (validationError) {
      setErrorMessage(validationError);
      return;
    }
    if (!file) return;

    setUploading(true);
    setProgress(0);
    setErrorMessage(null);
    setSuccessMessage(null);

    try {
      const response = await resumeApi.upload(
        file,
        Math.max(0, Number(experienceYears) || 0),
        (percent) => setProgress(percent)
      );
      const payload = response.data as { resume_id: string; message?: string };
      setProgress(100);
      setSuccessMessage(payload.message ?? "Resume uploaded successfully.");
      toast({
        title: "Resume uploaded",
        description: "Processing started. Redirecting to Job Finder...",
        variant: "success",
      });
      router.push(`/dashboard/jobs?resume_id=${payload.resume_id}`);
    } catch (error) {
      const message = getErrorMessage(error);
      setErrorMessage(message);
      toast({
        title: "Upload failed",
        description: message,
        variant: "destructive",
      });
    } finally {
      setUploading(false);
    }
  }, [experienceYears, file, router, toast, validateFile]);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Upload Resume</CardTitle>
        <CardDescription>
          Drag and drop your resume, or browse files. Accepted formats: PDF, DOCX. Max 5MB.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div
          role="button"
          tabIndex={0}
          onClick={() => inputRef.current?.click()}
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={(event) => {
            event.preventDefault();
            setDragging(false);
          }}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            const dropped = event.dataTransfer.files?.[0] ?? null;
            assignFile(dropped);
          }}
          className={[
            "cursor-pointer rounded-lg border border-dashed p-6 text-center transition-colors",
            dragging ? "border-primary bg-primary/5" : "border-border hover:border-primary/60",
          ].join(" ")}
        >
          <UploadCloud className="mx-auto h-8 w-8 text-primary" />
          <p className="mt-3 text-sm font-medium">Drop your resume here</p>
          <p className="text-xs text-muted-foreground">or click to choose a file</p>
          <Input
            ref={inputRef}
            type="file"
            accept={ACCEPTED_EXTENSIONS.join(",")}
            className="hidden"
            onChange={(event) => assignFile(event.target.files?.[0] ?? null)}
          />
        </div>

        {preview ? (
          <div className="flex items-center justify-between rounded-lg border p-3">
            <div className="flex items-center gap-2">
              <FileText className="h-4 w-4 text-primary" />
              <div>
                <p className="text-sm font-medium">{preview.name}</p>
                <p className="text-xs text-muted-foreground">{preview.size}</p>
              </div>
            </div>
            <Button variant="ghost" size="icon" onClick={reset} disabled={uploading}>
              <X className="h-4 w-4" />
            </Button>
          </div>
        ) : null}

        <div className="grid gap-2 sm:w-40">
          <label className="text-xs font-medium text-muted-foreground" htmlFor="experience-years">
            Experience (years)
          </label>
          <Input
            id="experience-years"
            type="number"
            min={0}
            max={60}
            value={experienceYears}
            onChange={(event) => setExperienceYears(event.target.value)}
            disabled={uploading}
          />
        </div>

        {uploading ? <Progress value={progress} /> : null}
        {successMessage ? <p className="text-sm text-green-700">{successMessage}</p> : null}
        {errorMessage ? <p className="text-sm text-destructive">{errorMessage}</p> : null}

        <Button fullWidth onClick={() => void handleUpload()} disabled={!file || uploading} isLoading={uploading}>
          {uploading ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
          Upload Resume
        </Button>
      </CardContent>
    </Card>
  );
}
