"""Pydantic v2 request and response schemas for GradeLens."""
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ============= Auth & Identity =============


class AuthUserContext(BaseModel):
    auth_user_id: str
    email: str
    role: Literal["student", "admin", "super_admin"]
    profile_id: Optional[str] = None
    student_id: Optional[int] = None
    index_number: Optional[str] = None
    resolution_method: Literal[
        "auth_user_id",
        "university_email",
        "domain_prefix",
        "admin_profile",
        "claim_required",
    ]
    claim_required: bool = False


class DevTokenRequest(BaseModel):
    email: str
    role: Literal["student", "admin", "super_admin"] = "student"
    sub: Optional[str] = None
    index_number: Optional[str] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    expires_in_minutes: int


class ProfileResponse(ORMModel):
    id: str
    auth_user_id: Optional[str] = None
    email: str
    full_name: Optional[str] = None
    role: str
    is_active: bool
    created_at: datetime


class IdentityClaimCreate(BaseModel):
    claimed_index_number: str = Field(..., min_length=3, max_length=30)
    evidence_note: Optional[str] = Field(default=None, max_length=1000)


class IdentityClaimReviewRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    rejection_reason: Optional[str] = Field(default=None, max_length=500)


class IdentityClaimResponse(ORMModel):
    id: str
    auth_user_id: str
    email: str
    claimed_index_number: str
    student_id: Optional[int] = None
    evidence_note: Optional[str] = None
    status: str
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    created_at: datetime


# ============= Academic Structure =============


class DepartmentResponse(ORMModel):
    id: int
    code: str
    name: str
    faculty: str
    created_at: datetime


class DegreeProgramResponse(ORMModel):
    id: int
    department_id: int
    code: str
    name: str
    short_name: str
    total_credits_required: float
    gpa_credits_required: float
    non_gpa_credits_required: float
    created_at: datetime


class ModuleBase(BaseModel):
    code: str = Field(..., min_length=3, max_length=30)
    name: str = Field(..., min_length=2, max_length=255)
    credits: float = Field(..., gt=0, le=20)
    semester: int = Field(..., ge=1, le=8)
    category: Literal[
        "compulsory", "elective", "non_gpa", "industrial_training", "research_project"
    ] = "compulsory"
    is_gpa: bool = True
    degree_program_id: Optional[int] = None
    description: Optional[str] = None


class ModuleCreate(ModuleBase):
    pass


class ModuleUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    credits: Optional[float] = Field(default=None, gt=0, le=20)
    semester: Optional[int] = Field(default=None, ge=1, le=8)
    category: Optional[
        Literal[
            "compulsory", "elective", "non_gpa", "industrial_training", "research_project"
        ]
    ] = None
    is_gpa: Optional[bool] = None
    description: Optional[str] = None


class ModuleResponse(ORMModel, ModuleBase):
    id: int
    created_at: datetime


# ============= Students =============


class StudentBase(BaseModel):
    index_number: str = Field(..., min_length=3, max_length=30)
    registration_number: Optional[str] = Field(default=None, max_length=40)
    initials: Optional[str] = Field(default=None, max_length=100)
    full_name: Optional[str] = Field(default=None, max_length=255)
    university_email: Optional[str] = Field(default=None, max_length=255)
    degree_program_code: str = Field(default="BScHons_IS", max_length=40)
    batch_year: int = Field(..., ge=2000, le=2100)


class StudentCreate(StudentBase):
    is_enrolled: bool = True
    degree_program_id: Optional[int] = None


class StudentPrivacyUpdate(BaseModel):
    leaderboard_opt_in: bool
    leaderboard_alias: Optional[str] = Field(default=None, max_length=60)


class StudentResponse(ORMModel, StudentBase):
    id: int
    auth_user_id: Optional[str] = None
    profile_id: Optional[str] = None
    degree_program_id: Optional[int] = None
    is_enrolled: bool
    leaderboard_opt_in: bool
    leaderboard_alias: Optional[str] = None
    created_at: datetime


# ============= Results & Attempts =============


class ResultBase(BaseModel):
    grade: str = Field(..., min_length=1, max_length=10)
    semester: int = Field(..., ge=1, le=8)
    attempt_number: int = Field(default=1, ge=1, le=3)
    status: Literal["PUBLISHED", "HOLD", "MEDICAL", "AB", "WITHHELD"] = "PUBLISHED"


class ResultCreate(ResultBase):
    student_id: int
    module_id: int


class ResultResponse(ORMModel, ResultBase):
    id: int
    student_id: int
    module_id: int
    grade_point: Optional[float] = None
    is_repeat_capped: bool
    ocr_batch_id: Optional[str] = None
    uploaded_at: datetime


class ResultAttemptResponse(ORMModel):
    id: int
    result_id: Optional[int] = None
    student_id: int
    module_id: int
    attempt_number: int
    raw_grade: str
    effective_grade: str
    effective_grade_point: Optional[float] = None
    semester: int
    exam_year: Optional[int] = None
    status: str
    recorded_at: datetime


class StudentResultDetail(BaseModel):
    module_code: str
    module_name: str
    credits: float
    semester: int
    category: str
    is_gpa: bool
    grade: str
    grade_point: Optional[float] = None
    attempt_number: int
    is_repeat_capped: bool
    status: str


# ============= GPA Engine & Graduation Audit =============


class SGPAItem(BaseModel):
    semester: int
    sgpa: float
    gpa_credits: float
    non_gpa_credits: float = 0.0
    modules_count: int


class YGPAItem(BaseModel):
    year: int
    weight: float
    ygpa: float
    gpa_credits: float
    completed: bool


class GraduationAuditResponse(BaseModel):
    eligible: bool
    compulsory_gpa_credits_earned: float
    compulsory_gpa_credits_required: float = 110.0
    elective_credits_earned: float
    elective_credits_required: float = 14.0
    elective_sem5_earned: float
    elective_sem5_required: float = 6.0
    elective_sem7_earned: float
    elective_sem7_required: float = 4.0
    elective_sem8_earned: float
    elective_sem8_required: float = 4.0
    industrial_training_completed: bool
    industrial_training_credits: float = 0.0
    research_project_completed: bool
    research_project_credits: float = 0.0
    non_gpa_credits_earned: float
    non_gpa_credits_required: float = 15.0
    unresolved_modules: List[str] = Field(default_factory=list)
    missing_reasons: List[str] = Field(default_factory=list)


class GPASummaryResponse(BaseModel):
    index_number: str
    degree_program_code: str
    batch_year: int
    cgpa: float
    weighted_fgpa: float
    normalized_fgpa: float
    award_class: str
    total_gpa_credits: float
    total_non_gpa_credits: float
    sgpa_by_semester: List[SGPAItem]
    ygpa_by_year: List[YGPAItem]
    graduation_audit: GraduationAuditResponse


class StudentTranscriptResponse(GPASummaryResponse):
    full_name: Optional[str] = None
    initials: Optional[str] = None
    results: List[StudentResultDetail]


# ============= What-If & Analytics =============


class WhatIfOverrideItem(BaseModel):
    module_code: str
    target_grade: str = Field(..., min_length=1, max_length=10)
    is_repeat: bool = False


class WhatIfRequest(BaseModel):
    overrides: List[WhatIfOverrideItem] = Field(default_factory=list)


class WhatIfResponse(BaseModel):
    baseline_cgpa: float
    projected_cgpa: float
    baseline_weighted_fgpa: float
    projected_weighted_fgpa: float
    baseline_normalized_fgpa: float
    projected_normalized_fgpa: float
    projected_award_class: str
    cgpa_delta: float
    projected_fgpa_delta: float
    applied_overrides: List[Dict[str, Any]] = Field(default_factory=list)


class LeaderboardEntry(BaseModel):
    """Cohort leaderboard entry: exposes real name only for opted-in non-aliased students; NEVER email."""

    rank: int
    display_id: str
    full_name: Optional[str] = None
    initials: Optional[str] = None
    degree_program_code: str
    batch_year: int
    cgpa: float
    weighted_fgpa: float
    total_gpa_credits: float


class LeaderboardResponse(BaseModel):
    leaderboard: List[LeaderboardEntry]
    total_students: int


class ModuleDifficultyStats(BaseModel):
    module_code: str
    module_name: str
    semester: int
    credits: float
    is_gpa: bool
    total_attempts: int
    pass_count: int
    fail_or_absent_count: int
    hold_or_medical_count: int
    pass_rate_pct: float
    average_grade_point: float
    grade_distribution: Dict[str, int]


class AtRiskStudentItem(BaseModel):
    student_id: int
    index_number: str
    batch_year: int
    degree_program_code: str
    cgpa: float
    failed_or_absent_count: int
    hold_or_medical_count: int
    risk_level: Literal["critical", "high", "watch"]
    reasons: List[str]


# ============= OCR Staging =============


class OCRStagedRowResponse(ORMModel):
    id: int
    batch_id: str
    row_number: int
    page_number: int
    raw_index_number: str
    normalized_index_number: Optional[str] = None
    matched_student_id: Optional[int] = None
    raw_grade: str
    normalized_grade: Optional[str] = None
    confidence: float
    validation_status: str
    validation_message: Optional[str] = None
    is_approved: bool
    is_published: bool


class OCRStagedRowUpdate(BaseModel):
    normalized_index_number: Optional[str] = None
    normalized_grade: Optional[str] = None
    is_approved: Optional[bool] = None


class OCRBatchResponse(ORMModel):
    id: str
    module_code: str
    module_id: Optional[int] = None
    semester: int
    academic_year: Optional[str] = None
    original_filename: str
    provider_used: Optional[str] = None
    status: str
    total_rows: int
    valid_rows: int
    warning_rows: int
    uploaded_by: Optional[str] = None
    verified_by: Optional[str] = None
    verified_at: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime


class OCRBatchDetailResponse(OCRBatchResponse):
    staged_rows: List[OCRStagedRowResponse] = Field(default_factory=list)


class OCRPublishRequest(BaseModel):
    row_ids: Optional[List[int]] = None
    mark_repeat_if_exists: bool = True


# ============= Audit Log =============


class AuditLogResponse(ORMModel):
    id: int
    actor_user_id: Optional[str] = None
    actor_email: Optional[str] = None
    actor_role: Optional[str] = None
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    details_json: Optional[str] = None
    ip_address: Optional[str] = None
    created_at: datetime
