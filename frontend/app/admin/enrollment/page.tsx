"use client";

import { useEffect, useState } from "react";
import { Check, FileSpreadsheet, X } from "lucide-react";
import { AppShell } from "@/components/ui/AppShell";
import { Badge } from "@/components/ui/Badge";
import { DataTable, type TableColumn } from "@/components/ui/DataTable";
import { ModalDialog } from "@/components/ui/ModalDialog";
import { useToast } from "@/components/ui/ToastProvider";
import { api } from "@/lib/api";
import { DEMO_CLAIMS } from "@/lib/demo-data";
import { isDevAuthEnabled } from "@/lib/dev-session";
import type { EnrollmentUploadResponse, IdentityClaimItem } from "@/lib/types";
import { cn, formatDateShort } from "@/lib/utils";

export default function AdminEnrollmentPage() {
  const toast = useToast();
  const [tab, setTab] = useState<"roster" | "claims">("roster");

  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState<EnrollmentUploadResponse | null>(null);

  const [claims, setClaims] = useState<IdentityClaimItem[]>([]);
  const [loadingClaims, setLoadingClaims] = useState(true);
  const [rejectTarget, setRejectTarget] = useState<IdentityClaimItem | null>(null);
  const [rejectReason, setRejectReason] = useState("");

  useEffect(() => {
    api
      .getIdentityClaims()
      .then((res) => setClaims(res))
      .catch(() => {
        if (isDevAuthEnabled()) setClaims(DEMO_CLAIMS);
      })
      .finally(() => setLoadingClaims(false));
  }, []);

  const handleRosterUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    try {
      const res = await api.uploadEnrollment(file);
      setUploadResult(res);
      setFile(null);
      toast.success(`Enrolled ${res.enrolled_count} student records.`);
    } catch (err) {
      if (isDevAuthEnabled()) {
        const mockRes: EnrollmentUploadResponse = {
          success: true,
          enrolled_count: 84,
          duplicates: 3,
        };
        setUploadResult(mockRes);
        setFile(null);
        toast.info("Processed enrollment roster in local preview mode.");
      } else {
        toast.error(
          err instanceof Error ? err.message : "Enrollment upload failed."
        );
      }
    } finally {
      setUploading(false);
    }
  };

  const handleApproveClaim = async (claim: IdentityClaimItem) => {
    try {
      await api.approveClaim(claim.id);
      setClaims((prev) =>
        prev.map((c) => (c.id === claim.id ? { ...c, status: "approved" } : c))
      );
      toast.success(`Approved index binding for ${claim.index_number}.`);
    } catch (err) {
      if (isDevAuthEnabled()) {
        setClaims((prev) =>
          prev.map((c) => (c.id === claim.id ? { ...c, status: "approved" } : c))
        );
        toast.info(`Approved ${claim.index_number} in local preview mode.`);
      } else {
        toast.error(err instanceof Error ? err.message : "Approval failed.");
      }
    }
  };

  const handleRejectSubmit = async () => {
    if (!rejectTarget) return;
    const reason = rejectReason.trim() || "Index verification mismatch";
    try {
      await api.rejectClaim(rejectTarget.id, reason);
      setClaims((prev) =>
        prev.map((c) =>
          c.id === rejectTarget.id ? { ...c, status: "rejected" } : c
        )
      );
      toast.success(`Rejected claim for ${rejectTarget.index_number}.`);
      setRejectTarget(null);
      setRejectReason("");
    } catch (err) {
      if (isDevAuthEnabled()) {
        setClaims((prev) =>
          prev.map((c) =>
            c.id === rejectTarget.id ? { ...c, status: "rejected" } : c
          )
        );
        setRejectTarget(null);
        setRejectReason("");
        toast.info("Claim rejected in local preview mode.");
      } else {
        toast.error(err instanceof Error ? err.message : "Rejection failed.");
      }
    }
  };

  const claimColumns: TableColumn<IdentityClaimItem>[] = [
    {
      key: "index",
      header: "Claimed Index",
      render: (r) => (
        <div>
          <div className="font-mono text-sm font-medium text-ink-primary">
            {r.index_number}
          </div>
          <div className="text-xs text-ink-muted">
            {r.degree_program_code} · Batch {r.batch_year}
          </div>
        </div>
      ),
    },
    {
      key: "student",
      header: "Applicant",
      render: (r) => (
        <div>
          <div className="text-sm font-medium text-ink-primary">{r.full_name}</div>
          <div className="font-mono text-xs text-ink-secondary">{r.user_email}</div>
        </div>
      ),
    },
    {
      key: "submitted",
      header: "Submitted",
      render: (r) => (
        <span className="font-mono text-xs text-ink-secondary tabular-nums">
          {formatDateShort(r.submitted_at)}
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (r) => (
        <Badge
          tone={
            r.status === "approved"
              ? "success"
              : r.status === "rejected"
                ? "danger"
                : "warning"
          }
          dot
        >
          {r.status.charAt(0).toUpperCase() + r.status.slice(1)}
        </Badge>
      ),
    },
    {
      key: "actions",
      header: "Decision",
      align: "right",
      render: (r) =>
        r.status === "pending" ? (
          <div className="inline-flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => handleApproveClaim(r)}
              className="inline-flex h-8 items-center gap-1 rounded-[7px] bg-accent px-2.5 text-xs font-medium text-accent-ink hover:bg-accent-hover transition-colors"
            >
              <Check className="h-3.5 w-3.5" strokeWidth={1.5} />
              <span>Approve</span>
            </button>
            <button
              type="button"
              onClick={() => setRejectTarget(r)}
              className="inline-flex h-8 items-center gap-1 rounded-[7px] border border-hairline-strong bg-base px-2.5 text-xs font-medium text-ink-secondary hover:text-danger transition-colors"
            >
              <X className="h-3.5 w-3.5" strokeWidth={1.5} />
              <span>Reject</span>
            </button>
          </div>
        ) : (
          <span className="text-xs text-ink-muted">Resolved</span>
        ),
    },
  ];

  const pendingCount = claims.filter((c) => c.status === "pending").length;

  return (
    <AppShell
      portal="admin"
      title="Enrollment & Identity Claims"
      subtitle="Import student intake rosters and resolve 3-way index bindings"
    >
      <div
        role="tablist"
        aria-label="Enrollment management tabs"
        className="inline-flex gap-1 rounded-[10px] border border-hairline bg-raised p-1"
      >
        <button
          type="button"
          role="tab"
          aria-selected={tab === "roster"}
          onClick={() => setTab("roster")}
          className={cn(
            "h-9 rounded-[8px] px-4 text-sm font-medium transition-colors",
            tab === "roster"
              ? "border border-hairline-strong bg-card text-ink-primary"
              : "text-ink-secondary hover:text-ink-primary"
          )}
        >
          Roster Import
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "claims"}
          onClick={() => setTab("claims")}
          className={cn(
            "inline-flex h-9 items-center gap-2 rounded-[8px] px-4 text-sm font-medium transition-colors",
            tab === "claims"
              ? "border border-hairline-strong bg-card text-ink-primary"
              : "text-ink-secondary hover:text-ink-primary"
          )}
        >
          <span>Identity Claim Approvals</span>
          {pendingCount > 0 ? (
            <Badge tone="crimson" mono>
              {pendingCount}
            </Badge>
          ) : null}
        </button>
      </div>

      {tab === "roster" ? (
        <form
          onSubmit={handleRosterUpload}
          className="max-w-2xl rounded-[12px] border border-hairline bg-card p-6 space-y-5"
        >
          <div>
            <h1 className="font-display text-2xl font-medium text-ink-primary">
              Upload cohort enrollment sheet
            </h1>
            <p className="mt-1 text-sm text-ink-secondary">
              Accepts CSV or Excel (.xlsx / .xls) containing index_number, initials,
              full_name, degree_program_code, and batch_year columns.
            </p>
          </div>

          <div className="rounded-[12px] border border-dashed border-hairline-strong bg-base p-8 text-center">
            <input
              id="roster-file"
              type="file"
              accept=".csv,.xlsx,.xls"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="sr-only"
            />
            <label
              htmlFor="roster-file"
              className="flex cursor-pointer flex-col items-center gap-2"
            >
              <FileSpreadsheet className="h-7 w-7 text-accent" strokeWidth={1.5} />
              <span className="text-sm font-medium text-ink-primary">
                {file ? file.name : "Choose CSV or Excel roster file"}
              </span>
              <span className="text-xs text-ink-muted">
                UTF-8 CSV or Microsoft Excel workbook
              </span>
            </label>
          </div>

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={!file || uploading}
              className="h-10 rounded-[8px] bg-accent px-5 text-sm font-medium text-accent-ink hover:bg-accent-hover disabled:opacity-50 transition-colors"
            >
              {uploading ? "Importing roster..." : "Import enrollment roster"}
            </button>
          </div>

          {uploadResult ? (
            <div className="rounded-[10px] border border-success/35 bg-success/10 p-4 text-sm text-success">
              Enrolled {uploadResult.enrolled_count} student records
              {uploadResult.duplicates > 0
                ? ` (${uploadResult.duplicates} existing records updated)`
                : ""}
              .
            </div>
          ) : null}
        </form>
      ) : (
        <div className="space-y-4">
          {loadingClaims ? (
            <div className="rounded-[12px] border border-hairline bg-card p-10 text-center text-sm text-ink-muted">
              Loading identity claims...
            </div>
          ) : (
            <DataTable
              columns={claimColumns}
              data={claims}
              rowKey={(c) => c.id}
              caption="Pending and resolved student identity claims"
              emptyMessage="No student identity claims pending review."
            />
          )}
        </div>
      )}

      <ModalDialog
        open={Boolean(rejectTarget)}
        onClose={() => {
          setRejectTarget(null);
          setRejectReason("");
        }}
        title="Reject identity claim"
        description={
          rejectTarget
            ? `Provide a reason for rejecting ${rejectTarget.user_email} (${rejectTarget.index_number}).`
            : undefined
        }
        footer={
          <>
            <button
              type="button"
              onClick={() => {
                setRejectTarget(null);
                setRejectReason("");
              }}
              className="h-9 rounded-[8px] border border-hairline-strong bg-base px-4 text-sm font-medium text-ink-secondary"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={handleRejectSubmit}
              className="h-9 rounded-[8px] bg-danger px-4 text-sm font-medium text-white"
            >
              Confirm rejection
            </button>
          </>
        }
      >
        <div>
          <label
            htmlFor="reject-reason"
            className="block text-sm font-medium text-ink-secondary"
          >
            Rejection reason
          </label>
          <textarea
            id="reject-reason"
            rows={3}
            value={rejectReason}
            onChange={(e) => setRejectReason(e.target.value)}
            placeholder="Index number belongs to another registered student account."
            className="mt-1.5 w-full rounded-[8px] border border-hairline-strong bg-base p-3 text-sm text-ink-primary focus:border-accent focus:outline-none"
          />
        </div>
      </ModalDialog>
    </AppShell>
  );
}
