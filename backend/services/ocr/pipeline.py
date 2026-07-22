"""Hybrid OCR orchestrator with fallback providers, parity checks, and roster matching."""

from __future__ import annotations

import difflib
import os
import re
from pathlib import Path
from typing import Iterable, Mapping, Sequence, Union

try:
    from rapidfuzz import fuzz as _rf_fuzz
    from rapidfuzz import process as _rf_process
except ImportError:  # pragma: no cover - fallback tested explicitly
    _rf_fuzz = None
    _rf_process = None

from services.ocr.models import (
    VALID_SUSL_GRADES,
    BatchExtractionResult,
    ExtractedRow,
    PageExtractionResult,
    PreprocessedPage,
)
from services.ocr.preprocessor import DEFAULT_DPI, preprocess_document
from services.ocr.providers.base import OCRProvider, OCRProviderError
from services.ocr.providers.gemini import GeminiOCRProvider
from services.ocr.providers.groq import GroqOCRProvider
from services.ocr.providers.mistral import MistralOCRProvider
from services.ocr.providers.self_hosted import SelfHostedOCRProvider

DEGREE_PREFIX_MAP: dict[str, str] = {
    "FIS": "IS",
    "CIS": "CIS",
    "APC": "APC",
    "FSE": "SE",
    "FDS": "DS",
}

_GRADE_SYNONYMS: dict[str, str] = {
    "ABSENT": "AB",
    "ABS": "AB",
    "AB": "AB",
    "WITHHELD": "HOLD",
    "WH": "HOLD",
    "HOLD": "HOLD",
    "MEDICAL": "MEDICAL",
    "MED": "MEDICAL",
    "MC": "MEDICAL",
}

_ENGLISH_MODULE_RE = re.compile(
    r"^(IS|CIS|SE|DS|APC)[-\s_]?(EGP|EAP|EBP)[-\s_]?(\d{4})$", re.IGNORECASE
)
_STD_MODULE_RE = re.compile(
    r"^([A-Z0-9]{2,4})[-\s_]?(\d{4})$", re.IGNORECASE
)
_INDEX_PREFIX_RE = re.compile(r"^\d{2}([A-Z]{2,4})\d{2,6}$")


def normalize_module_code(raw_code: str | None) -> str | None:
    """Normalize SUSL module codes (e.g. ``IS 2104`` -> ``IS2104``, ``IS EGP 1101`` -> ``IS-EGP-1101``)."""
    if not raw_code:
        return None
    cleaned = re.sub(r"\s+", "", raw_code.strip().upper()).replace("_", "-")
    eng_match = _ENGLISH_MODULE_RE.match(cleaned)
    if eng_match:
        dept, track, num = eng_match.groups()
        return f"{dept}-{track}-{num}"

    std_match = _STD_MODULE_RE.match(cleaned)
    if std_match:
        prefix, num = std_match.groups()
        # Correct leading OCR confusion '1S' -> 'IS' when followed by 4 digits.
        if prefix == "1S":
            prefix = "IS"
        return f"{prefix}{num}"

    return cleaned


def normalize_index_number(raw_index: str | None) -> str:
    """Normalize student index numbers by removing whitespace/separators and uppercasing."""
    if not raw_index:
        return ""
    return re.sub(r"[\s\-_.]+", "", raw_index.strip().upper())


def normalize_grade(raw_grade: str | None) -> str:
    """Normalize an extracted grade to canonical SUSL grade tokens or ``INVALID``."""
    if not raw_grade:
        return "INVALID"
    cleaned = re.sub(r"\s+", "", raw_grade.strip().upper())
    cleaned = _GRADE_SYNONYMS.get(cleaned, cleaned)
    if cleaned in VALID_SUSL_GRADES:
        return cleaned
    return "INVALID"


def infer_degree_from_index(index_number: str) -> str | None:
    """Infer SUSL degree program code from student index number prefix."""
    normalized = normalize_index_number(index_number)
    match = _INDEX_PREFIX_RE.match(normalized)
    if not match:
        return None
    token = match.group(1)
    return DEGREE_PREFIX_MAP.get(token)


def match_roster_index(
    index_number: str,
    roster: Union[Mapping[str, int], Sequence[str], None],
    *,
    threshold: float = 85.0,
) -> tuple[str | None, int | None, float, str]:
    """Match an extracted index number against an enrolled student roster.

    Uses ``rapidfuzz`` when installed and falls back to ``difflib.SequenceMatcher``.

    Returns:
        Tuple of ``(matched_index, student_id, score_0_to_100, match_status)``.
    """
    normalized = normalize_index_number(index_number)
    if not normalized or not roster:
        return None, None, 0.0, "unmatched"

    if isinstance(roster, Mapping):
        roster_map: dict[str, int | None] = {
            normalize_index_number(k): v for k, v in roster.items()
        }
    else:
        roster_map = {normalize_index_number(k): None for k in roster}

    if normalized in roster_map:
        return normalized, roster_map[normalized], 100.0, "exact"

    candidates = list(roster_map.keys())
    if not candidates:
        return None, None, 0.0, "unmatched"

    if _rf_process is not None and _rf_fuzz is not None:
        best = _rf_process.extractOne(normalized, candidates, scorer=_rf_fuzz.ratio)
        if best is None:
            return None, None, 0.0, "unmatched"
        matched_idx, score, _ = best
        score_f = float(score)
    else:
        scored = [
            (cand, difflib.SequenceMatcher(None, normalized, cand).ratio() * 100.0)
            for cand in candidates
        ]
        matched_idx, score_f = max(scored, key=lambda item: item[1])

    if score_f >= threshold:
        return matched_idx, roster_map[matched_idx], round(score_f, 2), "fuzzy"
    return None, None, round(score_f, 2), "unmatched"


def build_provider_chain(
    primary: str | None = None,
    fallbacks: Sequence[str] | None = None,
    *,
    only_configured: bool = True,
) -> list[OCRProvider]:
    """Instantiate ordered OCR providers from env config or explicit names."""
    registry: dict[str, type[OCRProvider]] = {
        "gemini": GeminiOCRProvider,
        "groq": GroqOCRProvider,
        "mistral": MistralOCRProvider,
        "self_hosted": SelfHostedOCRProvider,
    }

    primary_name = (primary or os.getenv("OCR_PRIMARY_PROVIDER", "gemini")).strip().lower()
    if fallbacks is None:
        raw_fb = os.getenv("OCR_FALLBACK_PROVIDERS", "groq,mistral,self_hosted")
        fallback_names = [p.strip().lower() for p in raw_fb.split(",") if p.strip()]
    else:
        fallback_names = [p.strip().lower() for p in fallbacks if p.strip()]

    ordered_names: list[str] = []
    for name in [primary_name, *fallback_names]:
        if name and name not in ordered_names and name in registry:
            ordered_names.append(name)

    providers: list[OCRProvider] = []
    for name in ordered_names:
        instance = registry[name]()
        if not only_configured or instance.is_configured():
            providers.append(instance)
    return providers


def _postprocess_page_result(
    page_result: PageExtractionResult,
    prep_page: PreprocessedPage,
    roster: Union[Mapping[str, int], Sequence[str], None],
    fuzzy_threshold: float,
) -> PageExtractionResult:
    """Normalize codes/grades, verify morphological cell parity, and match roster."""
    page_result.module_code = normalize_module_code(
        page_result.raw_module_code or page_result.module_code
    )

    active_cells = [c for c in prep_page.detected_cells if not c.is_empty_slash]
    expected_count = prep_page.expected_row_count
    page_result.expected_row_count = expected_count

    if expected_count > 0:
        delta = len(page_result.rows) - expected_count
        page_result.parity_delta = delta
        page_result.cell_parity_ok = delta == 0
        if not page_result.cell_parity_ok:
            page_result.warnings.append(
                f"Page {prep_page.page_number}: cell-count parity mismatch "
                f"(extracted {len(page_result.rows)} rows vs {expected_count} bordered grid rows)."
            )
    else:
        page_result.cell_parity_ok = True
        page_result.parity_delta = 0

    if prep_page.warnings:
        page_result.warnings.extend(prep_page.warnings)

    can_pair_cells = len(active_cells) > 0 and len(active_cells) == len(page_result.rows)
    normalized_rows: list[ExtractedRow] = []

    for idx, row in enumerate(page_result.rows):
        norm_idx = normalize_index_number(row.raw_index or row.index_number)
        norm_grade = normalize_grade(row.raw_grade or row.grade)
        degree = infer_degree_from_index(norm_idx)
        matched_idx, student_id, match_score, match_status = match_roster_index(
            norm_idx, roster, threshold=fuzzy_threshold
        )

        reasons = list(row.review_reasons)
        needs_review = row.needs_review or (norm_grade == "INVALID")
        if norm_grade == "INVALID" and "Unrecognized or invalid grade" not in reasons:
            reasons.append("Unrecognized or invalid grade")

        if row.confidence < 0.8:
            needs_review = True
            reasons.append(f"Low OCR confidence ({row.confidence:.2f})")

        if match_status == "fuzzy":
            needs_review = True
            reasons.append(f"Fuzzy roster match to {matched_idx} ({match_score:.1f}%)")
        elif roster is not None and match_status == "unmatched":
            needs_review = True
            reasons.append("Index number not found in enrolled roster")

        ink_score = row.ink_anomaly_score
        cell_box = row.cell_box
        if can_pair_cells:
            cell_box = active_cells[idx]
            ink_score = cell_box.ink_anomaly_score
            if cell_box.needs_review:
                needs_review = True
                reasons.extend(cell_box.anomaly_reasons)

        normalized_rows.append(
            ExtractedRow(
                index_number=norm_idx,
                raw_index=row.raw_index or row.index_number,
                grade=norm_grade,
                raw_grade=row.raw_grade or row.grade,
                confidence=row.confidence,
                ink_anomaly_score=ink_score,
                needs_review=needs_review,
                review_reasons=reasons,
                inferred_degree=degree,
                matched_student_id=student_id,
                matched_index_number=matched_idx,
                match_score=match_score,
                match_status=match_status,
                page_number=prep_page.page_number,
                cell_box=cell_box,
            )
        )

    page_result.rows = normalized_rows
    return page_result


class OCRPipeline:
    """End-to-end hybrid OCR orchestrator for multi-page scanned result sheets."""

    def __init__(
        self,
        providers: Sequence[OCRProvider] | None = None,
        *,
        dpi: int = DEFAULT_DPI,
        max_pages: int | None = None,
        fuzzy_threshold: float = 85.0,
    ) -> None:
        self.providers = list(providers) if providers is not None else build_provider_chain()
        self.dpi = dpi
        self.max_pages = max_pages
        self.fuzzy_threshold = fuzzy_threshold

    async def process_document(
        self,
        source: Union[bytes, str, Path],
        *,
        roster: Union[Mapping[str, int], Sequence[str], None] = None,
    ) -> BatchExtractionResult:
        """Preprocess document, run OCR with provider fallback, and validate rows."""
        if not self.providers:
            raise OCRProviderError(
                "No OCR providers are configured. Set GEMINI_API_KEY, GROQ_API_KEY, "
                "MISTRAL_API_KEY, or SELF_HOSTED_OCR_URL."
            )

        preprocessed_pages = preprocess_document(
            source, dpi=self.dpi, max_pages=self.max_pages
        )

        page_results: list[PageExtractionResult] = []
        providers_tried: list[str] = []
        providers_used: list[str] = []
        batch_warnings: list[str] = []

        for prep_page in preprocessed_pages:
            last_error: Exception | None = None
            extracted: PageExtractionResult | None = None

            for provider in self.providers:
                if provider.name not in providers_tried:
                    providers_tried.append(provider.name)
                try:
                    extracted = await provider.extract_page(prep_page)
                    if provider.name not in providers_used:
                        providers_used.append(provider.name)
                    break
                except Exception as exc:
                    last_error = exc
                    batch_warnings.append(
                        f"Page {prep_page.page_number}: provider '{provider.name}' failed ({exc}); trying fallback."
                    )

            if extracted is None:
                raise OCRProviderError(
                    f"All OCR providers failed on page {prep_page.page_number}: {last_error}"
                )

            processed_page = _postprocess_page_result(
                extracted,
                prep_page,
                roster=roster,
                fuzzy_threshold=self.fuzzy_threshold,
            )
            page_results.append(processed_page)
            batch_warnings.extend(processed_page.warnings)

        # Aggregate header metadata from the first page that contains it.
        module_code = next((p.module_code for p in page_results if p.module_code), None)
        module_name = next((p.module_name for p in page_results if p.module_name), None)
        semester = next((p.semester for p in page_results if p.semester is not None), None)
        academic_year = next((p.academic_year for p in page_results if p.academic_year), None)

        merged_rows: list[ExtractedRow] = []
        for p in page_results:
            merged_rows.extend(p.rows)

        expected_total = sum(p.expected_row_count or 0 for p in page_results)
        parity_ok = all(p.cell_parity_ok for p in page_results)
        needs_review = (not parity_ok) or any(r.needs_review for r in merged_rows)

        return BatchExtractionResult(
            module_code=module_code,
            module_name=module_name,
            semester=semester,
            academic_year=academic_year,
            provider_used=", ".join(providers_used) if providers_used else self.providers[0].name,
            fallback_chain_tried=providers_tried,
            total_pages=len(page_results),
            total_rows=len(merged_rows),
            expected_total_rows=expected_total,
            cell_parity_ok=parity_ok,
            needs_review=needs_review,
            warnings=batch_warnings,
            pages=page_results,
            rows=merged_rows,
        )
