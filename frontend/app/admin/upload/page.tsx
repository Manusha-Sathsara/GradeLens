"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, FileUp, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/ui/AppShell";
import { Badge } from "@/components/ui/Badge";
import { DataTable, type TableColumn } from "@/components/ui/DataTable";
import { useToast } from "@/components/ui/ToastProvider";
import { api } from "@/lib/api";
import { DEMO_OCR_BATCHES } from "@/lib/demo-data";
import { isDevAuthEnabled } from "@/lib/dev-session";
import type { OCRBatchSummary, OCRProvider } from "@/lib/types";
import { formatDateShort } from "@/lib/utils";

const MAX_PDF_BYTES = 25 * 1024 * 1024;

export default function AdminUploadPage() {
  const router = useRouter();
  const toast = useToast();

  const [file, setFile] = useState<File | null>(null);
  const [provider, setProvider] = useState<OCRProvider>("hybrid_opencv_gemini");
  const [moduleCode, setModuleCode] = useState("");
  const [semester, setSemester] = useState("");
  const [uploading, setUploading] = useState(false);

  const [batches, setBatches] = useState<OCRBatchSummary[]>([]);
  const [loadingBatches, setLoadingBatches] = useState(true);

  const loadBatches = () => {
    setLoadingBatches(true);
    api
      .getOCRBatches()
      .then((res) => setBatches(res))
      .catch(() => {
        if (isDevAuthEnabled()) setBatches(DEMO_OCR_BATCHES);
      })
      .finally(() => setLoadingBatches(false));
  };

  useEffect(() => {
    loadBatches();
  }, []);

  const validatePdfFile = async (candidate: File): Promise<boolean> => {
    if (candidate.size > MAX_PDF_BYTES) {
      toast.error("PDF exceeds the 25 MB upload limit.");
      return false;
    }
    const headerBuffer = await candidate.slice(0, 5).arrayBuffer();
    const headerText = new TextDecoder().decode(headerBuffer);
    if (headerText !== "%PDF-") {
      toast.error("Invalid file signature. Only authentic PDF documents (%PDF-) are accepted.");
      return false;
    }
    return true;
  };

  const handleFileChange = async (selected: File | null) => {
    if (!selected) {
      setFile(null);
      return;
    }
    const valid = await validatePdfFile(selected);
    if (valid) {
      setFile(selected);
    } else {
      setFile(null);
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      toast.error("Select a PDF result sheet before starting extraction.");
      return;
    }

    setUploading(true);
    try {
      const batch = await api.uploadResultsPdf(file, {
        provider,
        module_code: moduleCode.trim().toUpperCase() || undefined,
        semester: semester ? parseInt(semester, 10) : undefined,
      });
      toast.success(`Staged batch #${batch.id} (${batch.total_rows} extracted rows).`);
      setFile(null);
      router.push(`/admin/verify/${batch.id}`);
    } catch (err) {
      if (isDevAuthEnabled()) {
        toast.info("Queued simulated PDF batch in local preview mode.");
        router.push("/admin/verify/1");
      } else {
        toast.error(
          err instanceof Error ? err.message : "OCR ingestion failed."
        );
      }
    } finally {
      setUploading(false);
    }
  };

  const columns: TableColumn<OCRBatchSummary>[] = [
    {
      key: "id",
      header: "Batch",
      render: (r) => (
        <span className="font-mono text-xs font-medium text-ink-primary tabular-nums">
          #{r.id}
        </span>
      ),
    },
    {
      key: "file",
      header: "Result Sheet",
      render: (r) => (
        <div>
          <div className="font-medium text-ink-primary">{r.filename}</div>
          <div className="font-mono text-xs text-ink-muted tabular-nums">
            {r.module_code || "Auto"} · {r.page_count} pages · {r.provider}
          </div>
        </div>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (r) => (
        <Badge
          tone={
            r.status === "published"
              ? "success"
              : r.status === "in_review"
                ? "warning"
                : "neutral"
          }
          dot
        >
          {r.status === "in_review" ? "In review" : r.status}
        </Badge>
      ),
    },
    {
      key: "flagged",
      header: "Flagged",
      align: "right",
      render: (r) => (
        <span className="font-mono text-xs text-ink-secondary tabular-nums">
          {r.flagged_rows} / {r.total_rows}
        </span>
      ),
    },
    {
      key: "date",
      header: "Created",
      render: (r) => (
        <span className="font-mono text-xs text-ink-secondary tabular-nums">
          {formatDateShort(r.created_at)}
        </span>
      ),
    },
    {
      key: "open",
      header: "Action",
      align: "right",
      render: (r) => (
        <Link
          href={`/admin/verify/${r.id}`}
          className="inline-flex h-8 items-center gap-1 rounded-[7px] border border-hairline-strong bg-base px-2.5 text-xs font-medium text-ink-primary hover:bg-raised transition-colors"
        >
          <span>Open workbench</span>
          <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.5} />
        </Link>
      ),
    },
  ];

  return (
    <AppShell
      portal="admin"
      title="OCR Result Sheet Ingestion"
      subtitle="Upload multi-page Examination Board PDFs into human-in-the-loop staging"
    >
      <div className="grid gap-6 lg:grid-cols-12">
        <form
          onSubmit={handleUpload}
          className="rounded-[12px] border border-hairline bg-card p-6 space-y-5 lg:col-span-5"
        >
          <div>
            <h1 className="font-display text-2xl font-medium text-ink-primary">
              Stage PDF result sheet
            </h1>
            <p className="mt-1 text-xs leading-relaxed text-ink-secondary">
              Uploaded PDFs are validated for %PDF- magic bytes and routed to staging
              before any grades are published to student transcripts.
            </p>
          </div>

          <div className="rounded-[12px] border border-dashed border-hairline-strong bg-base p-6 text-center">
            <input
              id="pdf-upload"
              type="file"
              accept="application/pdf,.pdf"
              onChange={(e) => handleFileChange(e.target.files?.[0] || null)}
              className="sr-only"
            />
            <label
              htmlFor="pdf-upload"
              className="flex cursor-pointer flex-col items-center gap-2"
            >
              <FileUp className="h-7 w-7 text-accent" strokeWidth={1.5} />
              <span className="text-sm font-medium text-ink-primary">
                {file ? file.name : "Select scanned PDF result sheet"}
              </span>
              <span className="font-mono text-xs text-ink-muted tabular-nums">
                {file
                  ? `${(file.size / 1024).toFixed(1)} KB · %PDF- verified`
                  : "Multi-page PDF up to 25 MB"}
              </span>
            </label>
          </div>

          <div>
            <label
              htmlFor="ocr-provider"
              className="block text-sm font-medium text-ink-secondary"
            >
              Extraction pipeline
            </label>
            <select
              id="ocr-provider"
              value={provider}
              onChange={(e) => setProvider(e.target.value as OCRProvider)}
              className="mt-1.5 h-10 w-full rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary focus:border-accent focus:outline-none"
            >
              <option value="hybrid_opencv_gemini">
                Hybrid OpenCV Deskew + Gemini VLM (Recommended)
              </option>
              <option value="gemini_vlm">Gemini VLM Direct</option>
              <option value="opencv_heuristic">
                OpenCV Table Extractor (Offline)
              </option>
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label
                htmlFor="hint-module"
                className="block text-xs font-medium text-ink-secondary"
              >
                Module hint (optional)
              </label>
              <input
                id="hint-module"
                type="text"
                value={moduleCode}
                onChange={(e) => setModuleCode(e.target.value)}
                placeholder="IS3102"
                className="mt-1 h-9 w-full rounded-[8px] border border-hairline-strong bg-base px-3 font-mono text-sm text-ink-primary focus:border-accent focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="hint-sem"
                className="block text-xs font-medium text-ink-secondary"
              >
                Semester hint
              </label>
              <select
                id="hint-sem"
                value={semester}
                onChange={(e) => setSemester(e.target.value)}
                className="mt-1 h-9 w-full rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary focus:border-accent focus:outline-none"
              >
                <option value="">Auto-detect</option>
                {[1, 2, 3, 4, 5, 6, 7, 8].map((s) => (
                  <option key={s} value={s}>
                    Semester {s}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <button
            type="submit"
            disabled={uploading || !file}
            className="flex h-10 w-full items-center justify-center gap-2 rounded-[8px] bg-accent text-sm font-medium text-accent-ink hover:bg-accent-hover disabled:opacity-50 transition-colors"
          >
            <ShieldCheck className="h-4 w-4" strokeWidth={1.5} />
            <span>{uploading ? "Processing PDF pages..." : "Extract & stage batch"}</span>
          </button>
        </form>

        <section className="space-y-3 lg:col-span-7">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-xl font-medium text-ink-primary">
              Staging batch queue
            </h2>
            <span className="font-mono text-xs text-ink-muted tabular-nums">
              {batches.length} batches
            </span>
          </div>

          {loadingBatches ? (
            <div className="rounded-[12px] border border-hairline bg-card p-10 text-center text-sm text-ink-muted">
              Loading staging batches...
            </div>
          ) : (
            <DataTable
              columns={columns}
              data={batches}
              rowKey={(r) => r.id}
              caption="OCR staging batches"
              emptyMessage="No staged OCR batches found."
            />
          )}
        </section>
      </div>
    </AppShell>
  );
}
