"use client";

import { Button } from "@/components/ui/button";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <html lang="en">
      <body className="grid min-h-screen place-items-center bg-background p-6 text-foreground">
        <div className="surface max-w-lg space-y-3 p-6 text-center">
          <p className="text-sm font-semibold text-destructive">Critical application error</p>
          <h1 className="text-3xl font-semibold">The app could not load</h1>
          <p className="text-sm text-muted-foreground">{error.message}</p>
          <Button onClick={reset}>Reload boundary</Button>
        </div>
      </body>
    </html>
  );
}
