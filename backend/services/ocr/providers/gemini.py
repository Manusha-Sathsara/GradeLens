"""Google Gemini OCR vision provider using the modern ``google-genai`` SDK."""

from __future__ import annotations

import os
from typing import Optional

from pydantic import BaseModel, Field

from services.ocr.models import PageExtractionResult, PreprocessedPage
from services.ocr.providers.base import (
    OCRProvider,
    OCRProviderError,
    RESULT_SHEET_VISION_PROMPT,
    parse_provider_payload,
)


class _GeminiRowSchema(BaseModel):
    index_number: str
    grade: str
    confidence: float = Field(default=0.95, ge=0.0, le=1.0)
    notes: str = ""


class _GeminiSheetSchema(BaseModel):
    module_code: Optional[str] = None
    module_name: Optional[str] = None
    semester: Optional[int] = None
    academic_year: Optional[str] = None
    rows: list[_GeminiRowSchema] = Field(default_factory=list)


class GeminiOCRProvider(OCRProvider):
    """Structured JSON OCR extraction using Google Gemini via ``google-genai``."""

    name = "gemini"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float = 60.0,
    ) -> None:
        self.api_key = api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        self.timeout_seconds = timeout_seconds

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    async def extract_page(self, page: PreprocessedPage) -> PageExtractionResult:
        if not self.is_configured():
            raise OCRProviderError("GEMINI_API_KEY is not configured")

        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:  # pragma: no cover
            raise OCRProviderError("google-genai package is not installed") from exc

        client = genai.Client(api_key=self.api_key)
        image_part = types.Part.from_bytes(data=page.image_bytes, mime_type="image/png")
        config = types.GenerateContentConfig(
            temperature=0.0,
            response_mime_type="application/json",
            response_schema=_GeminiSheetSchema,
        )

        try:
            response = await client.aio.models.generate_content(
                model=self.model,
                contents=[RESULT_SHEET_VISION_PROMPT, image_part],
                config=config,
            )
        except Exception as exc:
            raise OCRProviderError(f"Gemini request failed on page {page.page_number}: {exc}") from exc

        parsed = getattr(response, "parsed", None)
        if parsed is not None:
            payload = parsed.model_dump() if hasattr(parsed, "model_dump") else parsed
            return parse_provider_payload(
                payload, page_number=page.page_number, provider_name=self.name
            )

        text = getattr(response, "text", None)
        if not text:
            raise OCRProviderError(f"Gemini returned empty response on page {page.page_number}")

        return parse_provider_payload(
            text, page_number=page.page_number, provider_name=self.name
        )
