"use client";

import { useEffect, useMemo, useState } from "react";
import { Edit3, Plus, Trash2 } from "lucide-react";
import { AppShell } from "@/components/ui/AppShell";
import { Badge } from "@/components/ui/Badge";
import { DataTable, type TableColumn } from "@/components/ui/DataTable";
import { ModalDialog } from "@/components/ui/ModalDialog";
import { useToast } from "@/components/ui/ToastProvider";
import { api, ApiError } from "@/lib/api";
import { DEMO_MODULES } from "@/lib/demo-data";
import { isDevAuthEnabled } from "@/lib/dev-session";
import type { DegreeProgramCode, ModuleItem } from "@/lib/types";
import { cn, formatCredits } from "@/lib/utils";

export default function AdminModulesPage() {
  const toast = useToast();
  const [modules, setModules] = useState<ModuleItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [semesterFilter, setSemesterFilter] = useState<number | "ALL">("ALL");

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<ModuleItem | null>(null);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [credits, setCredits] = useState("3");
  const [semester, setSemester] = useState("1");
  const [degree, setDegree] = useState<DegreeProgramCode | "ALL">("IS");
  const [isCompulsory, setIsCompulsory] = useState(true);
  const [isNonGpa, setIsNonGpa] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState<ModuleItem | null>(null);
  const [forceRequired, setForceRequired] = useState(false);

  const loadModules = () => {
    setLoading(true);
    api
      .getModules()
      .then((res) => setModules(res))
      .catch(() => {
        if (isDevAuthEnabled()) setModules(DEMO_MODULES);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadModules();
  }, []);

  const filtered = useMemo(() => {
    return modules
      .filter((m) =>
        semesterFilter === "ALL" ? true : m.semester === semesterFilter
      )
      .sort((a, b) => a.semester - b.semester || a.code.localeCompare(b.code));
  }, [modules, semesterFilter]);

  const openCreate = () => {
    setEditing(null);
    setCode("");
    setName("");
    setCredits("3");
    setSemester(semesterFilter === "ALL" ? "1" : String(semesterFilter));
    setDegree("IS");
    setIsCompulsory(true);
    setIsNonGpa(false);
    setFormOpen(true);
  };

  const openEdit = (mod: ModuleItem) => {
    setEditing(mod);
    setCode(mod.code);
    setName(mod.name);
    setCredits(String(mod.credits));
    setSemester(String(mod.semester));
    setDegree(mod.degree_program_code || "IS");
    setIsCompulsory(mod.is_compulsory ?? true);
    setIsNonGpa(mod.is_non_gpa ?? false);
    setFormOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload = {
      code: code.trim().toUpperCase(),
      name: name.trim(),
      credits: parseFloat(credits) || 3,
      semester: parseInt(semester, 10) || 1,
      year: Math.ceil((parseInt(semester, 10) || 1) / 2),
      degree_program_code: degree,
      is_compulsory: isCompulsory,
      is_non_gpa: isNonGpa,
    };

    try {
      if (editing) {
        const updated = await api.updateModule(editing.id, payload);
        setModules((prev) =>
          prev.map((m) => (m.id === editing.id ? updated : m))
        );
        toast.success(`Updated module ${updated.code}.`);
      } else {
        const created = await api.createModule(payload);
        setModules((prev) => [...prev, created]);
        toast.success(`Created module ${created.code}.`);
      }
      setFormOpen(false);
    } catch (err) {
      if (isDevAuthEnabled()) {
        if (editing) {
          setModules((prev) =>
            prev.map((m) => (m.id === editing.id ? { ...m, ...payload } : m))
          );
        } else {
          setModules((prev) => [
            ...prev,
            { id: Date.now(), ...payload, total_students: 0 },
          ]);
        }
        setFormOpen(false);
        toast.info("Curriculum updated in local preview mode.");
      } else {
        toast.error(err instanceof Error ? err.message : "Failed to save module.");
      }
    }
  };

  const handleDelete = async (force = false) => {
    if (!deleteTarget) return;
    try {
      await api.deleteModule(deleteTarget.id, force);
      setModules((prev) => prev.filter((m) => m.id !== deleteTarget.id));
      toast.success(`Deleted module ${deleteTarget.code}.`);
      setDeleteTarget(null);
      setForceRequired(false);
    } catch (err) {
      if (err instanceof ApiError && err.status === 400 && !force) {
        setForceRequired(true);
        return;
      }
      if (isDevAuthEnabled()) {
        setModules((prev) => prev.filter((m) => m.id !== deleteTarget.id));
        setDeleteTarget(null);
        setForceRequired(false);
        toast.info("Deleted module in local preview mode.");
      } else {
        toast.error(err instanceof Error ? err.message : "Delete failed.");
      }
    }
  };

  const columns: TableColumn<ModuleItem>[] = [
    {
      key: "sem",
      header: "Sem",
      render: (r) => (
        <span className="font-mono text-xs text-ink-secondary tabular-nums">
          S{r.semester}
        </span>
      ),
    },
    {
      key: "code",
      header: "Module Code",
      render: (r) => (
        <div className="flex items-center gap-2">
          <span className="font-mono text-sm font-medium text-ink-primary">
            {r.code}
          </span>
          {r.is_non_gpa ? <Badge tone="neutral">Non-GPA</Badge> : null}
          {r.is_compulsory === false ? <Badge tone="info">Elective</Badge> : null}
        </div>
      ),
    },
    {
      key: "name",
      header: "Module Title",
      render: (r) => <span className="text-sm text-ink-primary">{r.name}</span>,
    },
    {
      key: "program",
      header: "Program",
      render: (r) => (
        <Badge tone={r.degree_program_code === "CIS" ? "info" : "crimson"} mono>
          {r.degree_program_code || "IS"}
        </Badge>
      ),
    },
    {
      key: "credits",
      header: "Credits",
      align: "right",
      render: (r) => (
        <span className="font-mono text-sm text-ink-primary tabular-nums">
          {formatCredits(r.credits)}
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
            onClick={() => openEdit(r)}
            className="inline-flex h-7 w-7 items-center justify-center rounded-[6px] text-ink-secondary hover:bg-raised hover:text-ink-primary"
            aria-label={`Edit ${r.code}`}
          >
            <Edit3 className="h-3.5 w-3.5" strokeWidth={1.5} />
          </button>
          <button
            type="button"
            onClick={() => {
              setDeleteTarget(r);
              setForceRequired(false);
            }}
            className="inline-flex h-7 w-7 items-center justify-center rounded-[6px] text-ink-secondary hover:bg-raised hover:text-danger"
            aria-label={`Delete ${r.code}`}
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
      title="8-Semester Curriculum Explorer"
      subtitle="Manage BScHons Information Systems & CIS module credits and Non-GPA exclusions"
      actions={
        <button
          type="button"
          onClick={openCreate}
          className="inline-flex h-8 items-center gap-1.5 rounded-[8px] bg-accent px-3 text-xs font-medium text-accent-ink hover:bg-accent-hover transition-colors"
        >
          <Plus className="h-3.5 w-3.5" strokeWidth={1.5} />
          <span>Add module</span>
        </button>
      }
    >
      {/* Semester Filter Ribbon */}
      <div className="flex flex-wrap items-center gap-1.5 rounded-[12px] border border-hairline bg-card p-2">
        <button
          type="button"
          onClick={() => setSemesterFilter("ALL")}
          className={cn(
            "h-8 rounded-[8px] px-3 text-xs font-medium transition-colors",
            semesterFilter === "ALL"
              ? "bg-accent text-accent-ink"
              : "text-ink-secondary hover:bg-raised hover:text-ink-primary"
          )}
        >
          All semesters ({modules.length})
        </button>
        {[1, 2, 3, 4, 5, 6, 7, 8].map((sem) => (
          <button
            key={sem}
            type="button"
            onClick={() => setSemesterFilter(sem)}
            className={cn(
              "h-8 rounded-[8px] px-3 font-mono text-xs font-medium transition-colors tabular-nums",
              semesterFilter === sem
                ? "bg-accent text-accent-ink"
                : "text-ink-secondary hover:bg-raised hover:text-ink-primary"
            )}
          >
            Sem {sem}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="rounded-[12px] border border-hairline bg-card p-10 text-center text-sm text-ink-muted">
          Loading curriculum catalog...
        </div>
      ) : (
        <DataTable
          columns={columns}
          data={filtered}
          rowKey={(m) => m.id}
          caption="8-Semester Curriculum Modules"
          emptyMessage="No modules defined for the selected semester."
        />
      )}

      {/* Create / Edit Module Dialog */}
      <ModalDialog
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editing ? `Edit module ${editing.code}` : "Create curriculum module"}
        footer={
          <>
            <button
              type="button"
              onClick={() => setFormOpen(false)}
              className="h-9 rounded-[8px] border border-hairline-strong bg-base px-4 text-sm font-medium text-ink-secondary"
            >
              Cancel
            </button>
            <button
              type="submit"
              form="module-crud-form"
              className="h-9 rounded-[8px] bg-accent px-4 text-sm font-medium text-accent-ink hover:bg-accent-hover"
            >
              {editing ? "Save changes" : "Create module"}
            </button>
          </>
        }
      >
        <form id="module-crud-form" onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label
                htmlFor="mod-code"
                className="block text-xs font-medium text-ink-secondary"
              >
                Module code
              </label>
              <input
                id="mod-code"
                type="text"
                required
                value={code}
                onChange={(e) => setCode(e.target.value)}
                placeholder="IS2101"
                className="mt-1 h-9 w-full rounded-[8px] border border-hairline-strong bg-base px-3 font-mono text-sm text-ink-primary"
              />
            </div>
            <div>
              <label
                htmlFor="mod-credits"
                className="block text-xs font-medium text-ink-secondary"
              >
                Credits
              </label>
              <input
                id="mod-credits"
                type="number"
                step="0.5"
                min="0.5"
                required
                value={credits}
                onChange={(e) => setCredits(e.target.value)}
                className="mt-1 h-9 w-full rounded-[8px] border border-hairline-strong bg-base px-3 font-mono text-sm text-ink-primary"
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="mod-name"
              className="block text-xs font-medium text-ink-secondary"
            >
              Module title
            </label>
            <input
              id="mod-name"
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Database Management Systems"
              className="mt-1 h-9 w-full rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label
                htmlFor="mod-sem"
                className="block text-xs font-medium text-ink-secondary"
              >
                Semester
              </label>
              <select
                id="mod-sem"
                value={semester}
                onChange={(e) => setSemester(e.target.value)}
                className="mt-1 h-9 w-full rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary"
              >
                {[1, 2, 3, 4, 5, 6, 7, 8].map((s) => (
                  <option key={s} value={s}>
                    Semester {s}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label
                htmlFor="mod-deg"
                className="block text-xs font-medium text-ink-secondary"
              >
                Degree scope
              </label>
              <select
                id="mod-deg"
                value={degree}
                onChange={(e) =>
                  setDegree(e.target.value as DegreeProgramCode | "ALL")
                }
                className="mt-1 h-9 w-full rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary"
              >
                <option value="IS">IS only</option>
                <option value="CIS">CIS only</option>
                <option value="ALL">Shared (IS & CIS)</option>
              </select>
            </div>
          </div>

          <div className="flex flex-wrap gap-6 pt-1">
            <label className="inline-flex items-center gap-2 text-sm text-ink-secondary">
              <input
                type="checkbox"
                checked={isCompulsory}
                onChange={(e) => setIsCompulsory(e.target.checked)}
                className="h-4 w-4 rounded accent-accent"
              />
              <span>Compulsory unit</span>
            </label>
            <label className="inline-flex items-center gap-2 text-sm text-ink-secondary">
              <input
                type="checkbox"
                checked={isNonGpa}
                onChange={(e) => setIsNonGpa(e.target.checked)}
                className="h-4 w-4 rounded accent-accent"
              />
              <span>Non-GPA (excluded from GPA)</span>
            </label>
          </div>
        </form>
      </ModalDialog>

      {/* Delete Module Confirmation Dialog */}
      <ModalDialog
        open={Boolean(deleteTarget)}
        onClose={() => {
          setDeleteTarget(null);
          setForceRequired(false);
        }}
        title={
          forceRequired
            ? `Force delete ${deleteTarget?.code} and all results`
            : `Delete module ${deleteTarget?.code}`
        }
        footer={
          <>
            <button
              type="button"
              onClick={() => {
                setDeleteTarget(null);
                setForceRequired(false);
              }}
              className="h-9 rounded-[8px] border border-hairline-strong bg-base px-4 text-sm font-medium text-ink-secondary"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={() => handleDelete(forceRequired)}
              className="h-9 rounded-[8px] bg-danger px-4 text-sm font-medium text-white"
            >
              {forceRequired ? "Force delete module & results" : "Delete module"}
            </button>
          </>
        }
      >
        <p className="text-sm text-ink-secondary">
          {forceRequired
            ? "This module already has published student results linked to it. Confirming force deletion permanently removes the module and all associated student grade records."
            : `Confirm deletion of ${deleteTarget?.code} (${deleteTarget?.name}) from the curriculum catalog.`}
        </p>
      </ModalDialog>
    </AppShell>
  );
}
