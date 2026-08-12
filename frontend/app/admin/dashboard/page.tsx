"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, BookOpen, ShieldCheck, Upload, UserCheck } from "lucide-react";
import { AppShell } from "@/components/ui/AppShell";
import { Badge } from "@/components/ui/Badge";
import { DataTable, type TableColumn } from "@/components/ui/DataTable";
import { api } from "@/lib/api";
import {
  DEMO_ANALYTICS,
  DEMO_CLAIMS,
  DEMO_MODULES,
  DEMO_OCR_BATCHES,
} from "@/lib/demo-data";
import { isDevAuthEnabled } from "@/lib/dev-session";
import type { OCRBatchSummary } from "@/lib/types";
import { formatDateShort } from "@/lib/utils";

export default function AdminDashboardPage() {
  const [batches, setBatches] = useState<OCRBatchSummary[]>([]);
  const [counts, setCounts] = useState({
    students: 0,
    pendingBatches: 0,
    pendingClaims: 0,
    modules: 0,
  });
  const [loading, setLoading] = useState(true);
  const [previewMode, setPreviewMode] = useState(false);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      api.getOCRBatches(),
      api.getIdentityClaims(),
      api.getStudents(),
      api.getModules(),
    ])
      .then(([batchList, claims, students, modules]) => {
        if (cancelled) return;
        setBatches(batchList);
        setCounts({
          students: students.length,
          pendingBatches: batchList.filter((b) => b.status !== "published").length,
          pendingClaims: claims.filter((c) => c.status === "pending").length,
          modules: modules.length,
        });
        setPreviewMode(false);
      })
      .catch(() => {
        if (cancelled || !isDevAuthEnabled()) return;
        setBatches(DEMO_OCR_BATCHES);
        setCounts({
          students: DEMO_ANALYTICS.total_students,
          pendingBatches: DEMO_OCR_BATCHES.filter((b) => b.status !== "published").length,
          pendingClaims: DEMO_CLAIMS.filter((c) => c.status === "pending").length,
          modules: DEMO_MODULES.length,
        });
        setPreviewMode(true);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const columns: TableColumn<OCRBatchSummary>[] = [
    {
      key: "id",
      header: "Batch",
      render: (row) => (
        <span className="font-mono text-xs font-medium text-ink-primary tabular-nums">
          #{row.id}
        </span>
      ),
    },
    {
      key: "filename",
      header: "PDF Document",
      render: (row) => (
        <div>
          <div className="font-medium text-ink-primary">{row.filename}</div>
          <div className="font-mono text-xs text-ink-muted tabular-nums">
            {row.module_code || "Auto-detect"} ·{" "}
            {row.semester ? `Sem ${row.semester}` : "Mixed"} · {row.page_count} pp.
          </div>
        </div>
      ),
    },
    {
      key: "rows",
      header: "Rows / Flags",
      align: "right",
      render: (row) => (
        <div className="font-mono text-xs tabular-nums">
          <span className="text-ink-primary">{row.total_rows}</span>
          {row.flagged_rows > 0 ? (
            <span className="ml-2 text-warning">({row.flagged_rows} flagged)</span>
          ) : null}
        </div>
      ),
    },
    {
      key: "status",
      header: "Stage",
      render: (row) => (
        <Badge
          tone={
            row.status === "published"
              ? "success"
              : row.status === "in_review"
                ? "warning"
                : row.status === "rejected"
                  ? "danger"
                  : "neutral"
          }
          dot
        >
          {row.status === "in_review"
            ? "In review"
            : row.status.charAt(0).toUpperCase() + row.status.slice(1)}
        </Badge>
      ),
    },
    {
      key: "date",
      header: "Uploaded",
      render: (row) => (
        <span className="font-mono text-xs text-ink-secondary tabular-nums">
          {formatDateShort(row.created_at)}
        </span>
      ),
    },
    {
      key: "action",
      header: "Workbench",
      align: "right",
      render: (row) => (
        <Link
          href={`/admin/verify/${row.id}`}
          className="inline-flex h-8 items-center gap-1 rounded-[7px] border border-hairline-strong bg-base px-2.5 text-xs font-medium text-ink-primary hover:bg-raised transition-colors"
        >
          <span>{row.status === "published" ? "Inspect" : "Verify"}</span>
          <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.5} />
        </Link>
      ),
    },
  ];

  return (
    <AppShell
      portal="admin"
      title="Registry Overview"
      subtitle="Examination administration, OCR staging, and student identity control"
      actions={
        <div className="flex items-center gap-2">
          {previewMode ? (
            <Badge tone="warning" dot>
              Preview registry
            </Badge>
          ) : null}
          <Link
            href="/admin/upload"
            className="inline-flex h-8 items-center gap-1.5 rounded-[8px] bg-accent px-3 text-xs font-medium text-accent-ink hover:bg-accent-hover transition-colors"
          >
            <Upload className="h-3.5 w-3.5" strokeWidth={1.5} />
            <span>Upload result PDF</span>
          </Link>
        </div>
      }
    >
      {/* 4 Compact KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-[12px] border border-hairline bg-card p-5">
          <div className="text-xs text-ink-muted">Enrolled Students</div>
          <div className="mt-1.5 font-mono text-3xl font-medium text-ink-primary tabular-nums">
            {counts.students}
          </div>
          <div className="mt-1.5 text-xs text-ink-secondary">
            IS & CIS active cohorts
          </div>
        </div>

        <div className="rounded-[12px] border border-hairline bg-card p-5">
          <div className="text-xs text-ink-muted">Pending OCR Batches</div>
          <div className="mt-1.5 font-mono text-3xl font-medium text-accent tabular-nums">
            {counts.pendingBatches}
          </div>
          <div className="mt-1.5 text-xs text-ink-secondary">
            Awaiting human verification
          </div>
        </div>

        <div className="rounded-[12px] border border-hairline bg-card p-5">
          <div className="text-xs text-ink-muted">Pending Index Claims</div>
          <div className="mt-1.5 font-mono text-3xl font-medium text-ink-primary tabular-nums">
            {counts.pendingClaims}
          </div>
          <div className="mt-1.5 text-xs text-ink-secondary">
            3-way identity approvals
          </div>
        </div>

        <div className="rounded-[12px] border border-hairline bg-card p-5">
          <div className="text-xs text-ink-muted">Curriculum Modules</div>
          <div className="mt-1.5 font-mono text-3xl font-medium text-ink-primary tabular-nums">
            {counts.modules}
          </div>
          <div className="mt-1.5 text-xs text-ink-secondary">
            Across 8 academic semesters
          </div>
        </div>
      </div>

      {/* Quick Workflows */}
      <div className="grid gap-4 md:grid-cols-3">
        <Link
          href="/admin/upload"
          className="rounded-[12px] border border-hairline bg-card p-5 hover:border-hairline-strong hover:bg-raised/40 transition-colors"
        >
          <Upload className="h-5 w-5 text-accent" strokeWidth={1.5} />
          <h2 className="mt-3 font-display text-lg font-medium text-ink-primary">
            Ingest scanned result PDF
          </h2>
          <p className="mt-1 text-xs leading-relaxed text-ink-secondary">
            Run OpenCV deskewing and Gemini VLM extraction into the verification queue.
          </p>
        </Link>

        <Link
          href="/admin/enrollment"
          className="rounded-[12px] border border-hairline bg-card p-5 hover:border-hairline-strong hover:bg-raised/40 transition-colors"
        >
          <UserCheck className="h-5 w-5 text-accent" strokeWidth={1.5} />
          <h2 className="mt-3 font-display text-lg font-medium text-ink-primary">
            Enrollment & identity claims
          </h2>
          <p className="mt-1 text-xs leading-relaxed text-ink-secondary">
            Import semester enrollment spreadsheets and approve student index bindings.
          </p>
        </Link>

        <Link
          href="/admin/modules"
          className="rounded-[12px] border border-hairline bg-card p-5 hover:border-hairline-strong hover:bg-raised/40 transition-colors"
        >
          <BookOpen className="h-5 w-5 text-accent" strokeWidth={1.5} />
          <h2 className="mt-3 font-display text-lg font-medium text-ink-primary">
            Curriculum & Senate export
          </h2>
          <p className="mt-1 text-xs leading-relaxed text-ink-secondary">
            Manage 8-semester module credits, non-GPA flags, and audited grade sheets.
          </p>
        </Link>
      </div>

      {/* Recent OCR Staging Queue */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-accent" strokeWidth={1.5} />
            <h2 className="font-display text-xl font-medium text-ink-primary">
              OCR staging queue
            </h2>
          </div>
          <Link
            href="/admin/upload"
            className="text-xs font-medium text-accent hover:underline"
          >
            New upload
          </Link>
        </div>

        {loading ? (
          <div className="rounded-[12px] border border-hairline bg-card p-10 text-center text-sm text-ink-muted">
            Loading staging queue...
          </div>
        ) : (
          <DataTable
            columns={columns}
            data={batches}
            rowKey={(b) => b.id}
            caption="Recent OCR staging batches"
            emptyMessage="No OCR batches queued."
          />
        )}
      </section>
    </AppShell>
  );
}
