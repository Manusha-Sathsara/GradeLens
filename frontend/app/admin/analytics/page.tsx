"use client";

import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Search } from "lucide-react";
import { AppShell } from "@/components/ui/AppShell";
import { Badge } from "@/components/ui/Badge";
import { DataTable, type TableColumn } from "@/components/ui/DataTable";
import { api } from "@/lib/api";
import { DEMO_ANALYTICS, DEMO_AUDIT_LOGS } from "@/lib/demo-data";
import { isDevAuthEnabled } from "@/lib/dev-session";
import type {
  AnalyticsSummary,
  AtRiskStudentItem,
  AuditLogEntry,
} from "@/lib/types";
import { formatDateShort, formatGPA } from "@/lib/utils";

export default function AdminAnalyticsPage() {
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null);
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [batchYear, setBatchYear] = useState<string>("");
  const [logSearch, setLogSearch] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    Promise.all([
      api.getAnalytics(batchYear ? parseInt(batchYear, 10) : undefined),
      api.getAuditLogs(100),
    ])
      .then(([a, l]) => {
        if (cancelled) return;
        setAnalytics(a);
        setLogs(l);
      })
      .catch(() => {
        if (cancelled || !isDevAuthEnabled()) return;
        setAnalytics(DEMO_ANALYTICS);
        setLogs(DEMO_AUDIT_LOGS);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [batchYear]);

  const filteredLogs = useMemo(() => {
    const q = logSearch.trim().toLowerCase();
    if (!q) return logs;
    return logs.filter(
      (l) =>
        l.actor.toLowerCase().includes(q) ||
        l.action.toLowerCase().includes(q) ||
        l.details.toLowerCase().includes(q)
    );
  }, [logs, logSearch]);

  const atRiskColumns: TableColumn<AtRiskStudentItem>[] = [
    {
      key: "index",
      header: "Index",
      render: (r) => (
        <span className="font-mono text-sm font-medium text-ink-primary">
          {r.index_number}
        </span>
      ),
    },
    {
      key: "student",
      header: "Student",
      render: (r) => (
        <div>
          <div className="text-sm font-medium text-ink-primary">
            {r.full_name || "Unclaimed"}
          </div>
          <div className="text-xs text-ink-muted">
            {r.degree_program_code} · Batch {r.batch_year}
          </div>
        </div>
      ),
    },
    {
      key: "cgpa",
      header: "CGPA",
      align: "right",
      render: (r) => (
        <span className="font-mono text-sm font-semibold text-danger tabular-nums">
          {formatGPA(r.cgpa)}
        </span>
      ),
    },
    {
      key: "flags",
      header: "Repeats / AB",
      align: "right",
      render: (r) => (
        <span className="font-mono text-xs text-ink-secondary tabular-nums">
          {r.repeat_count} repeats · {r.hold_or_ab_count} AB/Hold
        </span>
      ),
    },
    {
      key: "reason",
      header: "Flag Reason",
      render: (r) => <Badge tone="warning">{r.risk_reason}</Badge>,
    },
  ];

  const logColumns: TableColumn<AuditLogEntry>[] = [
    {
      key: "time",
      header: "Date",
      render: (r) => (
        <span className="font-mono text-xs text-ink-secondary tabular-nums">
          {formatDateShort(r.timestamp)}
        </span>
      ),
    },
    {
      key: "actor",
      header: "Actor",
      render: (r) => (
        <span className="font-mono text-xs text-ink-primary">{r.actor}</span>
      ),
    },
    {
      key: "action",
      header: "Action",
      render: (r) => (
        <Badge tone="neutral" mono>
          {r.action}
        </Badge>
      ),
    },
    {
      key: "details",
      header: "Audit Details",
      render: (r) => (
        <span className="text-sm text-ink-secondary">{r.details}</span>
      ),
    },
  ];

  return (
    <AppShell
      portal="admin"
      title="Cohort Analytics & Audit Trail"
      subtitle="Grade distribution curves, academic standing risk alerts, and immutable logs"
      actions={
        <select
          aria-label="Filter analytics by batch"
          value={batchYear}
          onChange={(e) => setBatchYear(e.target.value)}
          className="h-8 rounded-[8px] border border-hairline-strong bg-card px-3 text-xs text-ink-primary"
        >
          <option value="">All batches</option>
          <option value="2021">Batch 2021</option>
          <option value="2022">Batch 2022</option>
          <option value="2023">Batch 2023</option>
          <option value="2024">Batch 2024</option>
        </select>
      }
    >
      {loading || !analytics ? (
        <div className="rounded-[12px] border border-hairline bg-card p-12 text-center text-sm text-ink-muted">
          Loading cohort analytics...
        </div>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <div className="rounded-[12px] border border-hairline bg-card p-5">
              <div className="text-xs text-ink-muted">Cohort Size</div>
              <div className="mt-1 font-mono text-3xl font-medium text-ink-primary tabular-nums">
                {analytics.total_students}
              </div>
            </div>
            <div className="rounded-[12px] border border-hairline bg-card p-5">
              <div className="text-xs text-ink-muted">Mean Weighted FGPA</div>
              <div className="mt-1 font-mono text-3xl font-medium text-accent tabular-nums">
                {formatGPA(analytics.mean_fgpa)}
              </div>
            </div>
            <div className="rounded-[12px] border border-hairline bg-card p-5">
              <div className="text-xs text-ink-muted">First Class Track</div>
              <div className="mt-1 font-mono text-3xl font-medium text-success tabular-nums">
                {analytics.first_class_count}
              </div>
            </div>
            <div className="rounded-[12px] border border-hairline bg-card p-5">
              <div className="text-xs text-ink-muted">At-Risk Students</div>
              <div className="mt-1 font-mono text-3xl font-medium text-danger tabular-nums">
                {analytics.at_risk_count}
              </div>
            </div>
          </div>

          {/* Grade Distribution Bar Chart */}
          <section className="rounded-[12px] border border-hairline bg-card p-5 sm:p-6">
            <div>
              <h2 className="font-display text-xl font-medium text-ink-primary">
                Grade distribution across published results
              </h2>
              <p className="mt-0.5 text-xs text-ink-muted">
                Counts of awarded grades from A+ through AB
              </p>
            </div>
            <div className="mt-6 h-[280px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={analytics.grade_distribution}
                  margin={{ top: 8, right: 12, left: -12, bottom: 4 }}
                >
                  <CartesianGrid
                    stroke="var(--hairline)"
                    strokeDasharray="3 3"
                    vertical={false}
                  />
                  <XAxis
                    dataKey="grade"
                    tick={{ fill: "var(--text-muted)", fontSize: 12, fontFamily: "var(--font-mono)" }}
                    axisLine={{ stroke: "var(--hairline-strong)" }}
                    tickLine={false}
                  />
                  <YAxis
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
                  <Bar
                    dataKey="count"
                    name="Awarded count"
                    fill="var(--accent)"
                    radius={[6, 6, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          {/* At-Risk Students Table */}
          <section className="space-y-3">
            <h2 className="font-display text-xl font-medium text-ink-primary">
              Academic standing alerts (At-Risk)
            </h2>
            <DataTable
              columns={atRiskColumns}
              data={analytics.at_risk_students}
              rowKey={(r) => r.index_number}
              caption="At-risk students requiring academic counseling"
              emptyMessage="No students flagged below minimum academic thresholds."
            />
          </section>

          {/* Immutable Audit Logs */}
          <section className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="font-display text-xl font-medium text-ink-primary">
                Immutable audit logs
              </h2>
              <div className="relative w-full sm:w-72">
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                  strokeWidth={1.5}
                />
                <input
                  type="search"
                  value={logSearch}
                  onChange={(e) => setLogSearch(e.target.value)}
                  placeholder="Filter by actor, action, or detail"
                  className="h-9 w-full rounded-[8px] border border-hairline-strong bg-card pl-9 pr-3 text-sm text-ink-primary placeholder:text-ink-muted focus:border-accent focus:outline-none"
                />
              </div>
            </div>
            <DataTable
              columns={logColumns}
              data={filteredLogs}
              rowKey={(r) => r.id}
              caption="Immutable registry audit trail"
              emptyMessage="No audit log entries match your filter."
            />
          </section>
        </>
      )}
    </AppShell>
  );
}
