import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatGPA(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "0.00";
  }
  return value.toFixed(2);
}

export function formatCredits(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "0.0";
  }
  return Number.isInteger(value) ? value.toFixed(1) : value.toFixed(1);
}

export type AwardClass =
  | "First Class"
  | "Second Class (Upper Division)"
  | "Second Class (Lower Division)"
  | "Pass"
  | "Incomplete";

export function getClassAward(fgpa: number): AwardClass {
  if (fgpa >= 3.7) return "First Class";
  if (fgpa >= 3.3) return "Second Class (Upper Division)";
  if (fgpa >= 2.7) return "Second Class (Lower Division)";
  if (fgpa >= 2.0) return "Pass";
  return "Incomplete";
}

export function getGradePoint(grade: string): number {
  const map: Record<string, number> = {
    "A+": 4.0,
    A: 4.0,
    "A-": 3.7,
    "B+": 3.3,
    B: 3.0,
    "B-": 2.7,
    "C+": 2.3,
    C: 2.0,
    "C-": 1.7,
    "D+": 1.3,
    D: 1.0,
    E: 0.0,
    AB: 0.0,
  };
  return map[grade.toUpperCase()] ?? 0.0;
}

export function getGradeBadgeTone(
  grade: string
): "success" | "info" | "warning" | "danger" | "neutral" {
  const g = grade.toUpperCase();
  if (["A+", "A", "A-"].includes(g)) return "success";
  if (["B+", "B", "B-"].includes(g)) return "info";
  if (["C+", "C", "C-"].includes(g)) return "warning";
  if (["D+", "D", "E", "AB"].includes(g)) return "danger";
  return "neutral";
}

/**
 * Neutralize spreadsheet formula injection vectors (=, +, -, @, \t, \r)
 */
export function sanitizeCSVCell(value: string | number | null | undefined): string {
  const str = String(value ?? "");
  const safe = /^[=+\-@\t\r]/.test(str) ? `'${str}` : str;
  if (/[",\n\r]/.test(safe)) {
    return `"${safe.replace(/"/g, '""')}"`;
  }
  return safe;
}

export function formatDateShort(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString("en-GB", {
    year: "numeric",
    month: "short",
    day: "2-digit",
  });
}
