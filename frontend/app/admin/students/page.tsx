"use client";

import { useEffect, useMemo, useState } from "react";
import { Download, Edit3, Search, Trash2, X } from "lucide-react";
import { AppShell } from "@/components/ui/AppShell";
import { Badge } from "@/components/ui/Badge";
import { DataTable, type TableColumn } from "@/components/ui/DataTable";
import { ModalDialog } from "@/components/ui/ModalDialog";
import { useToast } from "@/components/ui/ToastProvider";
import { api } from "@/lib/api";
import { DEMO_STUDENTS, DEMO_STUDENT_TRANSCRIPT } from "@/lib/demo-data";
import { isDevAuthEnabled } from "@/lib/dev-session";
import type {
  DegreeProgramCode,
  StudentListItem,
  StudentTranscriptDetail,
} from "@/lib/types";
import {
  formatCredits,
  formatGPA,
  getGradeBadgeTone,
  sanitizeCSVCell,
} from "@/lib/utils";

export default function AdminStudentsPage() {
  const toast = useToast();
  const [students, setStudents] = useState<StudentListItem[]>([]);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState("");
  const [batchFilter, setBatchFilter] = useState("");
  const [degreeFilter, setDegreeFilter] = useState<"" | DegreeProgramCode>("");
  const [sortKey, setSortKey] = useState<"index" | "name" | "gpa">("index");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("asc");

  const [selectedTranscript, setSelectedTranscript] =
    useState<StudentTranscriptDetail | null>(null);
  const [drawerLoading, setDrawerLoading] = useState(false);

  const [editing, setEditing] = useState<StudentListItem | null>(null);
  const [editIndex, setEditIndex] = useState("");
  const [editName, setEditName] = useState("");
  const [editInitials, setEditInitials] = useState("");
  const [editDegree, setEditDegree] = useState<DegreeProgramCode>("IS");
  const [editBatch, setEditBatch] = useState("2022");

  const [deleteTarget, setDeleteTarget] = useState<StudentListItem | null>(null);

  const loadStudents = () => {
    setLoading(true);
    api
      .getStudents({
        batch_year: batchFilter ? parseInt(batchFilter, 10) : undefined,
        degree_program_code: degreeFilter || undefined,
        sort_by: sortKey,
        order: sortOrder,
      })
      .then((res) => setStudents(res))
      .catch(() => {
        if (isDevAuthEnabled()) setStudents(DEMO_STUDENTS);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadStudents();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [batchFilter, degreeFilter, sortKey, sortOrder]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return students
      .filter((s) => {
        if (batchFilter && s.batch_year !== parseInt(batchFilter, 10)) return false;
        if (degreeFilter && s.degree_program_code !== degreeFilter) return false;
        if (
          q &&
          !s.index_number.toLowerCase().includes(q) &&
          !(s.full_name || "").toLowerCase().includes(q)
        ) {
          return false;
        }
        return true;
      })
      .sort((a, b) => {
        const dir = sortOrder === "asc" ? 1 : -1;
        if (sortKey === "gpa") return (a.weighted_fgpa - b.weighted_fgpa) * dir;
        if (sortKey === "name") {
          return (
            (a.full_name || a.index_number).localeCompare(
              b.full_name || b.index_number
            ) * dir
          );
        }
        return a.index_number.localeCompare(b.index_number) * dir;
      });
  }, [students, search, batchFilter, degreeFilter, sortKey, sortOrder]);

  const handleOpenDrawer = async (student: StudentListItem) => {
    setDrawerLoading(true);
    try {
      const detail = await api.getStudentTranscript(student.index_number);
      setSelectedTranscript(detail);
    } catch {
      if (isDevAuthEnabled()) {
        setSelectedTranscript({
          ...DEMO_STUDENT_TRANSCRIPT,
          index_number: student.index_number,
          full_name: student.full_name,
          initials: student.initials,
          degree_program_code: student.degree_program_code,
          batch_year: student.batch_year,
          cgpa: student.cgpa,
          weighted_fgpa: student.weighted_fgpa,
          total_credits: student.total_credits,
        });
      } else {
        toast.error("Failed to fetch student transcript.");
      }
    } finally {
      setDrawerLoading(false);
    }
  };

  const handleExportSenateCSV = () => {
    const headers = [
      "Index Number",
      "Full Name",
      "Program",
      "Batch Year",
      "CGPA",
      "Weighted FGPA",
      "Total Credits",
      "Enrolled",
    ];
    const rows = filtered.map((s) => [
      sanitizeCSVCell(s.index_number),
      sanitizeCSVCell(s.full_name || s.initials || ""),
      sanitizeCSVCell(s.degree_program_code),
      sanitizeCSVCell(s.batch_year),
      sanitizeCSVCell(s.cgpa.toFixed(2)),
      sanitizeCSVCell(s.weighted_fgpa.toFixed(2)),
      sanitizeCSVCell(s.total_credits.toFixed(1)),
      sanitizeCSVCell(s.is_enrolled ? "Yes" : "No"),
    ]);

    const csv = [headers.join(","), ...rows.map((r) => r.join(","))].join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `senate_cohort_export_${batchFilter || "all"}.csv`;
    a.click();
    URL.revokeObjectURL(url);
    toast.success(`Exported ${filtered.length} records (CSV formula-sanitized).`);
  };

  const openEditModal = (student: StudentListItem, e: React.MouseEvent) => {
    e.stopPropagation();
    setEditing(student);
    setEditIndex(student.index_number);
    setEditName(student.full_name || "");
    setEditInitials(student.initials || "");
    setEditDegree(student.degree_program_code);
    setEditBatch(String(student.batch_year));
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    try {
      const updated = await api.updateStudent(editing.id, {
        index_number: editIndex.trim().toUpperCase(),
        initials: editInitials.trim() || null,
        full_name: editName.trim() || null,
        degree_program_code: editDegree,
        batch_year: parseInt(editBatch, 10),
        is_enrolled: editing.is_enrolled,
      });
      setStudents((prev) =>
        prev.map((s) => (s.id === editing.id ? updated : s))
      );
      setEditing(null);
      toast.success("Student record updated.");
    } catch (err) {
      if (isDevAuthEnabled()) {
        setStudents((prev) =>
          prev.map((s) =>
            s.id === editing.id
              ? {
                  ...s,
                  index_number: editIndex.trim().toUpperCase(),
                  full_name: editName.trim() || null,
                  initials: editInitials.trim() || null,
                  degree_program_code: editDegree,
                  batch_year: parseInt(editBatch, 10),
                }
              : s
          )
        );
        setEditing(null);
        toast.info("Updated student in local preview mode.");
      } else {
        toast.error(err instanceof Error ? err.message : "Update failed.");
      }
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await api.deleteStudent(deleteTarget.id);
      setStudents((prev) => prev.filter((s) => s.id !== deleteTarget.id));
      if (selectedTranscript?.index_number === deleteTarget.index_number) {
        setSelectedTranscript(null);
      }
      toast.success(`Removed ${deleteTarget.index_number} from enrollment.`);
      setDeleteTarget(null);
    } catch (err) {
      if (isDevAuthEnabled()) {
        setStudents((prev) => prev.filter((s) => s.id !== deleteTarget.id));
        setDeleteTarget(null);
        toast.info("Removed student in local preview mode.");
      } else {
        toast.error(err instanceof Error ? err.message : "Delete failed.");
      }
    }
  };

  const handleSort = (key: string) => {
    const mapped = key === "gpa" ? "gpa" : key === "name" ? "name" : "index";
    if (sortKey === mapped) {
      setSortOrder((o) => (o === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(mapped);
      setSortOrder(mapped === "gpa" ? "desc" : "asc");
    }
  };

  const columns: TableColumn<StudentListItem>[] = [
    {
      key: "index",
      header: "Index",
      sortable: true,
      render: (r) => (
        <span className="font-mono text-sm font-medium text-ink-primary tabular-nums">
          {r.index_number}
        </span>
      ),
    },
    {
      key: "name",
      header: "Student Name",
      sortable: true,
      render: (r) => (
        <div>
          <div className="text-sm font-medium text-ink-primary">
            {r.full_name || r.initials || "Unclaimed"}
          </div>
          <div className="text-xs text-ink-muted">
            {r.degree_program_code} · Batch {r.batch_year}
          </div>
        </div>
      ),
    },
    {
      key: "gpa",
      header: "Weighted FGPA",
      align: "right",
      sortable: true,
      render: (r) => (
        <div className="font-mono tabular-nums">
          <span className="text-sm font-semibold text-accent">
            {formatGPA(r.weighted_fgpa)}
          </span>
          <span className="ml-2 text-xs text-ink-muted">
            (CGPA {formatGPA(r.cgpa)})
          </span>
        </div>
      ),
    },
    {
      key: "credits",
      header: "Credits",
      align: "right",
      render: (r) => (
        <span className="font-mono text-sm text-ink-secondary tabular-nums">
          {formatCredits(r.total_credits)}
        </span>
      ),
    },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      render: (r) => (
        <div className="inline-flex items-center gap-1">
          <button
            type="button"
            onClick={(e) => openEditModal(r, e)}
            className="inline-flex h-7 w-7 items-center justify-center rounded-[6px] text-ink-secondary hover:bg-raised hover:text-ink-primary"
            aria-label={`Edit ${r.index_number}`}
          >
            <Edit3 className="h-3.5 w-3.5" strokeWidth={1.5} />
          </button>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              setDeleteTarget(r);
            }}
            className="inline-flex h-7 w-7 items-center justify-center rounded-[6px] text-ink-secondary hover:bg-raised hover:text-danger"
            aria-label={`Delete ${r.index_number}`}
          >
            <Trash2 className="h-3.5 w-3.5" strokeWidth={1.5} />
          </button>
        </div>
      ),
    },
  ];

  return (
    <AppShell
      portal="admin"
      title="Student Directory"
      subtitle="Inspect full student transcripts, update enrollment records, and export Senate sheets"
      actions={
        <button
          type="button"
          onClick={handleExportSenateCSV}
          className="inline-flex h-8 items-center gap-1.5 rounded-[8px] bg-accent px-3 text-xs font-medium text-accent-ink hover:bg-accent-hover transition-colors"
        >
          <Download className="h-3.5 w-3.5" strokeWidth={1.5} />
          <span>Senate CSV export</span>
        </button>
      }
    >
      <div className="flex flex-wrap items-center gap-3 rounded-[12px] border border-hairline bg-card p-4">
        <div className="relative flex-1 min-w-[220px]">
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
            strokeWidth={1.5}
          />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by index number or full name"
            className="h-9 w-full rounded-[8px] border border-hairline-strong bg-base pl-9 pr-3 text-sm text-ink-primary placeholder:text-ink-muted focus:border-accent focus:outline-none"
          />
        </div>

        <select
          aria-label="Filter by program"
          value={degreeFilter}
          onChange={(e) => setDegreeFilter(e.target.value as "" | DegreeProgramCode)}
          className="h-9 rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary"
        >
          <option value="">All programs</option>
          <option value="IS">IS</option>
          <option value="CIS">CIS</option>
        </select>

        <select
          aria-label="Filter by batch"
          value={batchFilter}
          onChange={(e) => setBatchFilter(e.target.value)}
          className="h-9 rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary"
        >
          <option value="">All batches</option>
          <option value="2021">Batch 2021</option>
          <option value="2022">Batch 2022</option>
          <option value="2023">Batch 2023</option>
          <option value="2024">Batch 2024</option>
        </select>
      </div>

      <div className="grid gap-6 xl:grid-cols-12">
        <div className={selectedTranscript ? "xl:col-span-7" : "xl:col-span-12"}>
          {loading ? (
            <div className="rounded-[12px] border border-hairline bg-card p-10 text-center text-sm text-ink-muted">
              Loading student directory...
            </div>
          ) : (
            <DataTable
              columns={columns}
              data={filtered}
              rowKey={(r) => r.id}
              caption="Enrolled Student Directory"
              sortKey={sortKey}
              sortOrder={sortOrder}
              onSort={handleSort}
              onRowClick={handleOpenDrawer}
              selectedKey={
                students.find(
                  (s) => s.index_number === selectedTranscript?.index_number
                )?.id
              }
              emptyMessage="No students match the current filter."
            />
          )}
        </div>

        {/* Transcript Drawer Panel */}
        {selectedTranscript ? (
          <aside className="rounded-[12px] border border-hairline-strong bg-card p-5 space-y-5 xl:col-span-5">
            <div className="flex items-start justify-between gap-3 border-b border-hairline pb-4">
              <div>
                <div className="font-mono text-xs text-ink-muted">
                  {selectedTranscript.index_number} ·{" "}
                  {selectedTranscript.degree_program_code} · Batch{" "}
                  {selectedTranscript.batch_year}
                </div>
                <h2 className="mt-1 font-display text-2xl font-medium text-ink-primary">
                  {selectedTranscript.full_name || selectedTranscript.index_number}
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setSelectedTranscript(null)}
                className="inline-flex h-8 w-8 items-center justify-center rounded-[8px] border border-hairline text-ink-secondary hover:bg-raised"
                aria-label="Close transcript drawer"
              >
                <X className="h-4 w-4" strokeWidth={1.5} />
              </button>
            </div>

            {drawerLoading ? (
              <p className="text-sm text-ink-muted">Loading transcript...</p>
            ) : (
              <>
                <div className="grid grid-cols-3 gap-3">
                  <div className="rounded-[8px] border border-hairline bg-base p-3">
                    <div className="text-xs text-ink-muted">Weighted FGPA</div>
                    <div className="mt-0.5 font-mono text-lg font-semibold text-accent tabular-nums">
                      {formatGPA(selectedTranscript.weighted_fgpa)}
                    </div>
                  </div>
                  <div className="rounded-[8px] border border-hairline bg-base p-3">
                    <div className="text-xs text-ink-muted">CGPA</div>
                    <div className="mt-0.5 font-mono text-lg font-medium text-ink-primary tabular-nums">
                      {formatGPA(selectedTranscript.cgpa)}
                    </div>
                  </div>
                  <div className="rounded-[8px] border border-hairline bg-base p-3">
                    <div className="text-xs text-ink-muted">Credits</div>
                    <div className="mt-0.5 font-mono text-lg font-medium text-ink-primary tabular-nums">
                      {formatCredits(selectedTranscript.total_credits)}
                    </div>
                  </div>
                </div>

                <div className="max-h-[400px] overflow-y-auto rounded-[10px] border border-hairline">
                  <table className="w-full text-left text-xs">
                    <thead className="sticky top-0 border-b border-hairline bg-raised text-ink-secondary">
                      <tr>
                        <th className="px-3 py-2 font-medium">Module</th>
                        <th className="px-3 py-2 font-medium">Sem</th>
                        <th className="px-3 py-2 text-right font-medium">Grade</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-hairline">
                      {selectedTranscript.results.map((r, i) => (
                        <tr key={`${r.module_code}-${i}`}>
                          <td className="px-3 py-2">
                            <div className="font-mono font-medium text-ink-primary">
                              {r.module_code}
                            </div>
                            <div className="text-ink-muted">{r.module_name}</div>
                          </td>
                          <td className="px-3 py-2 font-mono text-ink-secondary tabular-nums">
                            S{r.semester}
                          </td>
                          <td className="px-3 py-2 text-right">
                            <Badge
                              tone={getGradeBadgeTone(r.effective_grade || r.grade)}
                              mono
                            >
                              {r.effective_grade || r.grade}
                            </Badge>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </aside>
        ) : null}
      </div>

      {/* Edit Student Dialog */}
      <ModalDialog
        open={Boolean(editing)}
        onClose={() => setEditing(null)}
        title="Edit student record"
        footer={
          <>
            <button
              type="button"
              onClick={() => setEditing(null)}
              className="h-9 rounded-[8px] border border-hairline-strong bg-base px-4 text-sm font-medium text-ink-secondary"
            >
              Cancel
            </button>
            <button
              type="submit"
              form="edit-student-form"
              className="h-9 rounded-[8px] bg-accent px-4 text-sm font-medium text-accent-ink hover:bg-accent-hover"
            >
              Save changes
            </button>
          </>
        }
      >
        <form id="edit-student-form" onSubmit={handleSaveEdit} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label
                htmlFor="edit-idx"
                className="block text-xs font-medium text-ink-secondary"
              >
                Index number
              </label>
              <input
                id="edit-idx"
                type="text"
                required
                value={editIndex}
                onChange={(e) => setEditIndex(e.target.value)}
                className="mt-1 h-9 w-full rounded-[8px] border border-hairline-strong bg-base px-3 font-mono text-sm text-ink-primary"
              />
            </div>
            <div>
              <label
                htmlFor="edit-batch"
                className="block text-xs font-medium text-ink-secondary"
              >
                Batch year
              </label>
              <input
                id="edit-batch"
                type="number"
                required
                value={editBatch}
                onChange={(e) => setEditBatch(e.target.value)}
                className="mt-1 h-9 w-full rounded-[8px] border border-hairline-strong bg-base px-3 font-mono text-sm text-ink-primary"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label
                htmlFor="edit-init"
                className="block text-xs font-medium text-ink-secondary"
              >
                Initials
              </label>
              <input
                id="edit-init"
                type="text"
                value={editInitials}
                onChange={(e) => setEditInitials(e.target.value)}
                className="mt-1 h-9 w-full rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary"
              />
            </div>
            <div>
              <label
                htmlFor="edit-deg"
                className="block text-xs font-medium text-ink-secondary"
              >
                Program
              </label>
              <select
                id="edit-deg"
                value={editDegree}
                onChange={(e) => setEditDegree(e.target.value as DegreeProgramCode)}
                className="mt-1 h-9 w-full rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary"
              >
                <option value="IS">IS</option>
                <option value="CIS">CIS</option>
              </select>
            </div>
          </div>

          <div>
            <label
              htmlFor="edit-name"
              className="block text-xs font-medium text-ink-secondary"
            >
              Full name
            </label>
            <input
              id="edit-name"
              type="text"
              value={editName}
              onChange={(e) => setEditName(e.target.value)}
              className="mt-1 h-9 w-full rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary"
            />
          </div>
        </form>
      </ModalDialog>

      {/* Delete Student Confirmation Dialog */}
      <ModalDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Remove student record"
        description={
          deleteTarget
            ? `Are you sure you want to remove ${deleteTarget.index_number} from the active enrollment registry?`
            : undefined
        }
        footer={
          <>
            <button
              type="button"
              onClick={() => setDeleteTarget(null)}
              className="h-9 rounded-[8px] border border-hairline-strong bg-base px-4 text-sm font-medium text-ink-secondary"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={handleConfirmDelete}
              className="h-9 rounded-[8px] bg-danger px-4 text-sm font-medium text-white"
            >
              Remove student
            </button>
          </>
        }
      >
        <p className="text-sm text-ink-secondary">
          This action removes the enrollment entry and associated unpublished links.
        </p>
      </ModalDialog>
    </AppShell>
  );
}
