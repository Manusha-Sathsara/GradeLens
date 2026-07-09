"""File upload validation using magic-byte signatures and size caps."""
from dataclasses import dataclass
from typing import Iterable, Optional, Tuple

from fastapi import HTTPException, UploadFile, status

from core.config import get_settings

PDF_MAGIC = b"%PDF-"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"

ALLOWED_SIGNATURES: Tuple[Tuple[bytes, str, str], ...] = (
    (PDF_MAGIC, "application/pdf", ".pdf"),
    (PNG_MAGIC, "image/png", ".png"),
    (JPEG_MAGIC, "image/jpeg", ".jpg"),
)


@dataclass(frozen=True)
class ValidatedFile:
    filename: str
    content_type: str
    extension: str
    size_bytes: int
    data: bytes


def detect_magic_mime(data: bytes) -> Optional[Tuple[str, str]]:
    """Return (mime_type, extension) if bytes match PDF, PNG, or JPEG magic header."""
    for signature, mime, ext in ALLOWED_SIGNATURES:
        if data.startswith(signature):
            return mime, ext
    return None


def validate_upload_bytes(
    data: bytes,
    *,
    filename: str = "upload",
    allowed_mimes: Iterable[str] = ("application/pdf", "image/png", "image/jpeg"),
    max_bytes: Optional[int] = None,
) -> ValidatedFile:
    """Validate file bytes against size limits and magic-byte signatures."""
    settings = get_settings()
    limit = max_bytes if max_bytes is not None else settings.max_pdf_upload_bytes

    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty",
        )

    if len(data) > limit:
        max_mb = round(limit / (1024 * 1024), 2)
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {max_mb} MB",
        )

    detected = detect_magic_mime(data)
    if not detected:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported file format. Only valid PDF, PNG, and JPEG files are accepted",
        )

    mime, ext = detected
    allowed_set = set(allowed_mimes)
    if mime not in allowed_set:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"File type '{mime}' is not allowed for this endpoint",
        )

    return ValidatedFile(
        filename=filename or f"upload{ext}",
        content_type=mime,
        extension=ext,
        size_bytes=len(data),
        data=data,
    )


async def validate_upload_file(
    upload: UploadFile,
    *,
    allowed_mimes: Iterable[str] = ("application/pdf", "image/png", "image/jpeg"),
    max_bytes: Optional[int] = None,
) -> ValidatedFile:
    """Read an UploadFile safely (bounded by limit + 1 byte) and validate magic bytes."""
    settings = get_settings()
    limit = max_bytes if max_bytes is not None else settings.max_pdf_upload_bytes
    data = await upload.read(limit + 1)
    return validate_upload_bytes(
        data,
        filename=upload.filename or "upload",
        allowed_mimes=allowed_mimes,
        max_bytes=limit,
    )
