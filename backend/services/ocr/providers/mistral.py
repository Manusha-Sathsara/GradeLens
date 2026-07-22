"""Mistral OCR provider using ``httpx`` async client against ``/v1/ocr``."""

from __future__ import annotations

import base64
import json
import os
import re
from typing import Any

import httpx

from services.ocr.models import PageExtractionResult, PreprocessedPage
from services.ocr.providers.base import (
    OCRProvider,
    OCRProviderError,
    parse_provider_payload,
)

DEFAULT_MISTRAL_OCR_URL = "https://api.mistral.ai/v1/ocr"
DEFAULT_MISTRAL_OCR_MODEL = "mistral-ocr-latest"

_MODULE_CODE_RE = re.compile(
    r"\b((?:IS|CIS|SE|DS|APC|ICT)[-\s]?(?:EGP|EAP|EBP)?[-\s]?\d{4})\b",
    re.IGNORECASE,
)
_SEMESTER_RE = re.compile(
    r"\bSemester\s*[:\-]?\s*(VIII|VII|VI|IV|V|III|II|I|[1-8])\b",
    re.IGNORECASE,
)
_INDEX_RE = re.compile(r"\b(\d{2}[A-Z]{2,4}\d{3,5})\b", re.IGNORECASE)
_GRADE_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9])(A\+|A-|A|B\+|B-|B|C\+|C-|C|D\+|D|E|AB|HOLD|MEDICAL|ABSENT|WITHHELD|WH|MC)(?![A-Za-z0-9+\-])",
    re.IGNORECASE,
)
_ROMAN_MAP = {
    "I": 1,
    "II": 2,
    "III": 3,
    "IV": 4,
    "V": 5,
    "VI": 6,
    "VII": 7,
    "VIII": 8,
}


def _parse_mistral_markdown(markdown: str) -> dict[str, Any]:
    """Extract module header metadata and (index, grade) table rows from Mistral OCR markdown."""
    mod_match = _MODULE_CODE_RE.search(markdown)
    module_code = mod_match.group(1).upper().replace(" ", "") if mod_match else None

    semester: int | None = None
    sem_match = _SEMESTER_RE.search(markdown)
    if sem_match:
        token = sem_match.group(1).upper()
        semester = _ROMAN_MAP.get(token) or (int(token) if token.isdigit() else None)

    rows: list[dict[str, Any]] = []
    for raw_line in markdown.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        # Handle markdown table rows containing multiple side-by-side (index, grade) pairs.
        cells = [c.strip() for c in line.strip("|").split("|")] if "|" in line else [line]
        if len(cells) >= 2:
            idx = 0
            while idx < len(cells):
                idx_match = _INDEX_RE.search(cells[idx])
                if idx_match and idx + 1 < len(cells):
                    grade_match = _GRADE_TOKEN_RE.search(cells[idx + 1])
                    if grade_match:
                        rows.append(
                            {
                                "index_number": idx_match.group(1).upper(),
                                "grade": grade_match.group(1).upper(),
                                "confidence": 0.88,
                            }
                        )
                        idx += 2
                        continue
                idx += 1
        else:
            idx_match = _INDEX_RE.search(line)
            if idx_match:
                tail = line[idx_match.end() :]
                grade_match = _GRADE_TOKEN_RE.search(tail)
                if grade_match:
                    rows.append(
                        {
                            "index_number": idx_match.group(1).upper(),
                            "grade": grade_match.group(1).upper(),
                            "confidence": 0.85,
                        }
                    )

    return {
        "module_code": module_code,
        "semester": semester,
        "rows": rows,
    }


def parse_mistral_ocr_response(
    response_json: dict[str, Any],
    *,
    page_number: int,
    provider_name: str = "mistral",
) -> PageExtractionResult:
    """Parse Mistral ``/v1/ocr`` payload into ``PageExtractionResult``."""
    annotation = response_json.get("document_annotation")
    if isinstance(annotation, str) and annotation.strip():
        try:
            parsed_ann = json.loads(annotation)
            if isinstance(parsed_ann, dict) and "rows" in parsed_ann:
                return parse_provider_payload(
                    parsed_ann, page_number=page_number, provider_name=provider_name
                )
        except json.JSONDecodeError:
            pass
    elif isinstance(annotation, dict) and "rows" in annotation:
        return parse_provider_payload(
            annotation, page_number=page_number, provider_name=provider_name
        )

    pages = response_json.get("pages")
    if not isinstance(pages, list) or not pages:
        raise OCRProviderError(f"Mistral OCR returned no pages for page {page_number}")

    markdown_parts = [str(p.get("markdown") or "") for p in pages if isinstance(p, dict)]
    combined_md = "\n".join(markdown_parts)
    extracted = _parse_mistral_markdown(combined_md)
    return parse_provider_payload(
        extracted, page_number=page_number, provider_name=provider_name
    )


class MistralOCRProvider(OCRProvider):
    """Async Mistral OCR adapter using ``httpx``."""

    name = "mistral"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        endpoint_url: str | None = None,
        timeout_seconds: float = 45.0,
    ) -> None:
        self.api_key = api_key if api_key is not None else os.getenv("MISTRAL_API_KEY", "")
        self.model = model or os.getenv("MISTRAL_OCR_MODEL", DEFAULT_MISTRAL_OCR_MODEL)
        self.endpoint_url = endpoint_url or os.getenv(
            "MISTRAL_OCR_URL", DEFAULT_MISTRAL_OCR_URL
        )
        self.timeout_seconds = timeout_seconds

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    async def extract_page(self, page: PreprocessedPage) -> PageExtractionResult:
        if not self.is_configured():
            raise OCRProviderError("MISTRAL_API_KEY is not configured")

        b64_img = base64.b64encode(page.image_bytes).decode("ascii")
        body = {
            "model": self.model,
            "document": {
                "type": "image_url",
                "image_url": f"data:image/png;base64,{b64_img}",
            },
            "include_image_base64": False,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.post(self.endpoint_url, json=body, headers=headers)
        except httpx.HTTPError as exc:
            raise OCRProviderError(
                f"Mistral OCR HTTP error on page {page.page_number}: {exc}"
            ) from exc

        if resp.status_code >= 400:
            raise OCRProviderError(
                f"Mistral OCR returned HTTP {resp.status_code} on page {page.page_number}: {resp.text[:300]}"
            )

        return parse_mistral_ocr_response(
            resp.json(), page_number=page.page_number, provider_name=self.name
        )
