export type UserRole = "student" | "admin" | "super_admin";

export type DegreeProgramCode = "IS" | "CIS";

export type ResultStatus = "PUBLISHED" | "HOLD" | "MEDICAL" | "AB";

export interface SessionUser {
  id: string;
  email?: string;
  username?: string;
  role: UserRole;
  index_number?: string | null;
  full_name?: string | null;
  degree_program_code?: DegreeProgramCode | null;
  batch_year?: number | null;
  is_dev?: boolean;
}

export interface SGPAItem {
  semester: number;
  year?: number;
  sgpa: number;
  cohort_median?: number;
  credits: number;
  gpa_credits?: number;
}

export interface YearlyGPA {
  year: number;
  gpa: number;
  weight: number;
  credits: number;
}

export interface ModuleResultItem {
  id?: number;
  module_code: string;
  module_name: string;
  credits: number;
  grade: string;
  effective_grade?: string;
  grade_point: number;
  effective_grade_point?: number;
  semester: number;
  attempt_number: number;
  is_repeat_capped?: boolean;
  is_non_gpa?: boolean;
  status?: ResultStatus;
  published_at?: string;
}

export interface GraduationAudit {
  total_credits_required: number;
  total_credits_earned: number;
  gpa_credits_earned: number;
  non_gpa_credits_earned: number;
  compulsory_credits_earned: number;
  elective_credits_earned: number;
  pending_hold_count: number;
  pending_medical_count: number;
  repeat_modules_count: number;
  first_class_eligible: boolean;
  disqualification_reasons: string[];
}

export interface StudentDashboardData {
  index_number: string;
  full_name: string | null;
  initials: string | null;
  degree_program_code: DegreeProgramCode;
  batch_year: number;
  cgpa: number;
  weighted_fgpa: number;
  award_class: string;
  total_credits: number;
  total_gpa_credits: number;
  cohort_rank?: number | null;
  cohort_size?: number | null;
  sgpa_by_semester: SGPAItem[];
  yearly_gpa: YearlyGPA[];
  graduation_audit: GraduationAudit;
  results: ModuleResultItem[];
}

export interface LeaderboardEntry {
  rank: number;
  display_id: string;
  full_name?: string | null;
  initials?: string | null;
  degree_program_code: DegreeProgramCode;
  batch_year: number;
  cgpa: number;
  weighted_fgpa: number;
  total_gpa_credits: number;
  is_anonymous?: boolean;
}

export interface LeaderboardResponse {
  leaderboard: LeaderboardEntry[];
  total_students: number;
  cohort_median_fgpa?: number;
  cohort_median_cgpa?: number;
}

export interface StudentPrivacySettings {
  index_number: string;
  leaderboard_opt_in: boolean;
  anonymous_alias: string | null;
  degree_program_code: DegreeProgramCode;
  batch_year: number;
}

export interface WhatIfModuleInput {
  module_code: string;
  module_name?: string;
  credits: number;
  semester: number;
  projected_grade: string;
  attempt_number: number;
  is_non_gpa?: boolean;
}

export interface WhatIfResponse {
  projected_cgpa: number;
  projected_weighted_fgpa: number;
  projected_class: string;
  delta_fgpa: number;
  yearly_gpa: YearlyGPA[];
  capped_modules: string[];
}

export interface AdvisorCitation {
  section: string;
  page?: string;
  excerpt: string;
}

export interface AdvisorResponse {
  answer: string;
  citations: AdvisorCitation[];
  confidence?: number;
}

export interface ModuleItem {
  id: number;
  code: string;
  name: string;
  credits: number;
  semester: number;
  year?: number;
  degree_program_code?: DegreeProgramCode | "ALL";
  is_compulsory?: boolean;
  is_non_gpa?: boolean;
  total_students?: number;
}

export interface StudentListItem {
  id: number;
  index_number: string;
  initials: string | null;
  full_name: string | null;
  degree_program_code: DegreeProgramCode;
  batch_year: number;
  cgpa: number;
  weighted_fgpa: number;
  total_credits: number;
  is_enrolled: boolean;
  is_claimed?: boolean;
}

export interface StudentTranscriptDetail {
  index_number: string;
  initials: string | null;
  full_name: string | null;
  degree_program_code: DegreeProgramCode;
  batch_year: number;
  cgpa: number;
  weighted_fgpa: number;
  total_credits: number;
  sgpa_by_semester: SGPAItem[];
  results: ModuleResultItem[];
}

export type OCRBatchStatus = "pending" | "in_review" | "verified" | "published" | "rejected";

export type OCRProvider = "hybrid_opencv_gemini" | "gemini_vlm" | "opencv_heuristic";

export interface OCRBatchSummary {
  id: number;
  filename: string;
  module_code: string | null;
  semester: number | null;
  provider: OCRProvider;
  status: OCRBatchStatus;
  total_rows: number;
  flagged_rows: number;
  page_count: number;
  uploaded_by: string;
  created_at: string;
}

export interface OCRStagedRow {
  id: number;
  batch_id: number;
  page_number: number;
  index_number: string;
  resolved_student_name: string | null;
  module_code: string;
  raw_grade: string;
  verified_grade: string;
  previous_grade?: string | null;
  attempt_number: number;
  is_repeat_capped: boolean;
  confidence: number;
  anomaly_flags: string[];
  is_valid: boolean;
  raw_text?: string;
}

export interface OCRBatchDetail extends OCRBatchSummary {
  page_image_urls: string[];
  rows: OCRStagedRow[];
}

export interface IdentityClaimItem {
  id: number;
  user_email: string;
  index_number: string;
  full_name: string;
  degree_program_code: DegreeProgramCode;
  batch_year: number;
  note?: string | null;
  status: "pending" | "approved" | "rejected";
  submitted_at: string;
}

export interface EnrollmentUploadResponse {
  success: boolean;
  enrolled_count: number;
  duplicates: number;
  skipped?: number;
}

export interface AuditLogEntry {
  id: number;
  actor: string;
  action: string;
  resource: string;
  details: string;
  ip_address?: string;
  timestamp: string;
}

export interface GradeDistributionBucket {
  grade: string;
  count: number;
}

export interface AtRiskStudentItem {
  index_number: string;
  full_name: string | null;
  batch_year: number;
  degree_program_code: DegreeProgramCode;
  cgpa: number;
  repeat_count: number;
  hold_or_ab_count: number;
  risk_reason: string;
}

export interface AnalyticsSummary {
  total_students: number;
  mean_fgpa: number;
  first_class_count: number;
  at_risk_count: number;
  grade_distribution: GradeDistributionBucket[];
  at_risk_students: AtRiskStudentItem[];
}
