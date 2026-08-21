"use client";

import { useEffect, useState } from "react";
import { Monitor, Moon, Sun } from "lucide-react";
import { cn } from "@/lib/utils";

export type ColorSchemePreference = "light dark" | "light" | "dark";

function readStoredScheme(): ColorSchemePreference {
  if (typeof window === "undefined") return "light dark";
  try {
    const val = localStorage.getItem("color-scheme");
    if (val === "light" || val === "dark") return val;
  } catch {
    // Ignore storage access errors
  }
  return "light dark";
}

function applySchemeMeta(scheme: ColorSchemePreference) {
  const meta = document.querySelector<HTMLMetaElement>('meta[name="color-scheme"]');
  if (meta) {
    meta.content = scheme;
  }
}

interface ThemeToggleProps {
  variant?: "compact" | "segmented";
  className?: string;
}

export function ThemeToggle({ variant = "compact", className }: ThemeToggleProps) {
  const [preference, setPreference] = useState<ColorSchemePreference>("light dark");
  const [systemDark, setSystemDark] = useState(false);

  useEffect(() => {
    setPreference(readStoredScheme());
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    setSystemDark(mq.matches);

    const handleMediaChange = (e: MediaQueryListEvent) => {
      setSystemDark(e.matches);
    };

    const handleStorage = (e: StorageEvent) => {
      if (e.key === "color-scheme") {
        const next = readStoredScheme();
        setPreference(next);
        applySchemeMeta(next);
      }
    };

    mq.addEventListener("change", handleMediaChange);
    window.addEventListener("storage", handleStorage);
    return () => {
      mq.removeEventListener("change", handleMediaChange);
      window.removeEventListener("storage", handleStorage);
    };
  }, []);

  const setExplicitPreference = (next: ColorSchemePreference) => {
    setPreference(next);
    applySchemeMeta(next);
    try {
      if (next === "light dark") {
        localStorage.removeItem("color-scheme");
      } else {
        localStorage.setItem("color-scheme", next);
      }
    } catch {
      // Ignore storage errors
    }
  };

  const handleCompactToggle = () => {
    const currentResolvedDark =
      preference === "dark" || (preference === "light dark" && systemDark);
    const target: "light" | "dark" = currentResolvedDark ? "light" : "dark";
    const systemPref: "light" | "dark" = systemDark ? "dark" : "light";

    if (target === systemPref) {
      setExplicitPreference("light dark");
    } else {
      setExplicitPreference(target);
    }
  };

  if (variant === "segmented") {
    const options: Array<{
      id: ColorSchemePreference;
      label: string;
      icon: typeof Sun;
    }> = [
      { id: "light dark", label: `System (${systemDark ? "Dark" : "Light"})`, icon: Monitor },
      { id: "light", label: "Light", icon: Sun },
      { id: "dark", label: "Dark", icon: Moon },
    ];

    return (
      <div
        role="radiogroup"
        aria-label="Color theme preference"
        className={cn(
          "inline-flex items-center gap-1 rounded-[10px] border border-hairline bg-raised p-1",
          className
        )}
      >
        {options.map((opt) => {
          const Icon = opt.icon;
          const active = preference === opt.id;
          return (
            <button
              key={opt.id}
              type="button"
              role="radio"
              aria-checked={active}
              onClick={() => setExplicitPreference(opt.id)}
              className={cn(
                "inline-flex items-center gap-2 rounded-[8px] px-3 py-1.5 text-sm font-medium transition-colors",
                active
                  ? "bg-card text-ink-primary border border-hairline-strong"
                  : "text-ink-secondary hover:text-ink-primary border border-transparent"
              )}
            >
              <Icon className="h-4 w-4 shrink-0" strokeWidth={1.5} />
              <span>{opt.label}</span>
            </button>
          );
        })}
      </div>
    );
  }

  return (
    <button
      type="button"
      onClick={handleCompactToggle}
      className={cn(
        "inline-flex h-8 w-8 items-center justify-center rounded-[8px] border border-hairline bg-card text-ink-secondary hover:bg-raised hover:text-ink-primary transition-colors",
        className
      )}
      aria-label="Toggle color theme"
      title="Toggle color theme"
    >
      <span className="theme-option-dark items-center justify-center">
        <Moon className="h-4 w-4" strokeWidth={1.5} />
        <span className="sr-only">Switch to dark theme</span>
      </span>
      <span className="theme-option-light items-center justify-center">
        <Sun className="h-4 w-4" strokeWidth={1.5} />
        <span className="sr-only">Switch to light theme</span>
      </span>
    </button>
  );
}
