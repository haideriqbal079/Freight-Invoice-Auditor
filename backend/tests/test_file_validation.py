"""File upload validation stub."""


ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".csv"}
MAX_SIZE_MB = 25


def validate_file(filename: str, content: bytes, mime_type: str | None = None):
    """Stub validation: extension + size + magic mime check. Returns (ok, reason)."""
    import os

    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return False, f"extension {ext} not allowed"

    if len(content) > MAX_SIZE_MB * 1024 * 1024:
        return False, "file too large"

    # Magic-byte MIME sanity: PDFs start with %PDF
    if ext == ".pdf" and not content.startswith(b"%PDF"):
        return False, "PDF magic bytes missing"

    return True, "ok"


def test_validate_pdf_ok():
    ok, reason = validate_file("inv.pdf", b"%PDF-1.4 fake content")
    assert ok is True
    assert reason == "ok"


def test_validate_bad_extension():
    ok, reason = validate_file("inv.exe", b"MZ...")
    assert ok is False
    assert "extension" in reason


def test_validate_pdf_bad_magic():
    ok, reason = validate_file("inv.pdf", b"not a pdf")
    assert ok is False
