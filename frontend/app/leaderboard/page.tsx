"use client";

import { useEffect, useMemo, useState } from "react";
import { Search } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { DataTable, type TableColumn } from "@/components/ui/DataTable";
import { PublicHeader } from "@/components/ui/PublicHeader";
import { api } from "@/lib/api";
import { DEMO_LEADERBOARD } from "@/lib/demo-data";
import { isDevAuthEnabled } from "@/lib/dev-session";
import type { DegreeProgramCode, LeaderboardEntry } from "@/lib/types";
import { cn, formatCredits, formatGPA, getClassAward } from "@/lib/utils";

export default function LeaderboardPage() {
  const [entries, setEntries] = useState<LeaderboardEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [previewMode, setPreviewMode] = useState(false);

  const [batchYear, setBatchYear] = useState<string>("");
  const [degree, setDegree] = useState<"" | DegreeProgramCode>("");
  const [metric, setMetric] = useState<"weighted_fgpa" | "cgpa">("weighted_fgpa");
  const [search, setSearch] = useState("");

  useEffect(() => {
    let cancelled = false;
    setLoading(true);

    api
      .getLeaderboard({
        batch_year: batchYear ? parseInt(batchYear, 10) : undefined,
        degree_program_code: degree || undefined,
        sort_by: metric,
        limit: 200,
      })
      .then((res) => {
        if (cancelled) return;
        setEntries(res.leaderboard);
        setPreviewMode(false);
      })
      .catch(() => {
        if (cancelled) return;
        if (isDevAuthEnabled()) {
          setEntries(DEMO_LEADERBOARD.leaderboard);
          setPreviewMode(true);
        } else {
          setEntries([]);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [batchYear, degree, metric]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = entries.filter((row) => {
      if (batchYear && row.batch_year !== parseInt(batchYear, 10)) return false;
      if (degree && row.degree_program_code !== degree) return false;
      if (
        q &&
        !row.display_id.toLowerCase().includes(q) &&
        !(row.full_name || "").toLowerCase().includes(q) &&
        !(row.initials || "").toLowerCase().includes(q)
      )
        return false;
      return true;
    });

    const sorted = [...list].sort((a, b) =>
      metric === "weighted_fgpa"
        ? b.weighted_fgpa - a.weighted_fgpa
        : b.cgpa - a.cgpa
    );

    return sorted.map((row, index) => ({
      ...row,
      rank: index + 1,
    }));
  }, [entries, batchYear, degree, search, metric]);

  const stats = useMemo(() => {
    if (filtered.length === 0) {
      return { count: 0, top: 0, median: 0 };
    }
    const vals = filtered.map((e) =>
      metric === "weighted_fgpa" ? e.weighted_fgpa : e.cgpa
    );
    const mid = Math.floor(vals.length / 2);
    const median =
      vals.length % 2 === 0 ? (vals[mid - 1] + vals[mid]) / 2 : vals[mid];
    return {
      count: filtered.length,
      top: vals[0],
      median,
    };
  }, [filtered, metric]);

  const columns: TableColumn<LeaderboardEntry>[] = [
    {
      key: "rank",
      header: "Rank",
      render: (row) => (
        <span
          className={cn(
            "inline-flex h-6 min-w-7 items-center justify-center rounded-[6px] px-1.5 font-mono text-xs font-medium tabular-nums",
            row.rank === 1
              ? "border border-accent/35 bg-accent-subtle text-accent"
              : row.rank <= 3
                ? "border border-hairline-strong bg-raised text-ink-primary"
                : "text-ink-secondary"
          )}
        >
          #{row.rank}
        </span>
      ),
    },
    {
      key: "display_id",
      header: "Index / ID",
      render: (row) => (
        <div className="flex items-center gap-2">
          <span className="font-mono text-sm font-medium text-ink-primary tabular-nums">
            {row.display_id}
          </span>
          {row.is_anonymous ? (
            <Badge tone="neutral">Alias</Badge>
          ) : null}
        </div>
      ),
    },
    {
      key: "student_name",
      header: "Student",
      render: (row) => (
        <span className="text-sm text-ink-primary">
          {row.full_name || row.initials || "Anonymous"}
        </span>
      ),
    },
    {
      key: "degree",
      header: "Program",
      render: (row) => (
        <Badge tone={row.degree_program_code === "IS" ? "crimson" : "info"} mono>
          {row.degree_program_code}
        </Badge>
      ),
    },
    {
      key: "batch",
      header: "Batch",
      render: (row) => (
        <span className="font-mono text-sm text-ink-secondary tabular-nums">
          {row.batch_year}
        </span>
      ),
    },
    {
      key: "primary_gpa",
      header: metric === "weighted_fgpa" ? "Weighted FGPA" : "Cumulative GPA",
      align: "right",
      render: (row) => {
        const val = metric === "weighted_fgpa" ? row.weighted_fgpa : row.cgpa;
        return (
          <span className="font-mono text-sm font-semibold text-ink-primary tabular-nums">
            {formatGPA(val)}
          </span>
        );
      },
    },
    {
      key: "secondary_gpa",
      header: metric === "weighted_fgpa" ? "CGPA" : "Weighted FGPA",
      align: "right",
      render: (row) => {
        const val = metric === "weighted_fgpa" ? row.cgpa : row.weighted_fgpa;
        return (
          <span className="font-mono text-sm text-ink-secondary tabular-nums">
            {formatGPA(val)}
          </span>
        );
      },
    },
    {
      key: "credits",
      header: "GPA Credits",
      align: "right",
      render: (row) => (
        <span className="font-mono text-sm text-ink-secondary tabular-nums">
          {formatCredits(row.total_gpa_credits)}
        </span>
      ),
    },
    {
      key: "standing",
      header: "Projected Class",
      render: (row) => {
        const val = metric === "weighted_fgpa" ? row.weighted_fgpa : row.cgpa;
        const label = getClassAward(val);
        return (
          <Badge
            tone={
              val >= 3.7
                ? "success"
                : val >= 3.3
                  ? "info"
                  : val >= 2.7
                    ? "warning"
                    : "neutral"
            }
          >
            {label}
          </Badge>
        );
      },
    },
  ];

  return (
    <div className="min-h-screen bg-base text-ink-primary">
      <PublicHeader />

      <main className="mx-auto max-w-[1320px] px-4 py-8 sm:px-6 lg:px-8 lg:py-10">
        <div className="flex flex-col justify-between gap-4 border-b border-hairline pb-6 sm:flex-row sm:items-end">
          <div>
            <h1 className="font-display text-3xl font-normal text-ink-primary sm:text-4xl">
              Cohort Academic Leaderboard
            </h1>
            <p className="mt-1.5 text-sm text-ink-secondary">
              Privacy-preserving rankings exposing only index numbers or opt-in aliases.
              Student names and emails are never published.
            </p>
          </div>

          {previewMode ? (
            <Badge tone="warning" dot>
              Preview dataset (backend offline)
            </Badge>
          ) : null}
        </div>

        {/* Summary KPI Strip */}
        <div className="mt-6 grid gap-4 sm:grid-cols-3">
          <div className="rounded-[12px] border border-hairline bg-card px-5 py-4">
            <div className="text-xs text-ink-muted">Ranked Students</div>
            <div className="mt-1 font-mono text-2xl font-medium text-ink-primary tabular-nums">
              {stats.count}
            </div>
            <div className="mt-0.5 text-xs text-ink-secondary">
              Active opted-in cohort entries
            </div>
          </div>

          <div className="rounded-[12px] border border-hairline bg-card px-5 py-4">
            <div className="text-xs text-ink-muted">
              Highest {metric === "weighted_fgpa" ? "Weighted FGPA" : "CGPA"}
            </div>
            <div className="mt-1 font-mono text-2xl font-medium text-accent tabular-nums">
              {formatGPA(stats.top)}
            </div>
            <div className="mt-0.5 text-xs text-ink-secondary">
              Rank #1 in filtered selection
            </div>
          </div>

          <div className="rounded-[12px] border border-hairline bg-card px-5 py-4">
            <div className="text-xs text-ink-muted">Cohort Median</div>
            <div className="mt-1 font-mono text-2xl font-medium text-ink-primary tabular-nums">
              {formatGPA(stats.median)}
            </div>
            <div className="mt-0.5 text-xs text-ink-secondary">
              50th percentile standing
            </div>
          </div>
        </div>

        {/* Controls Bar */}
        <div className="mt-6 flex flex-col gap-3 rounded-[12px] border border-hairline bg-card p-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap items-center gap-3">
            <div className="relative w-full sm:w-64">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                strokeWidth={1.5}
              />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search index or alias"
                aria-label="Search index or alias"
                className="h-9 w-full rounded-[8px] border border-hairline-strong bg-base pl-9 pr-3 text-sm text-ink-primary placeholder:text-ink-muted focus:border-accent focus:outline-none"
              />
            </div>

            <select
              aria-label="Filter by degree program"
              value={degree}
              onChange={(e) => setDegree(e.target.value as "" | DegreeProgramCode)}
              className="h-9 rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary focus:border-accent focus:outline-none"
            >
              <option value="">All programs (IS & CIS)</option>
              <option value="IS">IS — Information Systems</option>
              <option value="CIS">CIS — Computing & IS</option>
            </select>

            <select
              aria-label="Filter by batch year"
              value={batchYear}
              onChange={(e) => setBatchYear(e.target.value)}
              className="h-9 rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary focus:border-accent focus:outline-none"
            >
              <option value="">All batches</option>
              <option value="2021">Batch 2021</option>
              <option value="2022">Batch 2022</option>
              <option value="2023">Batch 2023</option>
              <option value="2024">Batch 2024</option>
            </select>
          </div>

          {/* Weighted FGPA vs CGPA toggle */}
          <div
            role="group"
            aria-label="Ranking metric"
            className="inline-flex items-center gap-1 self-start rounded-[9px] border border-hairline bg-raised p-1"
          >
            <button
              type="button"
              onClick={() => setMetric("weighted_fgpa")}
              className={cn(
                "h-7 rounded-[7px] px-3 text-xs font-medium transition-colors",
                metric === "weighted_fgpa"
                  ? "border border-hairline-strong bg-card text-ink-primary"
                  : "text-ink-secondary hover:text-ink-primary"
              )}
            >
              Weighted FGPA
            </button>
            <button
              type="button"
              onClick={() => setMetric("cgpa")}
              className={cn(
                "h-7 rounded-[7px] px-3 text-xs font-medium transition-colors",
                metric === "cgpa"
                  ? "border border-hairline-strong bg-card text-ink-primary"
                  : "text-ink-secondary hover:text-ink-primary"
              )}
            >
              Unweighted CGPA
            </button>
          </div>
        </div>

        {/* Ranking Table */}
        <div className="mt-6">
          {loading ? (
            <div className="rounded-[12px] border border-hairline bg-card p-12 text-center text-sm text-ink-muted">
              Loading cohort ledger...
            </div>
          ) : (
            <DataTable
              columns={columns}
              data={filtered}
              rowKey={(row) => `${row.rank}-${row.display_id}`}
              caption="Cohort GPA Leaderboard"
              emptyMessage="No student records match the active filter criteria."
            />
          )}
        </div>
      </main>
    </div>
  );
}
