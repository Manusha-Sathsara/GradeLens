"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ArrowRight, CheckCircle2, AlertTriangle } from "lucide-react";
import { AppShell } from "@/components/ui/AppShell";
import { Badge } from "@/components/ui/Badge";
import { api } from "@/lib/api";
import { DEMO_STUDENT_DASHBOARD } from "@/lib/demo-data";
import { isDevAuthEnabled } from "@/lib/dev-session";
import type { StudentDashboardData } from "@/lib/types";
import { formatCredits, formatGPA } from "@/lib/utils";

export default function StudentDashboardPage() {
  const [data, setData] = useState<StudentDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [previewMode, setPreviewMode] = useState(false);

  useEffect(() => {
    let cancelled = false;
    api
      .getMyDashboard()
      .then((res) => {
        if (!cancelled) {
          setData(res);
          setPreviewMode(false);
        }
      })
      .catch(() => {
        if (!cancelled && isDevAuthEnabled()) {
          setData(DEMO_STUDENT_DASHBOARD);
          setPreviewMode(true);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const progressPct = data
    ? Math.min(
        100,
        Math.round(
          (data.graduation_audit.total_credits_earned /
            data.graduation_audit.total_credits_required) *
            100
        )
      )
    : 0;

  return (
    <AppShell
      portal="student"
      title="Academic Overview"
      subtitle={
        data
          ? `${data.index_number} · BScHons in ${data.degree_program_code === "IS" ? "Information Systems" : "Computing & Information Systems"} · Batch ${data.batch_year}`
          : "Loading student ledger"
      }
      actions={
        previewMode ? (
          <Badge tone="warning" dot>
            Preview ledger
          </Badge>
        ) : null
      }
    >
      {loading ? (
        <div className="rounded-[12px] border border-hairline bg-card p-12 text-center text-sm text-ink-muted">
          Loading student ledger...
        </div>
      ) : !data ? (
        <div className="rounded-[12px] border border-hairline bg-card p-8 text-center">
          <h2 className="font-display text-xl text-ink-primary">
            Unable to load student record
          </h2>
          <p className="mt-2 text-sm text-ink-secondary">
            Ensure your account is bound to an enrolled index number or the API server is
            available.
          </p>
          <Link
            href="/claim"
            className="mt-4 inline-flex h-9 items-center rounded-[8px] bg-accent px-4 text-sm font-medium text-accent-ink"
          >
            Claim student index
          </Link>
        </div>
      ) : (
        <>
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="font-display text-3xl font-normal text-ink-primary">
                {data.full_name || data.index_number}
              </h1>
              <p className="mt-1 text-sm text-ink-secondary">
                Standing calculated under FOC Student Handbook 2022/2023 regulations
              </p>
            </div>
            <div className="flex items-center gap-2">
              <Link
                href="/student/simulator"
                className="inline-flex h-9 items-center gap-1.5 rounded-[8px] border border-hairline-strong bg-card px-3.5 text-sm font-medium text-ink-primary hover:bg-raised transition-colors"
              >
                <span>Open GPA simulator</span>
              </Link>
              <Link
                href="/student/transcript"
                className="inline-flex h-9 items-center gap-1.5 rounded-[8px] bg-accent px-3.5 text-sm font-medium text-accent-ink hover:bg-accent-hover transition-colors"
              >
                <span>Full transcript</span>
                <ArrowRight className="h-4 w-4" strokeWidth={1.5} />
              </Link>
            </div>
          </div>

          {/* 4 Compact KPI Cards */}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <div className="rounded-[12px] border border-hairline bg-card p-5">
              <div className="text-xs text-ink-muted">Weighted Final GPA</div>
              <div className="mt-1.5 font-mono text-3xl font-medium text-accent tabular-nums">
                {formatGPA(data.weighted_fgpa)}
              </div>
              <div className="mt-1.5 text-xs text-ink-secondary">
                {data.award_class} projection
              </div>
            </div>

            <div className="rounded-[12px] border border-hairline bg-card p-5">
              <div className="text-xs text-ink-muted">Unweighted CGPA</div>
              <div className="mt-1.5 font-mono text-3xl font-medium text-ink-primary tabular-nums">
                {formatGPA(data.cgpa)}
              </div>
              <div className="mt-1.5 text-xs text-ink-secondary">
                Across {data.sgpa_by_semester.length} completed semesters
              </div>
            </div>

            <div className="rounded-[12px] border border-hairline bg-card p-5">
              <div className="text-xs text-ink-muted">GPA Credits Earned</div>
              <div className="mt-1.5 font-mono text-3xl font-medium text-ink-primary tabular-nums">
                {formatCredits(data.total_gpa_credits)}
              </div>
              <div className="mt-1.5 text-xs text-ink-secondary">
                {formatCredits(data.total_credits)} total incl. Non-GPA
              </div>
            </div>

            <div className="rounded-[12px] border border-hairline bg-card p-5">
              <div className="text-xs text-ink-muted">Cohort Rank</div>
              <div className="mt-1.5 font-mono text-3xl font-medium text-ink-primary tabular-nums">
                {data.cohort_rank ? `#${data.cohort_rank}` : "Private"}
              </div>
              <div className="mt-1.5 text-xs text-ink-secondary">
                {data.cohort_size
                  ? `Of ${data.cohort_size} enrolled peers`
                  : "Manage visibility in Settings"}
              </div>
            </div>
          </div>

          {/* Primary Chart + Graduation Audit */}
          <div className="grid gap-6 lg:grid-cols-12">
            {/* SGPA Trajectory vs Cohort Median */}
            <section className="rounded-[12px] border border-hairline bg-card p-5 sm:p-6 lg:col-span-8">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="font-display text-xl font-medium text-ink-primary">
                    SGPA trajectory vs cohort median
                  </h2>
                  <p className="mt-0.5 text-xs text-ink-muted">
                    Semester-by-semester grade point average compared against your intake
                    batch median
                  </p>
                </div>
                <Badge tone="crimson" mono>
                  0.2·Y1 + 0.2·Y2 + 0.3·Y3 + 0.3·Y4
                </Badge>
              </div>

              <div className="mt-6 h-[290px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={data.sgpa_by_semester.map((s) => ({
                      label: `Sem ${s.semester}`,
                      sgpa: Number(s.sgpa.toFixed(2)),
                      median: s.cohort_median ? Number(s.cohort_median.toFixed(2)) : undefined,
                    }))}
                    margin={{ top: 8, right: 16, left: -12, bottom: 4 }}
                  >
                    <CartesianGrid
                      stroke="var(--hairline)"
                      strokeDasharray="3 3"
                      vertical={false}
                    />
                    <XAxis
                      dataKey="label"
                      tick={{ fill: "var(--text-muted)", fontSize: 12, fontFamily: "var(--font-mono)" }}
                      axisLine={{ stroke: "var(--hairline-strong)" }}
                      tickLine={false}
                    />
                    <YAxis
                      domain={[1.5, 4.0]}
                      ticks={[1.5, 2.0, 2.5, 3.0, 3.5, 4.0]}
                      tick={{ fill: "var(--text-muted)", fontSize: 12, fontFamily: "var(--font-mono)" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "var(--bg-card)",
                        borderColor: "var(--hairline-strong)",
                        borderRadius: "10px",
                        fontSize: "12px",
                        fontFamily: "var(--font-mono)",
                        color: "var(--text-primary)",
                      }}
                    />
                    <Legend
                      wrapperStyle={{ fontSize: "12px", color: "var(--text-secondary)" }}
                    />
                    <Line
                      type="monotone"
                      dataKey="sgpa"
                      name="Your SGPA"
                      stroke="var(--accent)"
                      strokeWidth={2.25}
                      dot={{ r: 4, fill: "var(--accent)", strokeWidth: 0 }}
                      activeDot={{ r: 5 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="median"
                      name="Cohort median"
                      stroke="var(--text-muted)"
                      strokeWidth={1.75}
                      strokeDasharray="5 4"
                      dot={{ r: 3, fill: "var(--text-muted)", strokeWidth: 0 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>

              {/* Yearly Weighting Strip */}
              <div className="mt-5 grid grid-cols-2 gap-3 border-t border-hairline pt-4 sm:grid-cols-4">
                {data.yearly_gpa.map((yr) => (
                  <div
                    key={yr.year}
                    className="rounded-[8px] border border-hairline bg-base px-3 py-2.5"
                  >
                    <div className="flex items-center justify-between text-xs text-ink-muted">
                      <span>Year {yr.year}</span>
                      <span className="font-mono tabular-nums">
                        {Math.round(yr.weight * 100)}%
                      </span>
                    </div>
                    <div className="mt-1 font-mono text-base font-medium text-ink-primary tabular-nums">
                      {yr.credits > 0 ? formatGPA(yr.gpa) : "Pending"}
                    </div>
                  </div>
                ))}
              </div>
            </section>

            {/* Graduation Audit Panel */}
            <aside className="rounded-[12px] border border-hairline bg-card p-5 sm:p-6 lg:col-span-4 flex flex-col justify-between">
              <div className="space-y-5">
                <div>
                  <h2 className="font-display text-xl font-medium text-ink-primary">
                    Graduation audit
                  </h2>
                  <p className="mt-0.5 text-xs text-ink-muted">
                    139-credit BScHons degree completion ledger
                  </p>
                </div>

                <div>
                  <div className="flex items-baseline justify-between text-sm">
                    <span className="text-ink-secondary">Total credits earned</span>
                    <span className="font-mono font-medium text-ink-primary tabular-nums">
                      {data.graduation_audit.total_credits_earned} /{" "}
                      {data.graduation_audit.total_credits_required}
                    </span>
                  </div>
                  <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-raised">
                    <div
                      className="h-full rounded-full bg-accent"
                      style={{ width: `${progressPct}%` }}
                    />
                  </div>
                  <div className="mt-1.5 text-right font-mono text-xs text-ink-muted tabular-nums">
                    {progressPct}% complete
                  </div>
                </div>

                <dl className="space-y-2.5 border-t border-hairline pt-4 text-sm">
                  <div className="flex items-center justify-between">
                    <dt className="text-ink-secondary">Compulsory credits</dt>
                    <dd className="font-mono text-ink-primary tabular-nums">
                      {data.graduation_audit.compulsory_credits_earned}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between">
                    <dt className="text-ink-secondary">Elective credits</dt>
                    <dd className="font-mono text-ink-primary tabular-nums">
                      {data.graduation_audit.elective_credits_earned}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between">
                    <dt className="text-ink-secondary">Non-GPA credits</dt>
                    <dd className="font-mono text-ink-primary tabular-nums">
                      {data.graduation_audit.non_gpa_credits_earned}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between">
                    <dt className="text-ink-secondary">Repeat-capped modules</dt>
                    <dd className="font-mono text-ink-primary tabular-nums">
                      {data.graduation_audit.repeat_modules_count}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between">
                    <dt className="text-ink-secondary">Pending HOLD / MEDICAL</dt>
                    <dd className="font-mono text-ink-primary tabular-nums">
                      {data.graduation_audit.pending_hold_count +
                        data.graduation_audit.pending_medical_count}
                    </dd>
                  </div>
                </dl>
              </div>

              <div className="mt-6 rounded-[10px] border border-hairline bg-base p-3.5">
                {data.graduation_audit.first_class_eligible ? (
                  <div className="flex items-start gap-2.5">
                    <CheckCircle2
                      className="mt-0.5 h-4 w-4 shrink-0 text-success"
                      strokeWidth={1.5}
                    />
                    <div className="text-xs leading-relaxed text-ink-secondary">
                      <span className="font-medium text-ink-primary">
                        First Class threshold met.
                      </span>{" "}
                      Current weighted FGPA ({formatGPA(data.weighted_fgpa)}) meets the
                      3.70 regulatory benchmark.
                    </div>
                  </div>
                ) : (
                  <div className="flex items-start gap-2.5">
                    <AlertTriangle
                      className="mt-0.5 h-4 w-4 shrink-0 text-warning"
                      strokeWidth={1.5}
                    />
                    <div className="text-xs leading-relaxed text-ink-secondary">
                      <span className="font-medium text-ink-primary">
                        Class condition note.
                      </span>{" "}
                      {data.graduation_audit.disqualification_reasons[0] ||
                        "Maintain 3.70+ FGPA with no contributing module below C."}
                    </div>
                  </div>
                )}
              </div>
            </aside>
          </div>
        </>
      )}
    </AppShell>
  );
}
