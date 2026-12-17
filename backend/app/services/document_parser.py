from __future__ import annotations

import hashlib
import io
import os
import re
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple

import pymupdf
from docx import Document as DocxDocument

from app.core.config import get_settings

ALLOWED_EXTENSIONS = {".pdf", ".docx"}
PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class DocumentValidationError(ValueError):
    """Raised when an uploaded file fails security, type, or size validation."""


class DocumentParsingError(RuntimeError):
    """Raised when a validated file cannot be parsed into readable text."""


@dataclass
class ParsedDocument:
    text: str
    page_count: int
    mime_type: str
    sha256_hash: str
    file_size: int


def sanitize_filename(filename: str) -> str:
    """Strip directory components and unsafe characters for display metadata only."""
    base = os.path.basename(filename or "resume")
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", base).strip()
    return cleaned[:200] or "resume"


def validate_and_hash_upload(filename: str, content: bytes) -> Tuple[str, str, str]:
    """Validate extension, size, magic bytes, and compute SHA-256 hash.

    Returns (safe_original_filename, detected_mime_type, sha256_hex).
    """
    settings = get_settings()
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise DocumentValidationError(
            f"Unsupported file format '{ext or 'unknown'}'. Only PDF and DOCX files are permitted."
        )

    if not content:
        raise DocumentValidationError("Uploaded file is empty.")

    if len(content) > settings.max_upload_size_bytes:
        raise DocumentValidationError(
            f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB."
        )

    if ext == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise DocumentValidationError("Invalid PDF file signature.")
        mime_type = PDF_MIME
    else:
        # DOCX is a ZIP container containing word/document.xml
        if not content.startswith(b"PK\x03\x04"):
            raise DocumentValidationError("Invalid DOCX file signature.")
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                names = set(zf.namelist())
                if "word/document.xml" not in names:
                    raise DocumentValidationError("Invalid DOCX archive: missing word/document.xml.")
        except zipfile.BadZipFile as exc:
            raise DocumentValidationError("Corrupted DOCX archive.") from exc
        mime_type = DOCX_MIME

    sha256_hex = hashlib.sha256(content).hexdigest()
    return safe_name, mime_type, sha256_hex


def save_secure_blob(content: bytes, extension: str) -> Tuple[str, str]:
    """Persist file bytes using a random UUID filename inside the configured upload directory.

    Prevents path traversal by ignoring user-supplied filenames on disk.
    """
    settings = get_settings()
    upload_root = Path(settings.UPLOAD_DIR).resolve()
    upload_root.mkdir(parents=True, exist_ok=True)

    ext = extension.lower() if extension.lower() in ALLOWED_EXTENSIONS else ".bin"
    stored_filename = f"{uuid.uuid4().hex}{ext}"
    target_path = (upload_root / stored_filename).resolve()

    if target_path.parent != upload_root:
        raise DocumentValidationError("Invalid storage path resolution.")

    target_path.write_bytes(content)
    return stored_filename, str(target_path)


def delete_stored_blob(file_path: Optional[str]) -> None:
    if not file_path:
        return
    try:
        settings = get_settings()
        upload_root = Path(settings.UPLOAD_DIR).resolve()
        candidate_path = Path(file_path).resolve()
        if candidate_path.parent == upload_root and candidate_path.exists():
            candidate_path.unlink()
    except OSError:
        pass


def parse_pdf_bytes(content: bytes) -> Tuple[str, int]:
    try:
        doc = pymupdf.open(stream=content, filetype="pdf")
    except Exception as exc:
        raise DocumentParsingError(f"Failed to open PDF document: {exc}") from exc

    try:
        if doc.needs_pass:
            raise DocumentParsingError("Encrypted or password-protected PDF files are not supported.")
        pages = []
        for page in doc:
            pages.append(page.get_text("text") or "")
        page_count = len(doc)
    finally:
        doc.close()

    full_text = _normalize_extracted_text("\n".join(pages))
    if len(full_text.strip()) < 20:
        raise DocumentParsingError(
            "PDF contains insufficient extractable text (scanned/image-only PDFs require OCR)."
        )
    return full_text, page_count


def parse_docx_bytes(content: bytes) -> Tuple[str, int]:
    try:
        doc = DocxDocument(io.BytesIO(content))
    except Exception as exc:
        raise DocumentParsingError(f"Failed to open DOCX document: {exc}") from exc

    chunks: list[str] = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            chunks.append(text)

    for table in doc.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                chunks.append(" | ".join(dict.fromkeys(row_cells)))

    full_text = _normalize_extracted_text("\n".join(chunks))
    if len(full_text.strip()) < 20:
        raise DocumentParsingError("DOCX document contains insufficient readable text.")

    approx_pages = max(1, (len(full_text) // 2800) + 1)
    return full_text, approx_pages


def extract_document_text(filename: str, content: bytes) -> ParsedDocument:
    safe_name, mime_type, sha256_hex = validate_and_hash_upload(filename, content)
    ext = Path(safe_name).suffix.lower()

    if ext == ".pdf":
        text, page_count = parse_pdf_bytes(content)
    else:
        text, page_count = parse_docx_bytes(content)

    return ParsedDocument(
        text=text,
        page_count=page_count,
        mime_type=mime_type,
        sha256_hash=sha256_hex,
        file_size=len(content),
    )


def _normalize_extracted_text(raw: str) -> str:
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
