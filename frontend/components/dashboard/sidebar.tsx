/**
 * Backward-compatible export for sidebar component.
 */

"use client";

import { AppSidebar } from "@/components/layout/app-sidebar";

export function Sidebar() {
  return <AppSidebar mobileOpen={false} onCloseMobile={() => undefined} />;
}
