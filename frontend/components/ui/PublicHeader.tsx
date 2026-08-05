"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import { BrandMark } from "./BrandMark";
import { ThemeToggle } from "./ThemeToggle";

export function PublicHeader() {
  const pathname = usePathname();

  const navItems = [
    { href: "/leaderboard", label: "Leaderboard" },
    { href: "/claim", label: "Claim index" },
  ];

  return (
    <header className="sticky top-0 z-30 border-b border-hairline bg-base/95 backdrop-blur-sm">
      <div className="mx-auto flex h-16 max-w-[1320px] items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <Link
          href="/"
          className="flex items-center gap-2.5 text-ink-primary hover:opacity-90 transition-opacity"
        >
          <BrandMark size={26} />
          <div className="flex items-baseline gap-2">
            <span className="font-display text-xl font-medium tracking-tight">
              GradeLens
            </span>
            <span className="hidden text-xs text-ink-muted sm:inline">
              SUSL Faculty of Computing
            </span>
          </div>
        </Link>

        <nav
          aria-label="Primary navigation"
          className="flex items-center gap-2 sm:gap-4"
        >
          {navItems.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "rounded-[8px] px-2.5 py-1.5 text-sm transition-colors",
                  active
                    ? "bg-raised font-medium text-ink-primary"
                    : "text-ink-secondary hover:bg-raised/60 hover:text-ink-primary"
                )}
              >
                {item.label}
              </Link>
            );
          })}

          <ThemeToggle variant="compact" />

          <Link
            href="/login"
            className="inline-flex h-9 items-center rounded-[8px] bg-accent px-3.5 text-sm font-medium text-accent-ink hover:bg-accent-hover transition-colors"
          >
            Sign in
          </Link>
        </nav>
      </div>
    </header>
  );
}
