"use client";

import { useState } from "react";
import Link from "next/link";
import { CheckCircle2, FileText } from "lucide-react";
import { PublicHeader } from "@/components/ui/PublicHeader";
import { useToast } from "@/components/ui/ToastProvider";
import { api } from "@/lib/api";
import type { DegreeProgramCode } from "@/lib/types";

export default function ClaimIndexPage() {
  const toast = useToast();

  const [indexNumber, setIndexNumber] = useState("");
  const [fullName, setFullName] = useState("");
  const [degreeProgram, setDegreeProgram] = useState<DegreeProgramCode>("IS");
  const [batchYear, setBatchYear] = useState("2022");
  const [email, setEmail] = useState("");
  const [note, setNote] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");

    const normalizedIndex = indexNumber.trim().toUpperCase();
    if (!/^(IS|CIS)\/\d{4}\/\d{3,4}$/.test(normalizedIndex) && !/^\d{2}(IS|CIS)\d{3,4}$/i.test(normalizedIndex)) {
      setError("Enter a valid Faculty of Computing index number, e.g. IS/2022/041.");
      return;
    }

    setSubmitting(true);
    try {
      await api.submitClaim({
        index_number: normalizedIndex,
        full_name: fullName.trim(),
        degree_program_code: degreeProgram,
        batch_year: parseInt(batchYear, 10),
        institutional_email: email.trim().toLowerCase(),
        note: note.trim() || undefined,
      });
      setSubmitted(true);
      toast.success("Identity claim submitted for registrar review.");
    } catch (err) {
      if (process.env.NEXT_PUBLIC_DEV_AUTH_MODE === "true") {
        setSubmitted(true);
        toast.info("Claim recorded in local preview mode.");
      } else {
        setError(
          err instanceof Error ? err.message : "Unable to submit index claim."
        );
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-base text-ink-primary">
      <PublicHeader />

      <main className="mx-auto max-w-[680px] px-4 py-12 sm:px-6">
        <div className="space-y-2">
          <div className="inline-flex items-center gap-2 text-xs text-ink-muted">
            <FileText className="h-4 w-4 text-accent" strokeWidth={1.5} />
            <span>3-way student identity resolution</span>
          </div>
          <h1 className="font-display text-3xl font-normal text-ink-primary sm:text-4xl">
            Claim your student index
          </h1>
          <p className="text-sm leading-relaxed text-ink-secondary">
            If your university Google account was not automatically matched to your
            enrolled index number during semester roster import, submit this verification
            request for Examination Office approval.
          </p>
        </div>

        {submitted ? (
          <div className="mt-8 rounded-[16px] border border-success/35 bg-card p-6 sm:p-8">
            <div className="flex items-start gap-3">
              <CheckCircle2
                className="mt-0.5 h-5 w-5 shrink-0 text-success"
                strokeWidth={1.5}
              />
              <div className="space-y-2">
                <h2 className="font-display text-xl font-medium text-ink-primary">
                  Verification request logged
                </h2>
                <p className="text-sm text-ink-secondary">
                  Your claim for{" "}
                  <span className="font-mono font-medium text-ink-primary">
                    {indexNumber.trim().toUpperCase()}
                  </span>{" "}
                  has been queued for administrative verification against the Senate
                  enrollment roster.
                </p>
                <div className="pt-3 flex flex-wrap gap-3">
                  <Link
                    href="/login"
                    className="inline-flex h-9 items-center rounded-[8px] bg-accent px-4 text-sm font-medium text-accent-ink hover:bg-accent-hover transition-colors"
                  >
                    Return to sign in
                  </Link>
                  <Link
                    href="/leaderboard"
                    className="inline-flex h-9 items-center rounded-[8px] border border-hairline-strong bg-base px-4 text-sm font-medium text-ink-primary hover:bg-raised transition-colors"
                  >
                    View cohort leaderboard
                  </Link>
                </div>
              </div>
            </div>
          </div>
        ) : (
          <form
            onSubmit={handleSubmit}
            className="mt-8 space-y-5 rounded-[16px] border border-hairline-strong bg-card p-6 sm:p-8"
          >
            {error ? (
              <div
                role="alert"
                className="rounded-[10px] border border-danger/35 bg-danger/10 px-4 py-3 text-sm text-danger"
              >
                {error}
              </div>
            ) : null}

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="claim-index"
                  className="block text-sm font-medium text-ink-secondary"
                >
                  Index number
                </label>
                <input
                  id="claim-index"
                  type="text"
                  required
                  value={indexNumber}
                  onChange={(e) => setIndexNumber(e.target.value)}
                  placeholder="IS/2022/041"
                  className="mt-1.5 h-10 w-full rounded-[8px] border border-hairline-strong bg-base px-3 font-mono text-sm text-ink-primary placeholder:text-ink-muted focus:border-accent focus:outline-none"
                />
              </div>

              <div>
                <label
                  htmlFor="claim-batch"
                  className="block text-sm font-medium text-ink-secondary"
                >
                  Intake batch year
                </label>
                <select
                  id="claim-batch"
                  value={batchYear}
                  onChange={(e) => setBatchYear(e.target.value)}
                  className="mt-1.5 h-10 w-full rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary focus:border-accent focus:outline-none"
                >
                  <option value="2021">2021</option>
                  <option value="2022">2022</option>
                  <option value="2023">2023</option>
                  <option value="2024">2024</option>
                </select>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="claim-degree"
                  className="block text-sm font-medium text-ink-secondary"
                >
                  Degree program
                </label>
                <select
                  id="claim-degree"
                  value={degreeProgram}
                  onChange={(e) =>
                    setDegreeProgram(e.target.value as DegreeProgramCode)
                  }
                  className="mt-1.5 h-10 w-full rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary focus:border-accent focus:outline-none"
                >
                  <option value="IS">BScHons in Information Systems (IS)</option>
                  <option value="CIS">
                    BScHons in Computing & Information Systems (CIS)
                  </option>
                </select>
              </div>

              <div>
                <label
                  htmlFor="claim-email"
                  className="block text-sm font-medium text-ink-secondary"
                >
                  University email
                </label>
                <input
                  id="claim-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@ms.sab.ac.lk"
                  className="mt-1.5 h-10 w-full rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary placeholder:text-ink-muted focus:border-accent focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="claim-name"
                className="block text-sm font-medium text-ink-secondary"
              >
                Full name as registered
              </label>
              <input
                id="claim-name"
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="K. M. Perera"
                className="mt-1.5 h-10 w-full rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary placeholder:text-ink-muted focus:border-accent focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="claim-note"
                className="block text-sm font-medium text-ink-secondary"
              >
                Verification note (optional)
              </label>
              <textarea
                id="claim-note"
                rows={3}
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder="Mention any recent registration transfer or name spelling discrepancy."
                className="mt-1.5 w-full rounded-[8px] border border-hairline-strong bg-base p-3 text-sm text-ink-primary placeholder:text-ink-muted focus:border-accent focus:outline-none"
              />
            </div>

            <div className="flex items-center justify-end gap-3 border-t border-hairline pt-4">
              <Link
                href="/login"
                className="inline-flex h-10 items-center rounded-[8px] border border-hairline-strong bg-base px-4 text-sm font-medium text-ink-secondary hover:text-ink-primary transition-colors"
              >
                Cancel
              </Link>
              <button
                type="submit"
                disabled={submitting}
                className="inline-flex h-10 items-center rounded-[8px] bg-accent px-5 text-sm font-medium text-accent-ink hover:bg-accent-hover disabled:opacity-50 transition-colors"
              >
                {submitting ? "Submitting..." : "Submit claim"}
              </button>
            </div>
          </form>
        )}
      </main>
    </div>
  );
}
