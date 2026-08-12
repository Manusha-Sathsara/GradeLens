"use client";

import { useEffect, useMemo, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  RotateCw,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { AppShell } from "@/components/ui/AppShell";
import { Badge } from "@/components/ui/Badge";
import { ModalDialog } from "@/components/ui/ModalDialog";
import { useToast } from "@/components/ui/ToastProvider";
import { api } from "@/lib/api";
import { DEMO_OCR_BATCH_DETAIL } from "@/lib/demo-data";
import { isDevAuthEnabled } from "@/lib/dev-session";
import type { OCRBatchDetail, OCRStagedRow } from "@/lib/types";
import { cn } from "@/lib/utils";

const VALID_GRADES = [
  "A+",
  "A",
  "A-",
  "B+",
  "B",
  "B-",
  "C+",
  "C",
  "C-",
  "D+",
  "D",
  "E",
  "AB",
  "HOLD",
  "MEDICAL",
];

export default function AdminVerifyBatchPage() {
  const params = useParams<{ batchId: string }>();
  const router = useRouter();
  const toast = useToast();

  const batchId = params?.batchId || "1";

  const [batch, setBatch] = useState<OCRBatchDetail | null>(null);
  const [rows, setRows] = useState<OCRStagedRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [currentPage, setCurrentPage] = useState(1);
  const [zoom, setZoom] = useState(100);
  const [rotation, setRotation] = useState(0);
  const [filterFlagged, setFilterFlagged] = useState(false);

  const [confirmOpen, setConfirmOpen] = useState(false);
  const [publishing, setPublishing] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    api
      .getOCRBatchDetail(batchId)
      .then((detail) => {
        if (cancelled) return;
        setBatch(detail);
        setRows(detail.rows);
      })
      .catch(() => {
        if (cancelled || !isDevAuthEnabled()) return;
        setBatch(DEMO_OCR_BATCH_DETAIL);
        setRows(DEMO_OCR_BATCH_DETAIL.rows);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [batchId]);

  const visibleRows = useMemo(() => {
    return rows.filter((r) => {
      if (filterFlagged && r.anomaly_flags.length === 0 && r.is_valid) return false;
      return true;
    });
  }, [rows, filterFlagged]);

  const flaggedCount = useMemo(
    () => rows.filter((r) => r.anomaly_flags.length > 0 || !r.is_valid).length,
    [rows]
  );

  const handleRowPatch = async (
    rowId: number,
    patch: Partial<OCRStagedRow>
  ) => {
    setRows((prev) =>
      prev.map((r) =>
        r.id === rowId
          ? {
              ...r,
              ...patch,
              is_valid: patch.is_valid ?? true,
              anomaly_flags:
                patch.verified_grade && r.anomaly_flags.some((f) => f.includes("Ambiguous"))
                  ? r.anomaly_flags.filter((f) => !f.includes("Ambiguous") && !f.includes("Low"))
                  : r.anomaly_flags,
            }
          : r
      )
    );

    try {
      await api.updateOCRStagedRow(batchId, rowId, {
        index_number: patch.index_number,
        module_code: patch.module_code,
        verified_grade: patch.verified_grade,
        attempt_number: patch.attempt_number,
        is_valid: patch.is_valid ?? true,
      });
      toast.success("Staged row updated.");
    } catch {
      if (!isDevAuthEnabled()) {
        toast.error("Failed to persist row edit.");
      }
    }
  };

  const handlePublish = async () => {
    setPublishing(true);
    try {
      const res = await api.publishOCRBatch(batchId);
      toast.success(`Published ${res.published_count} verified grades to official results.`);
      setConfirmOpen(false);
      router.push("/admin/dashboard");
    } catch (err) {
      if (isDevAuthEnabled()) {
        toast.info(`Published ${rows.length} rows in local preview mode.`);
        setConfirmOpen(false);
        router.push("/admin/dashboard");
      } else {
        toast.error(
          err instanceof Error ? err.message : "Unable to publish batch."
        );
      }
    } finally {
      setPublishing(false);
    }
  };

  const totalPages = batch?.page_count || 1;
  const pageImgUrl = batch?.page_image_urls?.[currentPage - 1];

  return (
    <AppShell
      portal="admin"
      title={`Verification Workbench · Batch #${batchId}`}
      subtitle={batch ? `${batch.filename} · ${batch.provider}` : "Loading staged rows"}
      actions={
        batch ? (
          <div className="flex items-center gap-2">
            <Badge tone={flaggedCount > 0 ? "warning" : "success"} mono dot>
              {flaggedCount} flagged
            </Badge>
            <button
              type="button"
              disabled={batch.status === "published"}
              onClick={() => setConfirmOpen(true)}
              className="inline-flex h-8 items-center gap-1.5 rounded-[8px] bg-accent px-3 text-xs font-medium text-accent-ink hover:bg-accent-hover disabled:opacity-50 transition-colors"
            >
              <CheckCircle2 className="h-3.5 w-3.5" strokeWidth={1.5} />
              <span>
                {batch.status === "published" ? "Published" : "Publish batch"}
              </span>
            </button>
          </div>
        ) : null
      }
    >
      {loading ? (
        <div className="rounded-[12px] border border-hairline bg-card p-12 text-center text-sm text-ink-muted">
          Loading OCR verification workbench...
        </div>
      ) : !batch ? (
        <div className="rounded-[12px] border border-hairline bg-card p-8 text-center text-sm text-ink-secondary">
          OCR batch #{batchId} not found.
        </div>
      ) : (
        <div className="grid gap-6 xl:grid-cols-12">
          {/* Left Pane: PDF Page Viewer */}
          <section className="flex flex-col rounded-[12px] border border-hairline bg-card xl:col-span-5">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hairline px-4 py-3">
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  disabled={currentPage <= 1}
                  onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                  className="inline-flex h-8 w-8 items-center justify-center rounded-[7px] border border-hairline bg-base text-ink-secondary hover:bg-raised disabled:opacity-40"
                  aria-label="Previous page"
                >
                  <ChevronLeft className="h-4 w-4" strokeWidth={1.5} />
                </button>
                <span className="px-2 font-mono text-xs text-ink-primary tabular-nums">
                  Page {currentPage} / {totalPages}
                </span>
                <button
                  type="button"
                  disabled={currentPage >= totalPages}
                  onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                  className="inline-flex h-8 w-8 items-center justify-center rounded-[7px] border border-hairline bg-base text-ink-secondary hover:bg-raised disabled:opacity-40"
                  aria-label="Next page"
                >
                  <ChevronRight className="h-4 w-4" strokeWidth={1.5} />
                </button>
              </div>

              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setZoom((z) => Math.max(60, z - 15))}
                  className="inline-flex h-8 w-8 items-center justify-center rounded-[7px] border border-hairline bg-base text-ink-secondary hover:bg-raised"
                  aria-label="Zoom out"
                >
                  <ZoomOut className="h-4 w-4" strokeWidth={1.5} />
                </button>
                <span className="font-mono text-xs text-ink-muted tabular-nums">
                  {zoom}%
                </span>
                <button
                  type="button"
                  onClick={() => setZoom((z) => Math.min(180, z + 15))}
                  className="inline-flex h-8 w-8 items-center justify-center rounded-[7px] border border-hairline bg-base text-ink-secondary hover:bg-raised"
                  aria-label="Zoom in"
                >
                  <ZoomIn className="h-4 w-4" strokeWidth={1.5} />
                </button>
                <button
                  type="button"
                  onClick={() => setRotation((r) => (r + 90) % 360)}
                  className="inline-flex h-8 w-8 items-center justify-center rounded-[7px] border border-hairline bg-base text-ink-secondary hover:bg-raised"
                  aria-label="Rotate page 90 degrees"
                >
                  <RotateCw className="h-4 w-4" strokeWidth={1.5} />
                </button>
              </div>
            </div>

            <div className="flex-1 overflow-auto bg-raised/40 p-4 min-h-[460px] max-h-[680px]">
              {pageImgUrl ? (
                <div className="flex justify-center">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={pageImgUrl}
                    alt={`Scanned PDF page ${currentPage}`}
                    style={{
                      width: `${zoom}%`,
                      transform: `rotate(${rotation}deg)`,
                    }}
                    className="rounded-[6px] border border-hairline-strong bg-white"
                  />
                </div>
              ) : (
                <div
                  style={{ transform: `rotate(${rotation}deg)` }}
                  className="mx-auto max-w-md rounded-[8px] border border-hairline-strong bg-card p-6 font-mono text-xs text-ink-secondary space-y-4"
                >
                  <div className="border-b border-hairline pb-3">
                    <div className="font-medium text-ink-primary">
                      SABARAGAMUWA UNIVERSITY OF SRI LANKA
                    </div>
                    <div>FACULTY OF COMPUTING · EXAMINATION RESULT SHEET</div>
                    <div className="mt-1 text-ink-muted">
                      Module: {batch.module_code || "IS3102"} · Page {currentPage}
                    </div>
                  </div>
                  <div className="space-y-2">
                    {rows
                      .filter((r) => r.page_number === currentPage)
                      .map((r) => (
                        <div
                          key={r.id}
                          className={cn(
                            "flex items-center justify-between rounded px-2 py-1",
                            r.anomaly_flags.length > 0
                              ? "bg-warning/10 text-ink-primary"
                              : ""
                          )}
                        >
                          <span>{r.index_number}</span>
                          <span>Raw: {r.raw_grade}</span>
                          <span>Conf: {Math.round(r.confidence * 100)}%</span>
                        </div>
                      ))}
                  </div>
                </div>
              )}
            </div>
          </section>

          {/* Right Pane: Editable Staging Table */}
          <section className="space-y-3 xl:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-[12px] border border-hairline bg-card px-4 py-3">
              <div className="text-sm font-medium text-ink-primary">
                Staged rows ({visibleRows.length})
              </div>
              <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-ink-secondary">
                <input
                  type="checkbox"
                  checked={filterFlagged}
                  onChange={(e) => setFilterFlagged(e.target.checked)}
                  className="h-4 w-4 rounded accent-accent"
                />
                <span>Show flagged rows only</span>
              </label>
            </div>

            <div className="table-wrapper max-h-[640px]">
              <table className="ledger-table">
                <thead>
                  <tr>
                    <th>Pg</th>
                    <th>Index & Student</th>
                    <th>Grade</th>
                    <th>Repeat / Diff</th>
                    <th>Anomaly Flags</th>
                    <th className="text-right">Valid</th>
                  </tr>
                </thead>
                <tbody>
                  {visibleRows.map((row) => (
                    <tr
                      key={row.id}
                      onClick={() => setCurrentPage(row.page_number)}
                      className={cn(
                        "cursor-pointer",
                        !row.is_valid && "bg-warning/5"
                      )}
                    >
                      <td className="font-mono text-xs text-ink-muted tabular-nums">
                        {row.page_number}
                      </td>
                      <td>
                        <input
                          type="text"
                          aria-label={`Index number for row ${row.id}`}
                          value={row.index_number}
                          onChange={(e) =>
                            handleRowPatch(row.id, {
                              index_number: e.target.value.toUpperCase(),
                            })
                          }
                          className="h-7 w-28 rounded-[6px] border border-hairline bg-base px-2 font-mono text-xs font-medium text-ink-primary focus:border-accent focus:outline-none"
                        />
                        <div className="mt-1 text-xs text-ink-secondary">
                          {row.resolved_student_name || (
                            <span className="text-danger">Unresolved student</span>
                          )}
                        </div>
                      </td>
                      <td>
                        <select
                          aria-label={`Verified grade for ${row.index_number}`}
                          value={row.verified_grade}
                          onChange={(e) =>
                            handleRowPatch(row.id, {
                              verified_grade: e.target.value,
                              is_valid: true,
                            })
                          }
                          className="h-8 rounded-[6px] border border-hairline-strong bg-base px-2 font-mono text-xs font-medium text-ink-primary focus:border-accent focus:outline-none"
                        >
                          {VALID_GRADES.map((g) => (
                            <option key={g} value={g}>
                              {g}
                            </option>
                          ))}
                        </select>
                        <div className="mt-1 font-mono text-[11px] text-ink-muted tabular-nums">
                          Raw: {row.raw_grade} ({Math.round(row.confidence * 100)}%)
                        </div>
                      </td>
                      <td>
                        <div className="space-y-1">
                          <span className="font-mono text-xs text-ink-secondary tabular-nums">
                            Attempt #{row.attempt_number}
                          </span>
                          {row.previous_grade ? (
                            <div className="font-mono text-[11px] text-ink-muted">
                              Prev {row.previous_grade} → {row.verified_grade}
                            </div>
                          ) : null}
                          {row.is_repeat_capped ? (
                            <Badge tone="warning" mono>
                              C-Cap (2.00)
                            </Badge>
                          ) : null}
                        </div>
                      </td>
                      <td>
                        {row.anomaly_flags.length === 0 ? (
                          <Badge tone="success">Clear</Badge>
                        ) : (
                          <div className="flex flex-wrap gap-1">
                            {row.anomaly_flags.map((flag, i) => (
                              <Badge key={i} tone="danger">
                                <AlertTriangle className="h-3 w-3" strokeWidth={1.5} />
                                {flag}
                              </Badge>
                            ))}
                          </div>
                        )}
                      </td>
                      <td className="text-right">
                        <input
                          type="checkbox"
                          aria-label={`Mark ${row.index_number} valid`}
                          checked={row.is_valid}
                          onChange={(e) =>
                            handleRowPatch(row.id, { is_valid: e.target.checked })
                          }
                          className="h-4 w-4 rounded accent-accent"
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}

      <ModalDialog
        open={confirmOpen}
        onClose={() => setConfirmOpen(false)}
        title="Publish batch to official results"
        description="Publishing commits verified grades to the permanent academic ledger and updates student GPAs."
        footer={
          <>
            <button
              type="button"
              onClick={() => setConfirmOpen(false)}
              className="h-9 rounded-[8px] border border-hairline-strong bg-base px-4 text-sm font-medium text-ink-secondary hover:text-ink-primary"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={publishing}
              onClick={handlePublish}
              className="h-9 rounded-[8px] bg-accent px-4 text-sm font-medium text-accent-ink hover:bg-accent-hover disabled:opacity-50"
            >
              {publishing ? "Publishing..." : "Confirm & publish"}
            </button>
          </>
        }
      >
        <div className="space-y-3 text-sm text-ink-secondary">
          <div className="flex justify-between rounded-[8px] border border-hairline bg-base px-4 py-2.5">
            <span>Total staged rows</span>
            <span className="font-mono font-medium text-ink-primary tabular-nums">
              {rows.length}
            </span>
          </div>
          <div className="flex justify-between rounded-[8px] border border-hairline bg-base px-4 py-2.5">
            <span>Validated rows</span>
            <span className="font-mono font-medium text-success tabular-nums">
              {rows.filter((r) => r.is_valid).length}
            </span>
          </div>
          {flaggedCount > 0 ? (
            <div className="rounded-[8px] border border-warning/35 bg-warning/10 p-3 text-xs text-warning">
              {flaggedCount} row(s) still carry anomaly flags or are marked invalid and
              will be skipped unless resolved.
            </div>
          ) : null}
        </div>
      </ModalDialog>
    </AppShell>
  );
}
