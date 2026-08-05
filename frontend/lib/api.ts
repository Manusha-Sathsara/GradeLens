import { createClient, isSupabaseConfigured } from "./supabase/client";
import {
  clearClientDevSession,
  getClientDevSession,
  isDevAuthEnabled,
} from "./dev-session";
import type {
  AdvisorResponse,
  AnalyticsSummary,
  AuditLogEntry,
  DegreeProgramCode,
  EnrollmentUploadResponse,
  IdentityClaimItem,
  LeaderboardResponse,
  ModuleItem,
  OCRBatchDetail,
  OCRBatchSummary,
  OCRProvider,
  OCRStagedRow,
  SessionUser,
  StudentDashboardData,
  StudentListItem,
  StudentPrivacySettings,
  StudentTranscriptDetail,
  WhatIfModuleInput,
  WhatIfResponse,
} from "./types";

const BASE_URL =
  process.env.NEXT_PUBLIC_BACKEND_URL?.replace(/\/$/, "") ||
  "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

class GradeLensApiClient {
  private async getAuthHeaders(): Promise<Record<string, string>> {
    const headers: Record<string, string> = {};

    if (isSupabaseConfigured()) {
      const supabase = createClient();
      if (supabase) {
        const {
          data: { session },
        } = await supabase.auth.getSession();
        if (session?.access_token) {
          headers["Authorization"] = `Bearer ${session.access_token}`;
        }
      }
    }

    if (!headers["Authorization"] && isDevAuthEnabled()) {
      const devSession = getClientDevSession();
      if (devSession) {
        headers["X-Dev-Role"] = devSession.role;
        if (devSession.index_number) {
          headers["X-Dev-Index"] = devSession.index_number;
        }
      }
    }

    return headers;
  }

  private async request<T>(
    path: string,
    options: RequestInit = {}
  ): Promise<T> {
    const authHeaders = await this.getAuthHeaders();
    const isFormData =
      typeof FormData !== "undefined" && options.body instanceof FormData;

    const headers: Record<string, string> = {
      ...(isFormData ? {} : { "Content-Type": "application/json" }),
      ...authHeaders,
      ...(options.headers as Record<string, string> | undefined),
    };

    const res = await fetch(`${BASE_URL}${path}`, {
      ...options,
      credentials: "include",
      headers,
    });

    if (!res.ok) {
      let detail = `Request failed (${res.status})`;
      try {
        const payload = await res.json();
        detail = payload.detail || payload.message || detail;
      } catch {
        // Ignore parse failure
      }
      throw new ApiError(detail, res.status);
    }

    if (res.status === 204) {
      return undefined as T;
    }

    return res.json() as Promise<T>;
  }

  // ---- Authentication & Claims ----

  async loginCredentials(
    username: string,
    password: string
  ): Promise<{ role: string; user?: SessionUser }> {
    return this.request("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
  }

  async logout(): Promise<void> {
    clearClientDevSession();
    if (isSupabaseConfigured()) {
      const supabase = createClient();
      if (supabase) {
        await supabase.auth.signOut();
      }
    }
    try {
      await this.request("/api/v1/auth/logout", { method: "POST" });
    } catch {
      // Backend logout optional in stateless JWT mode
    }
  }

  async getMe(): Promise<SessionUser> {
    return this.request("/api/v1/auth/me");
  }

  async submitClaim(payload: {
    index_number: string;
    full_name: string;
    degree_program_code: DegreeProgramCode;
    batch_year: number;
    institutional_email: string;
    note?: string;
  }): Promise<{ status: string; message: string }> {
    return this.request("/api/v1/auth/claim", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  // ---- Public Leaderboard ----

  async getLeaderboard(params?: {
    batch_year?: number;
    degree_program_code?: DegreeProgramCode;
    sort_by?: "weighted_fgpa" | "cgpa";
    limit?: number;
  }): Promise<LeaderboardResponse> {
    const query = new URLSearchParams();
    if (params?.batch_year) query.set("batch_year", String(params.batch_year));
    if (params?.degree_program_code) {
      query.set("degree_program_code", params.degree_program_code);
    }
    if (params?.sort_by) query.set("sort_by", params.sort_by);
    if (params?.limit) query.set("limit", String(params.limit));
    const qs = query.toString();
    return this.request(`/api/v1/leaderboard/${qs ? `?${qs}` : ""}`);
  }

  // ---- Student Portal ----

  async getMyDashboard(): Promise<StudentDashboardData> {
    return this.request("/api/v1/student/dashboard");
  }

  async getMyTranscript(): Promise<StudentTranscriptDetail> {
    return this.request("/api/v1/student/transcript");
  }

  async simulateWhatIf(
    projections: WhatIfModuleInput[]
  ): Promise<WhatIfResponse> {
    return this.request("/api/v1/student/simulator", {
      method: "POST",
      body: JSON.stringify({ projections }),
    });
  }

  async askAdvisor(
    question: string,
    history?: Array<{ role: "user" | "assistant"; content: string }>
  ): Promise<AdvisorResponse> {
    return this.request("/api/v1/student/advisor", {
      method: "POST",
      body: JSON.stringify({ question, history }),
    });
  }

  async getPrivacySettings(): Promise<StudentPrivacySettings> {
    return this.request("/api/v1/student/settings");
  }

  async updatePrivacySettings(payload: {
    leaderboard_opt_in: boolean;
    anonymous_alias: string | null;
  }): Promise<StudentPrivacySettings> {
    return this.request("/api/v1/student/settings", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  }

  // ---- Admin OCR Ingestion & Verification ----

  async uploadResultsPdf(
    file: File,
    options: {
      provider: OCRProvider;
      semester?: number;
      module_code?: string;
    }
  ): Promise<OCRBatchSummary> {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("provider", options.provider);
    if (options.semester) formData.append("semester", String(options.semester));
    if (options.module_code) formData.append("module_code", options.module_code);

    return this.request("/api/v1/admin/ocr/upload", {
      method: "POST",
      body: formData,
    });
  }

  async getOCRBatches(): Promise<OCRBatchSummary[]> {
    return this.request("/api/v1/admin/ocr/batches");
  }

  async getOCRBatchDetail(batchId: number | string): Promise<OCRBatchDetail> {
    return this.request(`/api/v1/admin/ocr/batches/${batchId}`);
  }

  async updateOCRStagedRow(
    batchId: number | string,
    rowId: number,
    patch: Partial<Pick<OCRStagedRow, "index_number" | "module_code" | "verified_grade" | "attempt_number" | "is_valid">>
  ): Promise<OCRStagedRow> {
    return this.request(`/api/v1/admin/ocr/batches/${batchId}/rows/${rowId}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    });
  }

  async publishOCRBatch(
    batchId: number | string
  ): Promise<{ published_count: number; batch_id: number }> {
    return this.request(`/api/v1/admin/ocr/batches/${batchId}/publish`, {
      method: "POST",
    });
  }

  async deleteOCRBatch(batchId: number | string): Promise<void> {
    return this.request(`/api/v1/admin/ocr/batches/${batchId}`, {
      method: "DELETE",
    });
  }

  // ---- Admin Enrollment & Claims ----

  async uploadEnrollment(file: File): Promise<EnrollmentUploadResponse> {
    const formData = new FormData();
    formData.append("file", file);
    return this.request("/api/v1/admin/enrollment/upload", {
      method: "POST",
      body: formData,
    });
  }

  async getIdentityClaims(): Promise<IdentityClaimItem[]> {
    return this.request("/api/v1/admin/claims");
  }

  async approveClaim(claimId: number): Promise<{ status: string }> {
    return this.request(`/api/v1/admin/claims/${claimId}/approve`, {
      method: "POST",
    });
  }

  async rejectClaim(
    claimId: number,
    reason: string
  ): Promise<{ status: string }> {
    return this.request(`/api/v1/admin/claims/${claimId}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  }

  // ---- Admin Students ----

  async getStudents(params?: {
    batch_year?: number;
    degree_program_code?: DegreeProgramCode;
    search?: string;
    sort_by?: "index" | "name" | "gpa";
    order?: "asc" | "desc";
  }): Promise<StudentListItem[]> {
    const query = new URLSearchParams();
    if (params?.batch_year) query.set("batch_year", String(params.batch_year));
    if (params?.degree_program_code) {
      query.set("degree_program_code", params.degree_program_code);
    }
    if (params?.search) query.set("search", params.search);
    if (params?.sort_by) query.set("sort_by", params.sort_by);
    if (params?.order) query.set("order", params.order);
    const qs = query.toString();
    return this.request(`/api/v1/admin/students/${qs ? `?${qs}` : ""}`);
  }

  async getStudentTranscript(
    indexNumber: string
  ): Promise<StudentTranscriptDetail> {
    return this.request(
      `/api/v1/admin/students/${encodeURIComponent(indexNumber)}/transcript`
    );
  }

  async updateStudent(
    id: number,
    payload: {
      index_number: string;
      initials?: string | null;
      full_name?: string | null;
      degree_program_code: DegreeProgramCode;
      batch_year: number;
      is_enrolled: boolean;
    }
  ): Promise<StudentListItem> {
    return this.request(`/api/v1/admin/students/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  }

  async deleteStudent(id: number): Promise<void> {
    return this.request(`/api/v1/admin/students/${id}`, {
      method: "DELETE",
    });
  }

  // ---- Admin Modules ----

  async getModules(params?: {
    semester?: number;
    degree_program_code?: DegreeProgramCode;
  }): Promise<ModuleItem[]> {
    const query = new URLSearchParams();
    if (params?.semester) query.set("semester", String(params.semester));
    if (params?.degree_program_code) {
      query.set("degree_program_code", params.degree_program_code);
    }
    const qs = query.toString();
    return this.request(`/api/v1/admin/modules/${qs ? `?${qs}` : ""}`);
  }

  async createModule(payload: Omit<ModuleItem, "id" | "total_students">): Promise<ModuleItem> {
    return this.request("/api/v1/admin/modules/", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async updateModule(
    id: number,
    payload: Omit<ModuleItem, "id" | "total_students">
  ): Promise<ModuleItem> {
    return this.request(`/api/v1/admin/modules/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  }

  async deleteModule(id: number, force = false): Promise<void> {
    return this.request(
      `/api/v1/admin/modules/${id}${force ? "?force=true" : ""}`,
      { method: "DELETE" }
    );
  }

  // ---- Admin Analytics & Audit Logs ----

  async getAnalytics(batchYear?: number): Promise<AnalyticsSummary> {
    const qs = batchYear ? `?batch_year=${batchYear}` : "";
    return this.request(`/api/v1/admin/analytics/${qs}`);
  }

  async getAuditLogs(limit = 50): Promise<AuditLogEntry[]> {
    return this.request(`/api/v1/admin/audit-logs/?limit=${limit}`);
  }
}

export const api = new GradeLensApiClient();
