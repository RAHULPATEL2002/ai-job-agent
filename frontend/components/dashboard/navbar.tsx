/**
 * Backward-compatible export for top navbar component.
 */

"use client";

import { TopNavbar } from "@/components/layout/top-navbar";

export function Navbar() {
  return <TopNavbar onOpenSidebar={() => undefined} />;
}
