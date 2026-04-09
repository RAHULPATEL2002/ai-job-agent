"use client";

import { useEffect } from "react";

import { Button } from "@/components/ui/button";
import { logger } from "@/lib/logger";

export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    logger.error("app_error_boundary", error);
  }, [error]);

  return (
    <div className="flex min-h-screen items-center justify-center p-6">
      <div className="surface max-w-md space-y-3 p-6 text-center">
        <p className="text-sm font-semibold text-destructive">Something went wrong</p>
        <h2 className="text-2xl font-semibold">Unexpected UI error</h2>
        <p className="text-sm text-muted-foreground">
          The page failed to render. Retry once, and if it continues, refresh your session.
        </p>
        <Button onClick={reset}>Try again</Button>
      </div>
    </div>
  );
}
