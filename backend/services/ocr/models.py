"""Pydantic models for the GradeLens hybrid OCR pipeline."""

from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


VALID_SUSL_GRADES: frozenset[str] = frozenset(
    {
        "A+",
        "A",
        "A-",
        "B+",
        "B",
        "B-",
        "C+",
        "C",
        "C-",
        "D+",
        "D",
        "E",
        "AB",
        "HOLD",
        "MEDICAL",
        "INVALID",
    }
)


class CellBox(BaseModel):
    """Detected bordered (index, grade) table cell pair on a preprocessed page."""

    row_idx: int = Field(..., ge=0)
    index_bbox: tuple[int, int, int, int] = Field(
        ..., description="Bounding box (x, y, w, h) for the index number cell."
    )
    grade_bbox: tuple[int, int, int, int] = Field(
        ..., description="Bounding box (x, y, w, h) for the grade cell."
    )
    is_empty_slash: bool = Field(
        default=False,
        description="True when the row was rejected due to a diagonal Z-slash/empty filler.",
    )
    ink_anomaly_score: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Heuristic score [0, 1] indicating handwritten overrides, cross-outs, or initials.",
    )
    anomaly_reasons: list[str] = Field(default_factory=list)
    needs_review: bool = False


class PreprocessedPage(BaseModel):
    """Preprocessed rasterized page output ready for VLM/OCR extraction."""

    page_number: int = Field(..., ge=1)
    width: int = Field(..., gt=0)
    height: int = Field(..., gt=0)
    dpi: int = Field(..., ge=72)
    image_bytes: bytes = Field(..., repr=False)
    skew_angle_deg: float = 0.0
    watermark_trimmed: bool = False
    detected_cells: list[CellBox] = Field(default_factory=list)
    expected_row_count: int = Field(default=0, ge=0)
    rejected_empty_rows: int = Field(default=0, ge=0)
    flagged_anomaly_rows: int = Field(default=0, ge=0)
    warnings: list[str] = Field(default_factory=list)


class ExtractedRow(BaseModel):
    """Single normalized student result row extracted from a result sheet."""

    index_number: str
    raw_index: Optional[str] = None
    grade: str
    raw_grade: Optional[str] = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    ink_anomaly_score: float = Field(default=0.0, ge=0.0, le=1.0)
    needs_review: bool = False
    review_reasons: list[str] = Field(default_factory=list)
    inferred_degree: Optional[str] = None
    matched_student_id: Optional[int] = None
    matched_index_number: Optional[str] = None
    match_score: float = Field(default=0.0, ge=0.0, le=100.0)
    match_status: Literal["exact", "fuzzy", "unmatched"] = "unmatched"
    page_number: int = Field(default=1, ge=1)
    cell_box: Optional[CellBox] = None


class PageExtractionResult(BaseModel):
    """Structured extraction result for a single rasterized page."""

    page_number: int = Field(..., ge=1)
    provider: str
    module_code: Optional[str] = None
    raw_module_code: Optional[str] = None
    module_name: Optional[str] = None
    semester: Optional[int] = None
    academic_year: Optional[str] = None
    rows: list[ExtractedRow] = Field(default_factory=list)
    expected_row_count: Optional[int] = None
    cell_parity_ok: bool = True
    parity_delta: int = 0
    warnings: list[str] = Field(default_factory=list)
    raw_response: Optional[dict[str, Any]] = Field(default=None, repr=False)


class BatchExtractionResult(BaseModel):
    """Aggregated multi-page OCR pipeline output for admin verification."""

    module_code: Optional[str] = None
    module_name: Optional[str] = None
    semester: Optional[int] = None
    academic_year: Optional[str] = None
    provider_used: str
    fallback_chain_tried: list[str] = Field(default_factory=list)
    total_pages: int = Field(default=0, ge=0)
    total_rows: int = Field(default=0, ge=0)
    expected_total_rows: int = Field(default=0, ge=0)
    cell_parity_ok: bool = True
    needs_review: bool = False
    warnings: list[str] = Field(default_factory=list)
    pages: list[PageExtractionResult] = Field(default_factory=list)
    rows: list[ExtractedRow] = Field(default_factory=list)
