"""Self-hosted OCR microservice adapter (PaddleOCR / Surya ``ocr-worker``)."""

from __future__ import annotations

import os

import httpx

from services.ocr.models import PageExtractionResult, PreprocessedPage
from services.ocr.providers.base import (
    OCRProvider,
    OCRProviderError,
    parse_provider_payload,
)


class SelfHostedOCRProvider(OCRProvider):
    """Async ``httpx`` adapter calling the standalone ``ocr-worker`` FastAPI service."""

    name = "self_hosted"

    def __init__(
        self,
        base_url: str | None = None,
        bearer_token: str | None = None,
        timeout_seconds: float = 90.0,
    ) -> None:
        raw_url = base_url if base_url is not None else os.getenv("SELF_HOSTED_OCR_URL", "")
        self.base_url = raw_url.rstrip("/")
        self.bearer_token = (
            bearer_token
            if bearer_token is not None
            else os.getenv("SELF_HOSTED_OCR_TOKEN", "")
        )
        self.timeout_seconds = timeout_seconds

    def is_configured(self) -> bool:
        return bool(self.base_url)

    async def extract_page(self, page: PreprocessedPage) -> PageExtractionResult:
        if not self.is_configured():
            raise OCRProviderError("SELF_HOSTED_OCR_URL is not configured")

        endpoint = f"{self.base_url}/ocr/extract"
        headers: dict[str, str] = {}
        if self.bearer_token:
            headers["Authorization"] = f"Bearer {self.bearer_token}"

        files = {
            "file": (f"page_{page.page_number}.png", page.image_bytes, "image/png"),
        }
        data = {"page_number": str(page.page_number)}

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.post(endpoint, files=files, data=data, headers=headers)
        except httpx.HTTPError as exc:
            raise OCRProviderError(
                f"Self-hosted OCR worker error on page {page.page_number}: {exc}"
            ) from exc

        if resp.status_code >= 400:
            raise OCRProviderError(
                f"Self-hosted OCR worker returned HTTP {resp.status_code} on page {page.page_number}: {resp.text[:300]}"
            )

        return parse_provider_payload(
            resp.json(), page_number=page.page_number, provider_name=self.name
        )
