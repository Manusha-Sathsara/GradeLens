"""Groq OpenAI-compatible Vision OCR provider using ``httpx`` async client."""

from __future__ import annotations

import base64
import os

import httpx

from services.ocr.models import PageExtractionResult, PreprocessedPage
from services.ocr.providers.base import (
    OCRProvider,
    OCRProviderError,
    RESULT_SHEET_VISION_PROMPT,
    parse_provider_payload,
)

DEFAULT_GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_GROQ_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"


class GroqOCRProvider(OCRProvider):
    """OpenAI-compatible multimodal vision adapter for Groq."""

    name = "groq"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        endpoint_url: str | None = None,
        timeout_seconds: float = 45.0,
    ) -> None:
        self.api_key = api_key if api_key is not None else os.getenv("GROQ_API_KEY", "")
        self.model = model or os.getenv("GROQ_VISION_MODEL", DEFAULT_GROQ_MODEL)
        self.endpoint_url = endpoint_url or os.getenv("GROQ_API_URL", DEFAULT_GROQ_URL)
        self.timeout_seconds = timeout_seconds

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    async def extract_page(self, page: PreprocessedPage) -> PageExtractionResult:
        if not self.is_configured():
            raise OCRProviderError("GROQ_API_KEY is not configured")

        b64_img = base64.b64encode(page.image_bytes).decode("ascii")
        body = {
            "model": self.model,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": RESULT_SHEET_VISION_PROMPT},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{b64_img}"},
                        },
                    ],
                }
            ],
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.post(self.endpoint_url, json=body, headers=headers)
        except httpx.HTTPError as exc:
            raise OCRProviderError(f"Groq HTTP error on page {page.page_number}: {exc}") from exc

        if resp.status_code >= 400:
            raise OCRProviderError(
                f"Groq API returned HTTP {resp.status_code} on page {page.page_number}: {resp.text[:300]}"
            )

        data = resp.json()
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise OCRProviderError(
                f"Unexpected Groq response structure on page {page.page_number}"
            ) from exc

        return parse_provider_payload(
            content, page_number=page.page_number, provider_name=self.name
        )
