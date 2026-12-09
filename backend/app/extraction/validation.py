"""File upload validation.

Validates files before processing:
- extension + MIME magic bytes
- size limit
- page limit (PDFs)
- encrypted or corrupt files rejected with a clear error

Text inside uploaded documents is treated as data, never as instructions.
"""

from __future__ import annotations

import io
import os
from dataclasses import dataclass

import pypdf


ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".csv"}
MAX_UPLOAD_SIZE_MB = 25
MAX_PDF_PAGES = 50

# PDF magic bytes
PDF_MAGIC = b"%PDF"
# Image magic bytes
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"
CSV_MAGIC = b""


@dataclass
class ValidationResult:
    ok: bool
    reason: str | None = None
    mime_type: str | None = None
    size_bytes: int | None = None
    page_count: int | None = None


def detect_mime_type(content: bytes, filename: str) -> str:
    """Detect MIME type by magic bytes, falling back to extension."""
    if content.startswith(PDF_MAGIC):
        return "application/pdf"
    if content.startswith(PNG_MAGIC):
        return "image/png"
    if content.startswith(JPEG_MAGIC):
        return "image/jpeg"
    if content.startswith(CSV_MAGIC) and filename.lower().endswith(".csv"):
        return "text/csv"
    ext = os.path.splitext(filename)[1].lower()
    return {
        ".pdf": "application/pdf",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".csv": "text/csv",
    }.get(ext, "application/octet-stream")


def validate_file(
    filename: str,
    content: bytes,
    max_size_mb: int = MAX_UPLOAD_SIZE_MB,
    max_pages: int = MAX_PDF_PAGES,
) -> ValidationResult:
    """Validate an uploaded file.  Returns ValidationResult with ok=False on failure."""
    size_mb = len(content) / (1024 * 1024)

    if size_mb > max_size_mb:
        return ValidationResult(
            ok=False,
            reason=f"file too large ({size_mb:.1f} MB, max {max_size_mb} MB)",
            size_bytes=len(content),
        )

    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return ValidationResult(
            ok=False,
            reason=f"extension {ext} not allowed",
            size_bytes=len(content),
        )

    mime_type = detect_mime_type(content, filename)

    # PDF-specific validation: page count, encryption, corruption
    if mime_type == "application/pdf":
        try:
            reader = pypdf.PdfReader(io.BytesIO(content))
        except Exception as exc:  # noqa: BLE001
            return ValidationResult(
                ok=False,
                reason=f"corrupt or unreadable PDF: {exc}",
                mime_type=mime_type,
                size_bytes=len(content),
            )

        if reader.is_encrypted:
            return ValidationResult(
                ok=False,
                reason="encrypted PDFs are not supported",
                mime_type=mime_type,
                size_bytes=len(content),
            )

        page_count = len(reader.pages)
        if page_count > max_pages:
            return ValidationResult(
                ok=False,
                reason=f"PDF has {page_count} pages, max {max_pages} allowed",
                mime_type=mime_type,
                size_bytes=len(content),
                page_count=page_count,
            )

        return ValidationResult(
            ok=True,
            mime_type=mime_type,
            size_bytes=len(content),
            page_count=page_count,
        )

    # Images: just validate they look like real image files
    if mime_type in ("image/png", "image/jpeg"):
        if len(content) < 100:
            return ValidationResult(
                ok=False,
                reason="image file too small to be valid",
                mime_type=mime_type,
                size_bytes=len(content),
            )
        return ValidationResult(
            ok=True,
            mime_type=mime_type,
            size_bytes=len(content),
        )

    # CSV: basic sanity
    if mime_type == "text/csv":
        try:
            content.decode("utf-8")
        except UnicodeDecodeError:
            return ValidationResult(
                ok=False,
                reason="CSV is not valid UTF-8",
                mime_type=mime_type,
                size_bytes=len(content),
            )
        return ValidationResult(
            ok=True,
            mime_type=mime_type,
            size_bytes=len(content),
        )

    return ValidationResult(
        ok=False,
        reason=f"unsupported file type {mime_type}",
        mime_type=mime_type,
        size_bytes=len(content),
    )
