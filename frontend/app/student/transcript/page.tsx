"use client";

import { useEffect, useMemo, useState } from "react";
import { Download, Printer, Search } from "lucide-react";
import { AppShell } from "@/components/ui/AppShell";
import { Badge } from "@/components/ui/Badge";
import { DataTable, type TableColumn } from "@/components/ui/DataTable";
import { api } from "@/lib/api";
import { DEMO_STUDENT_TRANSCRIPT } from "@/lib/demo-data";
import { isDevAuthEnabled } from "@/lib/dev-session";
import type { ModuleResultItem, StudentTranscriptDetail } from "@/lib/types";
import {
  formatCredits,
  formatGPA,
  getGradeBadgeTone,
  sanitizeCSVCell,
} from "@/lib/utils";

export default function StudentTranscriptPage() {
  const [transcript, setTranscript] = useState<StudentTranscriptDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [semesterFilter, setSemesterFilter] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [search, setSearch] = useState("");

  useEffect(() => {
    let cancelled = false;
    api
      .getMyTranscript()
      .then((res) => {
        if (!cancelled) setTranscript(res);
      })
      .catch(() => {
        if (!cancelled && isDevAuthEnabled()) {
          setTranscript(DEMO_STUDENT_TRANSCRIPT);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const filteredResults = useMemo(() => {
    if (!transcript) return [];
    const q = search.trim().toLowerCase();
    return transcript.results.filter((r) => {
      if (semesterFilter && r.semester !== parseInt(semesterFilter, 10)) return false;
      if (statusFilter && (r.status || "PUBLISHED") !== statusFilter) return false;
      if (
        q &&
        !r.module_code.toLowerCase().includes(q) &&
        !r.module_name.toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [transcript, semesterFilter, statusFilter, search]);

  const handleExportCSV = () => {
    if (!transcript) return;
    const headers = [
      "Index Number",
      "Semester",
      "Module Code",
      "Module Name",
      "Credits",
      "Attempt",
      "Raw Grade",
      "Effective Grade",
      "Grade Point",
      "Non-GPA",
      "Status",
    ];

    const rows = filteredResults.map((r) => [
      sanitizeCSVCell(transcript.index_number),
      sanitizeCSVCell(r.semester),
      sanitizeCSVCell(r.module_code),
      sanitizeCSVCell(r.module_name),
      sanitizeCSVCell(r.credits),
      sanitizeCSVCell(r.attempt_number),
      sanitizeCSVCell(r.grade),
      sanitizeCSVCell(r.effective_grade || r.grade),
      sanitizeCSVCell((r.effective_grade_point ?? r.grade_point).toFixed(2)),
      sanitizeCSVCell(r.is_non_gpa ? "Yes" : "No"),
      sanitizeCSVCell(r.status || "PUBLISHED"),
    ]);

    const csv = [headers.join(","), ...rows.map((r) => r.join(","))].join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${transcript.index_number.replace(/\//g, "_")}_transcript.csv`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const columns: TableColumn<ModuleResultItem>[] = [
    {
      key: "semester",
      header: "Sem",
      render: (row) => (
        <span className="font-mono text-xs text-ink-secondary tabular-nums">
          S{row.semester}
        </span>
      ),
    },
    {
      key: "module",
      header: "Module",
      render: (row) => (
        <div>
          <div className="flex items-center gap-2">
            <span className="font-mono text-sm font-medium text-ink-primary tabular-nums">
              {row.module_code}
            </span>
            {row.is_non_gpa ? <Badge tone="neutral">Non-GPA</Badge> : null}
            {row.is_repeat_capped ? (
              <Badge tone="warning" mono>
                Attempt {row.attempt_number} · C-Cap
              </Badge>
            ) : null}
          </div>
          <div className="text-xs text-ink-secondary">{row.module_name}</div>
        </div>
      ),
    },
    {
      key: "credits",
      header: "Credits",
      align: "right",
      render: (row) => (
        <span className="font-mono text-sm text-ink-secondary tabular-nums">
          {formatCredits(row.credits)}
        </span>
      ),
    },
    {
      key: "grade",
      header: "Awarded Grade",
      align: "right",
      render: (row) => (
        <div className="inline-flex items-center gap-2">
          <Badge tone={getGradeBadgeTone(row.effective_grade || row.grade)} mono>
            {row.effective_grade || row.grade}
          </Badge>
          {row.is_repeat_capped && row.effective_grade !== row.grade ? (
            <span className="font-mono text-xs text-ink-muted tabular-nums">
              (Raw {row.grade})
            </span>
          ) : null}
        </div>
      ),
    },
    {
      key: "gp",
      header: "Effective GP",
      align: "right",
      render: (row) => (
        <span className="font-mono text-sm font-medium text-ink-primary tabular-nums">
          {row.is_non_gpa
            ? "Excluded"
            : formatGPA(row.effective_grade_point ?? row.grade_point)}
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      align: "right",
      render: (row) => {
        const st = row.status || "PUBLISHED";
        return (
          <Badge
            tone={
              st === "PUBLISHED"
                ? "success"
                : st === "HOLD" || st === "MEDICAL"
                  ? "warning"
                  : "danger"
            }
          >
            {st === "PUBLISHED" ? "Published" : st}
          </Badge>
        );
      },
    },
  ];

  return (
    <AppShell
      portal="student"
      title="Official Transcript"
      subtitle="Complete semester-by-semester module ledger"
      actions={
        transcript ? (
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex h-8 items-center gap-1.5 rounded-[8px] border border-hairline-strong bg-card px-3 text-xs font-medium text-ink-primary hover:bg-raised transition-colors"
            >
              <Printer className="h-3.5 w-3.5" strokeWidth={1.5} />
              <span className="hidden sm:inline">Print</span>
            </button>
            <button
              type="button"
              onClick={handleExportCSV}
              className="inline-flex h-8 items-center gap-1.5 rounded-[8px] bg-accent px-3 text-xs font-medium text-accent-ink hover:bg-accent-hover transition-colors"
            >
              <Download className="h-3.5 w-3.5" strokeWidth={1.5} />
              <span>Export CSV</span>
            </button>
          </div>
        ) : null
      }
    >
      {loading ? (
        <div className="rounded-[12px] border border-hairline bg-card p-12 text-center text-sm text-ink-muted">
          Loading transcript...
        </div>
      ) : !transcript ? (
        <div className="rounded-[12px] border border-hairline bg-card p-8 text-center text-sm text-ink-secondary">
          No transcript data available.
        </div>
      ) : (
        <>
          <div className="rounded-[12px] border border-hairline bg-card p-5 sm:p-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <h1 className="font-display text-2xl font-medium text-ink-primary">
                  {transcript.full_name || transcript.index_number}
                </h1>
                <div className="mt-1 flex flex-wrap items-center gap-3 font-mono text-xs text-ink-secondary tabular-nums">
                  <span>{transcript.index_number}</span>
                  <span>|</span>
                  <span>{transcript.degree_program_code}</span>
                  <span>|</span>
                  <span>Batch {transcript.batch_year}</span>
                </div>
              </div>
              <div className="flex items-center gap-6">
                <div className="text-right">
                  <div className="text-xs text-ink-muted">CGPA</div>
                  <div className="font-mono text-xl font-medium text-ink-primary tabular-nums">
                    {formatGPA(transcript.cgpa)}
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-xs text-ink-muted">Weighted FGPA</div>
                  <div className="font-mono text-xl font-semibold text-accent tabular-nums">
                    {formatGPA(transcript.weighted_fgpa)}
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 rounded-[12px] border border-hairline bg-card p-4">
            <div className="relative flex-1 min-w-[200px]">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                strokeWidth={1.5}
              />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Filter by module code or title"
                className="h-9 w-full rounded-[8px] border border-hairline-strong bg-base pl-9 pr-3 text-sm text-ink-primary placeholder:text-ink-muted focus:border-accent focus:outline-none"
              />
            </div>

            <select
              aria-label="Filter by semester"
              value={semesterFilter}
              onChange={(e) => setSemesterFilter(e.target.value)}
              className="h-9 rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary focus:border-accent focus:outline-none"
            >
              <option value="">All semesters</option>
              {[1, 2, 3, 4, 5, 6, 7, 8].map((s) => (
                <option key={s} value={s}>
                  Semester {s}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by result status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="h-9 rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary focus:border-accent focus:outline-none"
            >
              <option value="">All statuses</option>
              <option value="PUBLISHED">Published</option>
              <option value="HOLD">Hold</option>
              <option value="MEDICAL">Medical</option>
              <option value="AB">Absent (AB)</option>
            </select>
          </div>

          <DataTable
            columns={columns}
            data={filteredResults}
            rowKey={(r, i) => `${r.module_code}-${r.semester}-${i}`}
            caption="Official student module transcript"
            emptyMessage="No module results match your current filter."
          />
        </>
      )}
    </AppShell>
  );
}
