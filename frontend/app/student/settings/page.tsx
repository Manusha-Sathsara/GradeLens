"use client";

import { useEffect, useState } from "react";
import { Save } from "lucide-react";
import { AppShell } from "@/components/ui/AppShell";
import { Badge } from "@/components/ui/Badge";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { useToast } from "@/components/ui/ToastProvider";
import { api } from "@/lib/api";
import { DEMO_PRIVACY_SETTINGS } from "@/lib/demo-data";
import { isDevAuthEnabled } from "@/lib/dev-session";
import type { StudentPrivacySettings } from "@/lib/types";

export default function StudentSettingsPage() {
  const toast = useToast();
  const [settings, setSettings] = useState<StudentPrivacySettings | null>(null);
  const [optIn, setOptIn] = useState(true);
  const [alias, setAlias] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let cancelled = false;
    api
      .getPrivacySettings()
      .then((res) => {
        if (cancelled) return;
        setSettings(res);
        setOptIn(res.leaderboard_opt_in);
        setAlias(res.anonymous_alias || "");
      })
      .catch(() => {
        if (!cancelled && isDevAuthEnabled()) {
          setSettings(DEMO_PRIVACY_SETTINGS);
          setOptIn(DEMO_PRIVACY_SETTINGS.leaderboard_opt_in);
          setAlias(DEMO_PRIVACY_SETTINGS.anonymous_alias || "");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await api.updatePrivacySettings({
        leaderboard_opt_in: optIn,
        anonymous_alias: alias.trim() || null,
      });
      setSettings(updated);
      toast.success("Privacy preferences updated.");
    } catch (err) {
      if (isDevAuthEnabled() && settings) {
        setSettings({
          ...settings,
          leaderboard_opt_in: optIn,
          anonymous_alias: alias.trim() || null,
        });
        toast.info("Preferences saved in local preview session.");
      } else {
        toast.error(
          err instanceof Error ? err.message : "Failed to save preferences."
        );
      }
    } finally {
      setSaving(false);
    }
  };

  const previewDisplayId = alias.trim() || settings?.index_number || "IS/2022/041";

  return (
    <AppShell
      portal="student"
      title="Privacy & Display Preferences"
      subtitle="Control cohort leaderboard visibility and ledger appearance"
    >
      {loading ? (
        <div className="rounded-[12px] border border-hairline bg-card p-12 text-center text-sm text-ink-muted">
          Loading preferences...
        </div>
      ) : (
        <div className="max-w-2xl space-y-6">
          <form
            onSubmit={handleSave}
            className="rounded-[12px] border border-hairline bg-card p-6 space-y-6"
          >
            <div>
              <h2 className="font-display text-xl font-medium text-ink-primary">
                Cohort leaderboard visibility
              </h2>
              <p className="mt-1 text-sm text-ink-secondary">
                Student full names and email addresses are never exposed on the public
                leaderboard. Choose whether to appear by index number, anonymous alias,
                or opt out entirely.
              </p>
            </div>

            <div className="flex items-start justify-between gap-4 rounded-[10px] border border-hairline bg-base p-4">
              <div>
                <label
                  htmlFor="leaderboard-opt-in"
                  className="text-sm font-medium text-ink-primary"
                >
                  Include my GPA in cohort rankings
                </label>
                <p className="mt-0.5 text-xs text-ink-muted">
                  When disabled, your rank remains visible only in your private
                  dashboard.
                </p>
              </div>
              <input
                id="leaderboard-opt-in"
                type="checkbox"
                checked={optIn}
                onChange={(e) => setOptIn(e.target.checked)}
                className="mt-1 h-4 w-4 rounded accent-accent"
              />
            </div>

            <div>
              <label
                htmlFor="anon-alias"
                className="block text-sm font-medium text-ink-secondary"
              >
                Optional anonymous alias
              </label>
              <input
                id="anon-alias"
                type="text"
                maxLength={32}
                disabled={!optIn}
                value={alias}
                onChange={(e) => setAlias(e.target.value)}
                placeholder="Leave blank to display index number"
                className="mt-1.5 h-10 w-full rounded-[8px] border border-hairline-strong bg-base px-3 font-mono text-sm text-ink-primary placeholder:text-ink-muted disabled:opacity-50 focus:border-accent focus:outline-none"
              />
              <p className="mt-1.5 text-xs text-ink-muted">
                Alphanumeric & hyphens only. Replaces your index number on the public
                leaderboard.
              </p>
            </div>

            <div className="rounded-[10px] border border-hairline bg-raised/50 p-4">
              <div className="text-xs text-ink-muted">Public leaderboard preview</div>
              <div className="mt-2 flex items-center justify-between text-sm">
                <div className="flex items-center gap-2">
                  <span className="font-mono font-medium text-ink-primary">
                    {optIn ? previewDisplayId : "Hidden from public table"}
                  </span>
                  {optIn && alias.trim() ? <Badge tone="neutral">Alias</Badge> : null}
                </div>
                <span className="font-mono text-xs text-ink-secondary">
                  {settings?.degree_program_code || "IS"} · Batch{" "}
                  {settings?.batch_year || 2022}
                </span>
              </div>
            </div>

            <div className="flex justify-end border-t border-hairline pt-4">
              <button
                type="submit"
                disabled={saving}
                className="inline-flex h-10 items-center gap-2 rounded-[8px] bg-accent px-5 text-sm font-medium text-accent-ink hover:bg-accent-hover disabled:opacity-50 transition-colors"
              >
                <Save className="h-4 w-4" strokeWidth={1.5} />
                <span>{saving ? "Saving..." : "Save privacy settings"}</span>
              </button>
            </div>
          </form>

          <section className="rounded-[12px] border border-hairline bg-card p-6 space-y-4">
            <div>
              <h2 className="font-display text-xl font-medium text-ink-primary">
                Interface theme
              </h2>
              <p className="mt-1 text-sm text-ink-secondary">
                Select Warm Parchment (Light), Archival Charcoal (Dark), or follow your
                operating system preference.
              </p>
            </div>
            <ThemeToggle variant="segmented" />
          </section>
        </div>
      )}
    </AppShell>
  );
}
