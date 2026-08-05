"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Award,
  BarChart3,
  BookOpen,
  Calculator,
  FileSpreadsheet,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  Settings,
  ShieldCheck,
  Upload,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import { getClientDevSession } from "@/lib/dev-session";
import type { SessionUser } from "@/lib/types";
import { cn } from "@/lib/utils";
import { BrandMark } from "./BrandMark";
import { ThemeToggle } from "./ThemeToggle";

interface NavItem {
  label: string;
  href: string;
  icon: typeof LayoutDashboard;
}

interface NavSection {
  title: string;
  items: NavItem[];
}

const studentSections: NavSection[] = [
  {
    title: "Academic record",
    items: [
      { label: "Overview", href: "/student/dashboard", icon: LayoutDashboard },
      { label: "Official Transcript", href: "/student/transcript", icon: FileText },
      { label: "GPA Simulator", href: "/student/simulator", icon: Calculator },
    ],
  },
  {
    title: "Guidance & cohort",
    items: [
      { label: "Handbook Advisor", href: "/student/advisor", icon: MessageSquareText },
      { label: "Cohort Leaderboard", href: "/leaderboard", icon: Award },
    ],
  },
  {
    title: "Preferences",
    items: [{ label: "Privacy & Display", href: "/student/settings", icon: Settings }],
  },
];

const adminSections: NavSection[] = [
  {
    title: "Registry operations",
    items: [
      { label: "Overview", href: "/admin/dashboard", icon: LayoutDashboard },
      { label: "OCR Sheet Upload", href: "/admin/upload", icon: Upload },
      { label: "Verification Queue", href: "/admin/verify/1", icon: ShieldCheck },
    ],
  },
  {
    title: "Academic records",
    items: [
      { label: "Enrollment & Claims", href: "/admin/enrollment", icon: UserCheck },
      { label: "Student Directory", href: "/admin/students", icon: Users },
      { label: "Curriculum Modules", href: "/admin/modules", icon: BookOpen },
    ],
  },
  {
    title: "Oversight",
    items: [
      { label: "Cohort Analytics", href: "/admin/analytics", icon: BarChart3 },
      { label: "Public Leaderboard", href: "/leaderboard", icon: FileSpreadsheet },
    ],
  },
];

interface AppShellProps {
  portal: "student" | "admin";
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
}

export function AppShell({
  portal,
  title,
  subtitle,
  actions,
  children,
}: AppShellProps) {
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [sessionUser, setSessionUser] = useState<SessionUser | null>(null);

  useEffect(() => {
    const dev = getClientDevSession();
    if (dev) {
      setSessionUser(dev);
      return;
    }
    api
      .getMe()
      .then((u) => setSessionUser(u))
      .catch(() => {
        setSessionUser(null);
      });
  }, []);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  const sections = portal === "admin" ? adminSections : studentSections;

  const handleSignOut = async () => {
    await api.logout();
    router.push("/login");
    router.refresh();
  };

  const renderSidebarContent = () => (
    <div className="flex h-full flex-col justify-between p-4">
      <div>
        <Link
          href="/"
          className="flex items-center gap-3 rounded-[10px] px-2 py-2 text-ink-primary hover:bg-raised transition-colors"
        >
          <BrandMark size={26} />
          <div className="min-w-0">
            <div className="font-display text-lg font-medium leading-tight">
              GradeLens
            </div>
            <div className="text-xs text-ink-muted">
              {portal === "admin" ? "Examination Registry" : "Student Ledger"}
            </div>
          </div>
        </Link>

        <nav aria-label="Portal navigation" className="mt-4">
          {sections.map((section, idx) => (
            <div key={section.title} className={idx === 0 ? "mt-2" : "mt-6"}>
              <div className="px-2.5 pb-2 text-xs font-medium text-ink-muted">
                {section.title}
              </div>
              <ul className="space-y-1">
                {section.items.map((item) => {
                  const Icon = item.icon;
                  const active =
                    pathname === item.href ||
                    (item.href.startsWith("/admin/verify") &&
                      pathname.startsWith("/admin/verify"));
                  return (
                    <li key={item.href}>
                      <Link
                        href={item.href}
                        className={cn(
                          "flex h-9 items-center gap-2.5 rounded-[8px] px-2.5 text-sm transition-colors",
                          active
                            ? "border border-hairline-strong bg-card font-medium text-ink-primary"
                            : "border border-transparent text-ink-secondary hover:bg-raised hover:text-ink-primary"
                        )}
                      >
                        <Icon
                          className={cn(
                            "h-4 w-4 shrink-0",
                            active ? "text-accent" : "text-ink-muted"
                          )}
                          strokeWidth={1.5}
                        />
                        <span className="truncate">{item.label}</span>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>
      </div>

      <div className="border-t border-hairline pt-4">
        <div className="rounded-[10px] border border-hairline bg-card px-3 py-2.5">
          <div className="truncate text-sm font-medium text-ink-primary">
            {sessionUser?.full_name ||
              (portal === "admin" ? "Examination Office" : "SUSL Student")}
          </div>
          <div className="mt-0.5 truncate font-mono text-xs text-ink-muted tabular-nums">
            {sessionUser?.index_number || sessionUser?.email || "Authenticated session"}
          </div>
        </div>
        <button
          type="button"
          onClick={handleSignOut}
          className="mt-2 flex h-9 w-full items-center gap-2.5 rounded-[8px] px-2.5 text-sm text-ink-secondary hover:bg-raised hover:text-ink-primary transition-colors"
        >
          <LogOut className="h-4 w-4 shrink-0 text-ink-muted" strokeWidth={1.5} />
          <span>Sign out</span>
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-base text-ink-primary lg:grid lg:grid-cols-[248px_minmax(0,1fr)]">
      {/* Desktop Sidebar */}
      <aside className="hidden border-r border-hairline bg-sidebar lg:block lg:sticky lg:top-0 lg:h-screen">
        {renderSidebarContent()}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen ? (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div
            className="fixed inset-0 bg-black/40"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-50 h-full w-64 border-r border-hairline bg-sidebar">
            <div className="flex justify-end px-4 pt-3">
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                className="inline-flex h-8 w-8 items-center justify-center rounded-[8px] border border-hairline bg-card text-ink-secondary"
                aria-label="Close navigation menu"
              >
                <X className="h-4 w-4" strokeWidth={1.5} />
              </button>
            </div>
            {renderSidebarContent()}
          </aside>
        </div>
      ) : null}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-col">
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-4 border-b border-hairline bg-base/95 px-4 backdrop-blur-sm sm:px-6 lg:px-8">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="inline-flex h-8 w-8 items-center justify-center rounded-[8px] border border-hairline bg-card text-ink-secondary lg:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" strokeWidth={1.5} />
            </button>
            <div className="min-w-0">
              <div className="truncate text-sm font-medium text-ink-primary">
                {title}
              </div>
              {subtitle ? (
                <div className="hidden truncate text-xs text-ink-muted sm:block">
                  {subtitle}
                </div>
              ) : null}
            </div>
          </div>

          <div className="flex items-center gap-2">
            {actions}
            <ThemeToggle variant="compact" />
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <div className="animate-ledger-enter space-y-6">{children}</div>
        </main>
      </div>
    </div>
  );
}
