"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowLeft, KeyRound, Mail, ShieldAlert, UserCheck } from "lucide-react";
import { BrandMark } from "@/components/ui/BrandMark";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { useToast } from "@/components/ui/ToastProvider";
import { api } from "@/lib/api";
import { isDevAuthEnabled, setClientDevSession } from "@/lib/dev-session";
import { createClient, isSupabaseConfigured } from "@/lib/supabase/client";
import { cn } from "@/lib/utils";

function LoginFormContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const toast = useToast();

  const nextPath = searchParams.get("next");
  const authError = searchParams.get("error");

  const [tab, setTab] = useState<"student" | "admin">("student");
  const [magicEmail, setMagicEmail] = useState("");
  const [magicSent, setMagicSent] = useState(false);

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState(authError || "");

  const supabaseReady = isSupabaseConfigured();
  const devAuthMode = isDevAuthEnabled();

  const handleGoogleOAuth = async () => {
    setErrorMessage("");
    if (!supabaseReady) {
      setErrorMessage(
        "Supabase Auth is not configured in this environment. Use local development access below or contact the registrar."
      );
      return;
    }

    const supabase = createClient();
    if (!supabase) return;

    setLoading(true);
    try {
      const origin = window.location.origin;
      const { error } = await supabase.auth.signInWithOAuth({
        provider: "google",
        options: {
          redirectTo: `${origin}/auth/callback`,
          queryParams: {
            hd: "ms.sab.ac.lk",
            prompt: "select_account",
          },
        },
      });
      if (error) throw error;
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to initiate Google sign-in."
      );
      setLoading(false);
    }
  };

  const handleMagicLink = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage("");

    const trimmed = magicEmail.trim().toLowerCase();
    const allowedDomains = (
      process.env.NEXT_PUBLIC_ALLOWED_STUDENT_DOMAINS ||
      "ms.sab.ac.lk,std.foc.sab.ac.lk"
    )
      .split(",")
      .map((d) => d.trim());

    const domain = trimmed.split("@")[1];
    if (!domain || !allowedDomains.includes(domain)) {
      setErrorMessage(
        `Please enter your university email (${allowedDomains.map((d) => `@${d}`).join(" or ")}).`
      );
      return;
    }

    if (!supabaseReady) {
      setErrorMessage(
        "Supabase Auth is not configured in this environment. Use local development access below."
      );
      return;
    }

    const supabase = createClient();
    if (!supabase) return;

    setLoading(true);
    try {
      const { error } = await supabase.auth.signInWithOtp({
        email: trimmed,
        options: {
          emailRedirectTo: `${window.location.origin}/auth/callback`,
        },
      });
      if (error) throw error;
      setMagicSent(true);
      toast.success("Sign-in link dispatched to your university inbox.");
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Could not send magic link."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleAdminSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage("");
    setLoading(true);

    try {
      if (supabaseReady && username.includes("@")) {
        const supabase = createClient();
        if (supabase) {
          const { error } = await supabase.auth.signInWithPassword({
            email: username.trim(),
            password,
          });
          if (error) throw error;
          toast.success("Administrator session verified.");
          router.push(nextPath?.startsWith("/admin") ? nextPath : "/admin/dashboard");
          router.refresh();
          return;
        }
      }

      const res = await api.loginCredentials(username.trim(), password);
      toast.success("Session authenticated.");
      if (res.role === "admin" || res.role === "super_admin") {
        router.push(nextPath?.startsWith("/admin") ? nextPath : "/admin/dashboard");
      } else {
        router.push("/student/dashboard");
      }
      router.refresh();
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Invalid administrator credentials."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleDevQuickLogin = (role: "student" | "admin") => {
    setClientDevSession(role);
    toast.info(
      role === "admin"
        ? "Signed in with local dev administrator cookie."
        : "Signed in with local dev student cookie (IS/2022/041)."
    );
    const target =
      role === "admin"
        ? nextPath?.startsWith("/admin")
          ? nextPath
          : "/admin/dashboard"
        : nextPath?.startsWith("/student")
          ? nextPath
          : "/student/dashboard";
    router.push(target);
    router.refresh();
  };

  return (
    <div className="min-h-screen bg-base text-ink-primary flex flex-col">
      <header className="flex h-16 items-center justify-between px-4 sm:px-8">
        <Link
          href="/"
          className="inline-flex items-center gap-2 text-sm text-ink-secondary hover:text-ink-primary transition-colors"
        >
          <ArrowLeft className="h-4 w-4" strokeWidth={1.5} />
          <span>Back to ledger</span>
        </Link>
        <ThemeToggle variant="compact" />
      </header>

      <main className="flex flex-1 items-center justify-center px-4 py-8">
        <div className="w-full max-w-[440px] space-y-6">
          <div className="flex flex-col items-center text-center">
            <BrandMark size={34} />
            <h1 className="mt-4 font-display text-3xl font-normal text-ink-primary">
              Sign in to GradeLens
            </h1>
            <p className="mt-1.5 text-sm text-ink-secondary">
              Sabaragamuwa University Faculty of Computing
            </p>
          </div>

          <div className="rounded-[16px] border border-hairline-strong bg-card p-6 sm:p-7">
            {/* Segmented Mode Selector */}
            <div
              role="tablist"
              aria-label="Account role"
              className="grid grid-cols-2 gap-1 rounded-[10px] border border-hairline bg-raised p-1"
            >
              <button
                type="button"
                role="tab"
                aria-selected={tab === "student"}
                onClick={() => {
                  setTab("student");
                  setErrorMessage("");
                }}
                className={cn(
                  "h-9 rounded-[8px] text-sm font-medium transition-colors",
                  tab === "student"
                    ? "border border-hairline-strong bg-card text-ink-primary"
                    : "text-ink-secondary hover:text-ink-primary"
                )}
              >
                Student SSO
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={tab === "admin"}
                onClick={() => {
                  setTab("admin");
                  setErrorMessage("");
                }}
                className={cn(
                  "h-9 rounded-[8px] text-sm font-medium transition-colors",
                  tab === "admin"
                    ? "border border-hairline-strong bg-card text-ink-primary"
                    : "text-ink-secondary hover:text-ink-primary"
                )}
              >
                Administrator
              </button>
            </div>

            {errorMessage ? (
              <div
                role="alert"
                className="mt-5 flex items-start gap-2.5 rounded-[10px] border border-danger/35 bg-danger/10 px-3.5 py-2.5 text-sm text-danger"
              >
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.5} />
                <span>{errorMessage}</span>
              </div>
            ) : null}

            {tab === "student" ? (
              <div className="mt-6 space-y-5">
                <button
                  type="button"
                  disabled={loading}
                  onClick={handleGoogleOAuth}
                  className="flex h-10 w-full items-center justify-center gap-2.5 rounded-[8px] bg-accent px-4 text-sm font-medium text-accent-ink hover:bg-accent-hover disabled:opacity-50 transition-colors"
                >
                  <UserCheck className="h-4 w-4" strokeWidth={1.5} />
                  <span>Continue with University Google (@ms.sab.ac.lk)</span>
                </button>

                <div className="relative flex items-center py-1">
                  <div className="flex-grow border-t border-hairline" />
                  <span className="mx-3 shrink text-xs text-ink-muted">
                    or email magic link
                  </span>
                  <div className="flex-grow border-t border-hairline" />
                </div>

                {magicSent ? (
                  <div className="rounded-[10px] border border-success/35 bg-success/10 p-4 text-sm text-success">
                    Check your university inbox for the one-time sign-in link. You may
                    close this tab after opening the link.
                  </div>
                ) : (
                  <form onSubmit={handleMagicLink} className="space-y-3">
                    <div>
                      <label
                        htmlFor="magic-email"
                        className="block text-sm font-medium text-ink-secondary"
                      >
                        University email
                      </label>
                      <div className="relative mt-1.5">
                        <Mail
                          className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                          strokeWidth={1.5}
                        />
                        <input
                          id="magic-email"
                          type="email"
                          required
                          autoComplete="email"
                          value={magicEmail}
                          onChange={(e) => setMagicEmail(e.target.value)}
                          placeholder="index@ms.sab.ac.lk"
                          className="h-10 w-full rounded-[8px] border border-hairline-strong bg-base pl-9 pr-3 text-sm text-ink-primary placeholder:text-ink-muted focus:border-accent focus:outline-none"
                        />
                      </div>
                    </div>
                    <button
                      type="submit"
                      disabled={loading}
                      className="h-10 w-full rounded-[8px] border border-hairline-strong bg-card text-sm font-medium text-ink-primary hover:bg-raised disabled:opacity-50 transition-colors"
                    >
                      {loading ? "Sending link..." : "Send sign-in link"}
                    </button>
                  </form>
                )}

                <p className="text-center text-xs text-ink-muted">
                  Index not linked yet?{" "}
                  <Link
                    href="/claim"
                    className="font-medium text-accent hover:underline"
                  >
                    Submit an identity claim
                  </Link>
                </p>
              </div>
            ) : (
              <form onSubmit={handleAdminSubmit} className="mt-6 space-y-4">
                <div>
                  <label
                    htmlFor="admin-username"
                    className="block text-sm font-medium text-ink-secondary"
                  >
                    Registrar username or email
                  </label>
                  <input
                    id="admin-username"
                    type="text"
                    required
                    autoComplete="username"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    placeholder="registrar@foc.sab.ac.lk"
                    className="mt-1.5 h-10 w-full rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary placeholder:text-ink-muted focus:border-accent focus:outline-none"
                  />
                </div>

                <div>
                  <label
                    htmlFor="admin-password"
                    className="block text-sm font-medium text-ink-secondary"
                  >
                    Password
                  </label>
                  <input
                    id="admin-password"
                    type="password"
                    required
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter registrar password"
                    className="mt-1.5 h-10 w-full rounded-[8px] border border-hairline-strong bg-base px-3 text-sm text-ink-primary placeholder:text-ink-muted focus:border-accent focus:outline-none"
                  />
                </div>

                <button
                  type="submit"
                  disabled={loading}
                  className="flex h-10 w-full items-center justify-center gap-2 rounded-[8px] bg-accent px-4 text-sm font-medium text-accent-ink hover:bg-accent-hover disabled:opacity-50 transition-colors"
                >
                  <KeyRound className="h-4 w-4" strokeWidth={1.5} />
                  <span>{loading ? "Verifying..." : "Sign in as administrator"}</span>
                </button>
              </form>
            )}
          </div>

          {devAuthMode ? (
            <div className="rounded-[12px] border border-hairline-strong bg-raised/70 p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-ink-primary">
                  Local development quick access
                </span>
                <span className="font-mono text-[11px] text-ink-muted">
                  DEV_AUTH_MODE=true
                </span>
              </div>
              <p className="mt-1 text-xs text-ink-secondary">
                Sets a local dev session cookie for UI verification without external
                OAuth. Disabled in production builds.
              </p>
              <div className="mt-3 grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={() => handleDevQuickLogin("student")}
                  className="h-9 rounded-[8px] border border-hairline-strong bg-card px-3 text-xs font-medium text-ink-primary hover:bg-base transition-colors"
                >
                  Student session (IS/2022/041)
                </button>
                <button
                  type="button"
                  onClick={() => handleDevQuickLogin("admin")}
                  className="h-9 rounded-[8px] border border-hairline-strong bg-card px-3 text-xs font-medium text-ink-primary hover:bg-base transition-colors"
                >
                  Admin session (Registrar)
                </button>
              </div>
            </div>
          ) : null}
        </div>
      </main>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-base flex items-center justify-center text-sm text-ink-muted">
          Loading sign-in portal...
        </div>
      }
    >
      <LoginFormContent />
    </Suspense>
  );
}
