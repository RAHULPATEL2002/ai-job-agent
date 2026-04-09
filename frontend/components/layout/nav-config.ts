import {
  Activity,
  BarChart3,
  Briefcase,
  Bot,
  FileText,
  LayoutDashboard,
  Network,
  Settings,
  Send,
} from "lucide-react";

export const dashboardNavItems = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { href: "/dashboard/jobs", label: "Job Finder", icon: Briefcase },
  { href: "/dashboard/auto-apply", label: "Auto Apply", icon: Send },
  { href: "/dashboard/applications", label: "Applications", icon: Activity },
  { href: "/dashboard/referrals", label: "Referrals", icon: Network },
  { href: "/dashboard/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/dashboard/agents", label: "Agents", icon: Bot },
  { href: "/dashboard/resumes", label: "Resumes", icon: FileText },
  { href: "/dashboard/settings", label: "Settings", icon: Settings },
] as const;

export type DashboardNavItem = (typeof dashboardNavItems)[number];
