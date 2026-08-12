"use client";

import { useEffect, useMemo, useState } from "react";
import { Plus, RotateCcw, Trash2 } from "lucide-react";
import { AppShell } from "@/components/ui/AppShell";
import { Badge } from "@/components/ui/Badge";
import { api } from "@/lib/api";
import { DEMO_STUDENT_DASHBOARD } from "@/lib/demo-data";
import { isDevAuthEnabled } from "@/lib/dev-session";
import type { WhatIfModuleInput } from "@/lib/types";
import { formatGPA, getClassAward, getGradePoint } from "@/lib/utils";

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
];

function semesterToYear(semester: number): number {
  return Math.min(4, Math.max(1, Math.ceil(semester / 2)));
}

export default function StudentSimulatorPage() {
  const [rows, setRows] = useState<WhatIfModuleInput[]>([]);
  const [baselineFgpa, setBaselineFgpa] = useState<number>(0);
  const [loading, setLoading] = useState(true);

  const [newCode, setNewCode] = useState("IS4101");
  const [newName, setNewName] = useState("Information Systems Strategy");
  const [newCredits, setNewCredits] = useState("3");
  const [newSemester, setNewSemester] = useState("7");
  const [newGrade, setNewGrade] = useState("A-");

  const loadBaseline = () => {
    setLoading(true);
    api
      .getMyDashboard()
      .then((res) => {
        setBaselineFgpa(res.weighted_fgpa);
        setRows(
          res.results.map((r) => ({
            module_code: r.module_code,
            module_name: r.module_name,
            credits: r.credits,
            semester: r.semester,
            projected_grade: r.grade,
            attempt_number: r.attempt_number,
            is_non_gpa: r.is_non_gpa,
          }))
        );
      })
      .catch(() => {
        if (isDevAuthEnabled()) {
          setBaselineFgpa(DEMO_STUDENT_DASHBOARD.weighted_fgpa);
          setRows(
            DEMO_STUDENT_DASHBOARD.results.map((r) => ({
              module_code: r.module_code,
              module_name: r.module_name,
              credits: r.credits,
              semester: r.semester,
              projected_grade: r.grade,
              attempt_number: r.attempt_number,
              is_non_gpa: r.is_non_gpa,
            }))
          );
        }
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadBaseline();
  }, []);

  const simulation = useMemo(() => {
    const yearMap: Record<number, { pts: number; cr: number }> = {
      1: { pts: 0, cr: 0 },
      2: { pts: 0, cr: 0 },
      3: { pts: 0, cr: 0 },
      4: { pts: 0, cr: 0 },
    };

    let totalPts = 0;
    let totalCr = 0;
    const capped: string[] = [];

    for (const r of rows) {
      if (r.is_non_gpa) continue;
      let gp = getGradePoint(r.projected_grade);
      if (r.attempt_number >= 2 && gp > 2.0) {
        gp = 2.0;
        capped.push(r.module_code);
      }
      totalPts += gp * r.credits;
      totalCr += r.credits;
      const yr = semesterToYear(r.semester);
      yearMap[yr].pts += gp * r.credits;
      yearMap[yr].cr += r.credits;
    }

    const cgpa = totalCr > 0 ? totalPts / totalCr : 0;

    const weights: Record<number, number> = { 1: 0.2, 2: 0.2, 3: 0.3, 4: 0.3 };
    let activeWeightSum = 0;
    let weightedSum = 0;
    const yearly = [1, 2, 3, 4].map((yr) => {
      const { pts, cr } = yearMap[yr];
      const gpa = cr > 0 ? pts / cr : 0;
      if (cr > 0) {
        weightedSum += gpa * weights[yr];
        activeWeightSum += weights[yr];
      }
      return { year: yr, gpa, weight: weights[yr], credits: cr };
    });

    const fgpa =
      activeWeightSum > 0
        ? Math.round((weightedSum / activeWeightSum) * 100) / 100
        : 0;

    return {
      cgpa,
      fgpa,
      delta: fgpa - baselineFgpa,
      awardClass: getClassAward(fgpa),
      yearly,
      capped,
    };
  }, [rows, baselineFgpa]);

  const handleGradeChange = (idx: number, grade: string) => {
    setRows((prev) =>
      prev.map((r, i) => (i === idx ? { ...r, projected_grade: grade } : r))
    );
  };

  const handleAttemptToggle = (idx: number) => {
    setRows((prev) =>
      prev.map((r, i) =>
        i === idx
          ? { ...r, attempt_number: r.attempt_number >= 2 ? 1 : 2 }
          : r
      )
    );
  };

  const handleAddModule = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCode.trim()) return;
    setRows((prev) => [
      ...prev,
      {
        module_code: newCode.trim().toUpperCase(),
        module_name: newName.trim() || "Projected module",
        credits: Math.max(0.5, parseFloat(newCredits) || 3),
        semester: Math.min(8, Math.max(1, parseInt(newSemester, 10) || 7)),
        projected_grade: newGrade,
        attempt_number: 1,
        is_non_gpa: false,
      },
    ]);
    setNewCode("");
    setNewName("");
  };

  const handleRemove = (idx: number) => {
    setRows((prev) => prev.filter((_, i) => i !== idx));
  };

  return (
    <AppShell
      portal="student"
      title="What-If GPA & Honours Simulator"
      subtitle="Model upcoming semester grades and repeat C-caps against SUSL weighting"
      actions={
        <button
          type="button"
          onClick={loadBaseline}
          className="inline-flex h-8 items-center gap-1.5 rounded-[8px] border border-hairline-strong bg-card px-3 text-xs font-medium text-ink-primary hover:bg-raised transition-colors"
        >
          <RotateCcw className="h-3.5 w-3.5" strokeWidth={1.5} />
          <span>Reset to published</span>
        </button>
      }
    >
      {loading ? (
        <div className="rounded-[12px] border border-hairline bg-card p-12 text-center text-sm text-ink-muted">
          Loading baseline modules...
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Left: Projection Summary & Add Form */}
          <div className="space-y-6 lg:col-span-4">
            <div className="rounded-[12px] border border-hairline-strong bg-card p-6">
              <div className="text-xs text-ink-muted">Simulated Weighted FGPA</div>
              <div className="mt-1 flex items-baseline gap-3">
                <span className="font-mono text-4xl font-medium text-accent tabular-nums">
                  {formatGPA(simulation.fgpa)}
                </span>
                <span className="font-mono text-sm text-ink-secondary tabular-nums">
                  {simulation.delta >= 0 ? "+" : ""}
                  {simulation.delta.toFixed(2)} vs current
                </span>
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <Badge tone={simulation.fgpa >= 3.7 ? "success" : "info"}>
                  {simulation.awardClass}
                </Badge>
                <span className="font-mono text-xs text-ink-muted tabular-nums">
                  CGPA {formatGPA(simulation.cgpa)}
                </span>
              </div>

              <div className="mt-5 space-y-2 border-t border-hairline pt-4">
                {simulation.yearly.map((y) => (
                  <div
                    key={y.year}
                    className="flex items-center justify-between text-xs"
                  >
                    <span className="text-ink-secondary">
                      Year {y.year} ({Math.round(y.weight * 100)}%)
                    </span>
                    <span className="font-mono font-medium text-ink-primary tabular-nums">
                      {y.credits > 0 ? `${formatGPA(y.gpa)} (${y.credits} cr)` : "—"}
                    </span>
                  </div>
                ))}
              </div>

              <div className="mt-5 border-t border-hairline pt-4 text-xs text-ink-muted space-y-1">
                <div className="flex justify-between font-mono tabular-nums">
                  <span>First Class</span>
                  <span>3.70 – 4.00</span>
                </div>
                <div className="flex justify-between font-mono tabular-nums">
                  <span>2nd Upper</span>
                  <span>3.30 – 3.69</span>
                </div>
                <div className="flex justify-between font-mono tabular-nums">
                  <span>2nd Lower</span>
                  <span>2.70 – 3.29</span>
                </div>
                <div className="flex justify-between font-mono tabular-nums">
                  <span>Pass</span>
                  <span>2.00 – 2.69</span>
                </div>
              </div>
            </div>

            <form
              onSubmit={handleAddModule}
              className="rounded-[12px] border border-hairline bg-card p-5 space-y-3"
            >
              <h2 className="font-display text-lg font-medium text-ink-primary">
                Add hypothetical module
              </h2>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label
                    htmlFor="sim-code"
                    className="block text-xs font-medium text-ink-secondary"
                  >
                    Code
                  </label>
                  <input
                    id="sim-code"
                    type="text"
                    required
                    value={newCode}
                    onChange={(e) => setNewCode(e.target.value)}
                    placeholder="IS4101"
                    className="mt-1 h-9 w-full rounded-[8px] border border-hairline-strong bg-base px-2.5 font-mono text-sm text-ink-primary focus:border-accent focus:outline-none"
                  />
                </div>
                <div>
                  <label
                    htmlFor="sim-sem"
                    className="block text-xs font-medium text-ink-secondary"
                  >
                    Semester
                  </label>
                  <select
                    id="sim-sem"
                    value={newSemester}
                    onChange={(e) => setNewSemester(e.target.value)}
                    className="mt-1 h-9 w-full rounded-[8px] border border-hairline-strong bg-base px-2.5 text-sm text-ink-primary focus:border-accent focus:outline-none"
                  >
                    {[1, 2, 3, 4, 5, 6, 7, 8].map((s) => (
                      <option key={s} value={s}>
                        Sem {s}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label
                  htmlFor="sim-name"
                  className="block text-xs font-medium text-ink-secondary"
                >
                  Module title
                </label>
                <input
                  id="sim-name"
                  type="text"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="Final Year Elective"
                  className="mt-1 h-9 w-full rounded-[8px] border border-hairline-strong bg-base px-2.5 text-sm text-ink-primary focus:border-accent focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label
                    htmlFor="sim-cr"
                    className="block text-xs font-medium text-ink-secondary"
                  >
                    Credits
                  </label>
                  <input
                    id="sim-cr"
                    type="number"
                    step="0.5"
                    min="0.5"
                    value={newCredits}
                    onChange={(e) => setNewCredits(e.target.value)}
                    className="mt-1 h-9 w-full rounded-[8px] border border-hairline-strong bg-base px-2.5 font-mono text-sm text-ink-primary focus:border-accent focus:outline-none"
                  />
                </div>
                <div>
                  <label
                    htmlFor="sim-grade"
                    className="block text-xs font-medium text-ink-secondary"
                  >
                    Projected grade
                  </label>
                  <select
                    id="sim-grade"
                    value={newGrade}
                    onChange={(e) => setNewGrade(e.target.value)}
                    className="mt-1 h-9 w-full rounded-[8px] border border-hairline-strong bg-base px-2.5 font-mono text-sm text-ink-primary focus:border-accent focus:outline-none"
                  >
                    {VALID_GRADES.map((g) => (
                      <option key={g} value={g}>
                        {g}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <button
                type="submit"
                className="flex h-9 w-full items-center justify-center gap-1.5 rounded-[8px] bg-accent text-sm font-medium text-accent-ink hover:bg-accent-hover transition-colors"
              >
                <Plus className="h-4 w-4" strokeWidth={1.5} />
                <span>Add to simulation</span>
              </button>
            </form>
          </div>

          {/* Right: Interactive Module Ledger */}
          <div className="lg:col-span-8">
            <div className="table-wrapper max-h-[680px]">
              <table className="ledger-table">
                <thead>
                  <tr>
                    <th>Sem</th>
                    <th>Module</th>
                    <th className="text-right">Cr</th>
                    <th>Attempt</th>
                    <th>Simulated grade</th>
                    <th className="text-right">Effective GP</th>
                    <th className="text-right">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r, idx) => {
                    const rawGp = getGradePoint(r.projected_grade);
                    const isCapped = r.attempt_number >= 2 && rawGp > 2.0;
                    const effectiveGp = r.is_non_gpa ? 0 : isCapped ? 2.0 : rawGp;

                    return (
                      <tr key={`${r.module_code}-${idx}`}>
                        <td className="font-mono text-xs text-ink-secondary tabular-nums">
                          S{r.semester}
                        </td>
                        <td>
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-sm font-medium text-ink-primary">
                              {r.module_code}
                            </span>
                            {r.is_non_gpa ? <Badge tone="neutral">Non-GPA</Badge> : null}
                            {isCapped ? (
                              <Badge tone="warning" mono>
                                C-Cap
                              </Badge>
                            ) : null}
                          </div>
                          <div className="text-xs text-ink-muted">{r.module_name}</div>
                        </td>
                        <td className="text-right font-mono text-sm text-ink-secondary tabular-nums">
                          {r.credits.toFixed(1)}
                        </td>
                        <td>
                          <button
                            type="button"
                            onClick={() => handleAttemptToggle(idx)}
                            className="rounded-[6px] border border-hairline-strong bg-base px-2 py-1 font-mono text-xs text-ink-secondary hover:bg-raised transition-colors tabular-nums"
                            title="Toggle first vs repeat attempt"
                          >
                            #{r.attempt_number}
                          </button>
                        </td>
                        <td>
                          <select
                            aria-label={`Grade for ${r.module_code}`}
                            value={r.projected_grade}
                            onChange={(e) => handleGradeChange(idx, e.target.value)}
                            className="h-8 rounded-[6px] border border-hairline-strong bg-base px-2 font-mono text-xs text-ink-primary focus:border-accent focus:outline-none"
                          >
                            {VALID_GRADES.map((g) => (
                              <option key={g} value={g}>
                                {g}
                              </option>
                            ))}
                          </select>
                        </td>
                        <td className="text-right font-mono text-sm font-medium text-ink-primary tabular-nums">
                          {r.is_non_gpa ? "Excluded" : effectiveGp.toFixed(2)}
                        </td>
                        <td className="text-right">
                          <button
                            type="button"
                            onClick={() => handleRemove(idx)}
                            className="inline-flex h-7 w-7 items-center justify-center rounded-[6px] text-ink-muted hover:bg-raised hover:text-danger transition-colors"
                            aria-label={`Remove ${r.module_code}`}
                          >
                            <Trash2 className="h-3.5 w-3.5" strokeWidth={1.5} />
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
