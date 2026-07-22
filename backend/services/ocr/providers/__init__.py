"""Pluggable OCR vision provider adapters."""

from services.ocr.providers.base import OCRProvider, OCRProviderError

__all__ = ["OCRProvider", "OCRProviderError"]
