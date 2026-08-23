"""SQLAlchemy 2.0 ORM models compatible with both SQLite and PostgreSQL."""
from datetime import datetime, timezone
import uuid
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.connection import Base


def _uuid_str() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Profile(Base):
    __tablename__ = "profiles"

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid_str)
    auth_user_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False), unique=True, nullable=True, index=True
    )
    email: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(30), nullable=False, default="student")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
        server_default=func.now(),
    )

    student: Mapped[Optional["Student"]] = relationship(
        "Student", back_populates="profile", uselist=False
    )

    __table_args__ = (
        CheckConstraint(
            "role IN ('student', 'admin', 'super_admin')",
            name="ck_profiles_role",
        ),
    )


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    faculty: Mapped[str] = mapped_column(
        String(255), nullable=False, default="Faculty of Computing"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )

    degree_programs: Mapped[List["DegreeProgram"]] = relationship(
        "DegreeProgram", back_populates="department", cascade="all, delete-orphan"
    )


class DegreeProgram(Base):
    __tablename__ = "degree_programs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    short_name: Mapped[str] = mapped_column(String(100), nullable=False)
    total_credits_required: Mapped[float] = mapped_column(Float, nullable=False, default=139.0)
    gpa_credits_required: Mapped[float] = mapped_column(Float, nullable=False, default=124.0)
    non_gpa_credits_required: Mapped[float] = mapped_column(Float, nullable=False, default=15.0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )

    department: Mapped["Department"] = relationship(
        "Department", back_populates="degree_programs"
    )
    modules: Mapped[List["Module"]] = relationship(
        "Module", back_populates="degree_program"
    )
    students: Mapped[List["Student"]] = relationship(
        "Student", back_populates="degree_program"
    )


class Module(Base):
    __tablename__ = "modules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    credits: Mapped[float] = mapped_column(Float, nullable=False)
    semester: Mapped[int] = mapped_column(Integer, nullable=False, default=1, index=True)
    category: Mapped[str] = mapped_column(
        String(30), nullable=False, default="compulsory"
    )
    is_gpa: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    degree_program_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("degree_programs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )

    degree_program: Mapped[Optional["DegreeProgram"]] = relationship(
        "DegreeProgram", back_populates="modules"
    )
    results: Mapped[List["Result"]] = relationship(
        "Result", back_populates="module", cascade="all, delete-orphan"
    )
    result_attempts: Mapped[List["ResultAttempt"]] = relationship(
        "ResultAttempt", back_populates="module", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("credits > 0", name="ck_modules_credits_positive"),
        CheckConstraint("semester BETWEEN 1 AND 8", name="ck_modules_semester_range"),
        CheckConstraint(
            "category IN ('compulsory', 'elective', 'non_gpa', 'industrial_training', 'research_project')",
            name="ck_modules_category",
        ),
    )


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    index_number: Mapped[str] = mapped_column(
        String(30), unique=True, nullable=False, index=True
    )
    registration_number: Mapped[Optional[str]] = mapped_column(
        String(40), unique=True, nullable=True
    )
    initials: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    university_email: Mapped[Optional[str]] = mapped_column(
        String(255), unique=True, nullable=True, index=True
    )
    auth_user_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False), unique=True, nullable=True, index=True
    )
    profile_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    degree_program_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("degree_programs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    degree_program_code: Mapped[str] = mapped_column(
        String(40), nullable=False, default="BScHons_IS", index=True
    )
    batch_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    is_enrolled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    leaderboard_opt_in: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    leaderboard_alias: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
        server_default=func.now(),
    )

    profile: Mapped[Optional["Profile"]] = relationship(
        "Profile", back_populates="student"
    )
    degree_program: Mapped[Optional["DegreeProgram"]] = relationship(
        "DegreeProgram", back_populates="students"
    )
    results: Mapped[List["Result"]] = relationship(
        "Result", back_populates="student", cascade="all, delete-orphan"
    )
    result_attempts: Mapped[List["ResultAttempt"]] = relationship(
        "ResultAttempt", back_populates="student", cascade="all, delete-orphan"
    )


class OCRBatch(Base):
    __tablename__ = "ocr_batches"

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid_str)
    module_code: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    module_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("modules.id", ondelete="SET NULL"), nullable=True, index=True
    )
    semester: Mapped[int] = mapped_column(Integer, nullable=False)
    academic_year: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    file_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    provider_used: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="staged", index=True)
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    valid_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warning_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    uploaded_by: Mapped[Optional[str]] = mapped_column(Uuid(as_uuid=False), nullable=True)
    verified_by: Mapped[Optional[str]] = mapped_column(Uuid(as_uuid=False), nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
        server_default=func.now(),
    )

    staged_rows: Mapped[List["OCRStagedRow"]] = relationship(
        "OCRStagedRow", back_populates="batch", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("semester BETWEEN 1 AND 8", name="ck_ocr_batches_semester"),
        CheckConstraint(
            "status IN ('processing', 'staged', 'partially_published', 'published', 'rejected', 'failed')",
            name="ck_ocr_batches_status",
        ),
    )


class OCRStagedRow(Base):
    __tablename__ = "ocr_staged_rows"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    batch_id: Mapped[str] = mapped_column(
        ForeignKey("ocr_batches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    page_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    raw_index_number: Mapped[str] = mapped_column(String(40), nullable=False)
    normalized_index_number: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    matched_student_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("students.id", ondelete="SET NULL"), nullable=True, index=True
    )
    raw_grade: Mapped[str] = mapped_column(String(20), nullable=False)
    normalized_grade: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    validation_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="valid"
    )
    validation_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
        server_default=func.now(),
    )

    batch: Mapped["OCRBatch"] = relationship("OCRBatch", back_populates="staged_rows")


class Result(Base):
    __tablename__ = "results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    module_id: Mapped[int] = mapped_column(
        ForeignKey("modules.id", ondelete="CASCADE"), nullable=False, index=True
    )
    grade: Mapped[str] = mapped_column(String(10), nullable=False)
    grade_point: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    semester: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_repeat_capped: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PUBLISHED", index=True)
    ocr_batch_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("ocr_batches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
        server_default=func.now(),
    )

    student: Mapped["Student"] = relationship("Student", back_populates="results")
    module: Mapped["Module"] = relationship("Module", back_populates="results")
    attempts: Mapped[List["ResultAttempt"]] = relationship(
        "ResultAttempt", back_populates="result", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("student_id", "module_id", name="uq_results_student_module"),
        CheckConstraint("semester BETWEEN 1 AND 8", name="ck_results_semester_range"),
        CheckConstraint("attempt_number BETWEEN 1 AND 3", name="ck_results_attempt_range"),
        CheckConstraint(
            "status IN ('PUBLISHED', 'HOLD', 'MEDICAL', 'AB', 'WITHHELD')",
            name="ck_results_status",
        ),
    )


class ResultAttempt(Base):
    __tablename__ = "result_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    result_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("results.id", ondelete="CASCADE"), nullable=True, index=True
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    module_id: Mapped[int] = mapped_column(
        ForeignKey("modules.id", ondelete="CASCADE"), nullable=False, index=True
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    raw_grade: Mapped[str] = mapped_column(String(10), nullable=False)
    effective_grade: Mapped[str] = mapped_column(String(10), nullable=False)
    effective_grade_point: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    semester: Mapped[int] = mapped_column(Integer, nullable=False)
    exam_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PUBLISHED")
    ocr_batch_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("ocr_batches.id", ondelete="SET NULL"), nullable=True
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )

    result: Mapped[Optional["Result"]] = relationship("Result", back_populates="attempts")
    student: Mapped["Student"] = relationship("Student", back_populates="result_attempts")
    module: Mapped["Module"] = relationship("Module", back_populates="result_attempts")

    __table_args__ = (
        UniqueConstraint(
            "student_id", "module_id", "attempt_number", name="uq_attempt_student_module_num"
        ),
        CheckConstraint("attempt_number BETWEEN 1 AND 3", name="ck_attempts_number_range"),
        CheckConstraint("semester BETWEEN 1 AND 8", name="ck_attempts_semester_range"),
    )


class IdentityClaim(Base):
    __tablename__ = "identity_claims"

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid_str)
    auth_user_id: Mapped[str] = mapped_column(Uuid(as_uuid=False), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    claimed_index_number: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    student_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("students.id", ondelete="SET NULL"), nullable=True, index=True
    )
    evidence_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    reviewed_by: Mapped[Optional[str]] = mapped_column(Uuid(as_uuid=False), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="ck_identity_claims_status",
        ),
    )


class HandbookChunk(Base):
    __tablename__ = "handbook_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_document: Mapped[str] = mapped_column(
        String(100), nullable=False, default="FOC-SHB-2022-2023"
    )
    section_title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    token_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    embedding_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, server_default=func.now()
    )

    __table_args__ = (
        UniqueConstraint(
            "source_document", "chunk_index", name="uq_handbook_doc_chunk_index"
        ),
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor_user_id: Mapped[Optional[str]] = mapped_column(Uuid(as_uuid=False), nullable=True, index=True)
    actor_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    actor_role: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    resource_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    details_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        server_default=func.now(),
        index=True,
    )

    __table_args__ = (
        Index("ix_audit_logs_resource", "resource_type", "resource_id"),
    )
