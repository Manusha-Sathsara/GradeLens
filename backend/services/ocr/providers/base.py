"""Base interface and shared parsing utilities for OCR vision providers."""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from typing import Any

from services.ocr.models import ExtractedRow, PageExtractionResult, PreprocessedPage

RESULT_SHEET_VISION_PROMPT = """You are analyzing a scanned Sabaragamuwa University of Sri Lanka (SUSL) Faculty of Computing result sheet page.

TASK:
1. Extract the MODULE CODE from the header (e.g., "IS2104", "CIS3102", "IS-EGP-1101").
2. Extract the MODULE NAME if shown.
3. Extract the SEMESTER number (integer 1-8) and ACADEMIC YEAR if shown.
4. Extract ALL student (index_number, grade) rows from every table/column on this page, reading top-to-bottom within each column, left-to-right across columns.

RULES:
- Return ONLY valid JSON matching the requested schema. No markdown fences or commentary.
- Allowed grades: A+, A, A-, B+, B, B-, C+, C, C-, D+, D, E, AB, HOLD, MEDICAL.
- Map "Absent" to "AB", "Withheld"/"WH" to "HOLD", "MC"/"Medical" to "MEDICAL".
- If a grade is illegible or crossed out beyond confident reading, output "INVALID" and lower confidence.
- Ignore empty trailing rows crossed out with a diagonal Z-slash or blank rows.
- If a printed grade has a handwritten correction with initials, read the corrected grade and set confidence <= 0.75 with a note.

OUTPUT JSON FORMAT:
{
  "module_code": "IS2104",
  "module_name": "Database Systems",
  "semester": 2,
  "academic_year": "2022/2023",
  "rows": [
    {"index_number": "22FIS0447", "grade": "A-", "confidence": 0.98, "notes": ""}
  ]
}
"""


class OCRProviderError(RuntimeError):
    """Raised when an OCR provider fails or is misconfigured."""


def strip_markdown_fences(raw_text: str) -> str:
    """Remove optional ```json ... ``` fences around model responses."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def parse_provider_payload(
    payload: str | dict[str, Any],
    *,
    page_number: int,
    provider_name: str,
) -> PageExtractionResult:
    """Parse a JSON string or dict from a provider into a ``PageExtractionResult``."""
    if isinstance(payload, str):
        cleaned = strip_markdown_fences(payload)
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise OCRProviderError(
                f"{provider_name} returned invalid JSON on page {page_number}: {exc}"
            ) from exc
    else:
        data = payload

    if not isinstance(data, dict):
        raise OCRProviderError(
            f"{provider_name} expected JSON object on page {page_number}, got {type(data).__name__}"
        )

    raw_rows = data.get("rows") or data.get("results") or []
    if not isinstance(raw_rows, list):
        raise OCRProviderError(f"{provider_name} 'rows' field must be a list")

    rows: list[ExtractedRow] = []
    for item in raw_rows:
        if not isinstance(item, dict):
            continue
        raw_index = str(item.get("index_number") or item.get("index") or "").strip()
        raw_grade = str(item.get("grade") or "").strip()
        if not raw_index and not raw_grade:
            continue

        conf_raw = item.get("confidence", 0.9)
        try:
            confidence = max(0.0, min(1.0, float(conf_raw)))
        except (TypeError, ValueError):
            confidence = 0.8

        notes = str(item.get("notes") or "").strip()
        reasons = [notes] if notes else []

        rows.append(
            ExtractedRow(
                index_number=raw_index,
                raw_index=raw_index,
                grade=raw_grade,
                raw_grade=raw_grade,
                confidence=confidence,
                review_reasons=reasons,
                page_number=page_number,
            )
        )

    semester_val = data.get("semester")
    parsed_sem: int | None = None
    if semester_val is not None:
        try:
            parsed_sem = int(semester_val)
        except (TypeError, ValueError):
            parsed_sem = None

    raw_module = data.get("module_code") or data.get("module")
    return PageExtractionResult(
        page_number=page_number,
        provider=provider_name,
        module_code=str(raw_module).strip() if raw_module else None,
        raw_module_code=str(raw_module).strip() if raw_module else None,
        module_name=str(data["module_name"]).strip() if data.get("module_name") else None,
        semester=parsed_sem,
        academic_year=str(data["academic_year"]).strip() if data.get("academic_year") else None,
        rows=rows,
        raw_response=data,
    )


class OCRProvider(ABC):
    """Abstract interface implemented by all GradeLens OCR vision providers."""

    name: str = "base"

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if required credentials/URLs are configured."""

    @abstractmethod
    async def extract_page(self, page: PreprocessedPage) -> PageExtractionResult:
        """Extract structured grade rows from a preprocessed page image."""
