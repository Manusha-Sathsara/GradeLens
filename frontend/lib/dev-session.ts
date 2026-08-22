import type { SessionUser, UserRole } from "./types";

export const DEV_SESSION_COOKIE = "gl_dev_session";

export function isDevAuthEnabled(): boolean {
  return process.env.NEXT_PUBLIC_DEV_AUTH_MODE === "true";
}

export function parseDevSessionCookie(raw: string | undefined | null): SessionUser | null {
  if (!isDevAuthEnabled() || !raw) return null;
  try {
    const decoded = decodeURIComponent(raw);
    const parsed = JSON.parse(decoded) as Partial<SessionUser>;
    if (!parsed || !parsed.role) return null;
    return {
      id: parsed.id || "dev-user",
      email: parsed.email,
      username: parsed.username,
      role: parsed.role,
      index_number: parsed.index_number ?? null,
      full_name: parsed.full_name ?? null,
      degree_program_code: parsed.degree_program_code ?? "IS",
      batch_year: parsed.batch_year ?? 2022,
      is_dev: true,
    };
  } catch {
    return null;
  }
}

export function getClientDevSession(): SessionUser | null {
  if (typeof document === "undefined" || !isDevAuthEnabled()) return null;
  const match = document.cookie
    .split("; ")
    .find((row) => row.startsWith(`${DEV_SESSION_COOKIE}=`));
  if (!match) return null;
  return parseDevSessionCookie(match.slice(DEV_SESSION_COOKIE.length + 1));
}

export function setClientDevSession(role: UserRole): SessionUser | null {
  if (typeof document === "undefined" || !isDevAuthEnabled()) return null;
  const user: SessionUser =
    role === "admin" || role === "super_admin"
      ? {
          id: "dev-admin-01",
          email: "registrar@foc.sab.ac.lk",
          username: "foc_registrar",
          role: "admin",
          full_name: "FOC Examination Registrar (Dev)",
          is_dev: true,
        }
        : {
          id: "dev-student-01",
          email: "22fis0478@ms.sab.ac.lk",
          username: "22FIS0478",
          role: "student",
          index_number: "22FIS0478",
          full_name: "MANUSHA SATHSARA JAYASINGHE",
          degree_program_code: "IS",
          batch_year: 2022,
          is_dev: true,
        };

  const value = encodeURIComponent(JSON.stringify(user));
  document.cookie = `${DEV_SESSION_COOKIE}=${value}; Path=/; SameSite=Lax; Max-Age=86400`;
  return user;
}

export function clearClientDevSession(): void {
  if (typeof document === "undefined") return;
  document.cookie = `${DEV_SESSION_COOKIE}=; Path=/; SameSite=Lax; Max-Age=0`;
}
