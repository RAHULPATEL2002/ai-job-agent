/**
 * Root layout with providers
 */

import type { Metadata } from "next";
import { Providers } from "@/components/providers";
import "@/globals.css";

export const metadata: Metadata = {
  title: "Job Apply Portal - AI-Powered Job Automation",
  description:
    "Automate your job search with AI-powered resume matching, auto-apply, and referral tracking.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="font-sans">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
