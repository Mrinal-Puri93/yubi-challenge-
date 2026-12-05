"""Secure policy file storage, PDF/TXT text extraction, and text cleaning."""

from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
from typing import Optional
import uuid

from fastapi import UploadFile, status
from pypdf import PdfReader

from app.core.config import Settings
from app.core.exceptions import AppException, BadRequestException, NotFoundException

ALLOWED_POLICY_EXTENSIONS = {".pdf", ".txt"}
CHUNK_READ_BYTES = 1024 * 1024  # 1 MiB


@dataclass(frozen=True)
class StoredPolicyFile:
    """Validated policy file stored safely on local disk."""

    original_filename: str
    stored_filename: str
    relative_path: str
    file_format: str
    file_size_bytes: int
    checksum_sha256: str


@dataclass(frozen=True)
class ExtractedPage:
    """Cleaned text extracted from a single document page or TXT file."""

    page_number: int
    text: str


def _sanitize_filename(filename: Optional[str]) -> str:
    base = Path(filename or "policy").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    return cleaned or "policy"


def _validate_policy_header(header: bytes, extension: str) -> bool:
    if not header:
        return False
    if extension == ".pdf":
        return header.lstrip().startswith(b"%PDF-")
    if extension == ".txt":
        # Reject null-byte binary payloads masquerading as .txt
        return b"\x00" not in header
    return False


async def save_uploaded_policy_file(
    upload: UploadFile,
    settings: Settings,
) -> StoredPolicyFile:
    """Validate extension, magic bytes, and size while streaming policy upload to disk."""
    raw_name = upload.filename or ""
    extension = Path(raw_name).suffix.lower()

    if extension not in ALLOWED_POLICY_EXTENSIONS:
        raise BadRequestException(
            "Unsupported policy document format. Allowed formats: PDF, TXT.",
            details={"allowed_formats": ["pdf", "txt"], "received": extension or None},
        )

    storage_dir = settings.resolved_policy_storage_path
    storage_dir.mkdir(parents=True, exist_ok=True)

    stored_filename = f"{uuid.uuid4().hex}{extension}"
    destination = (storage_dir / stored_filename).resolve()
    if not destination.is_relative_to(storage_dir):
        raise BadRequestException("Invalid policy storage destination path.")

    max_bytes = settings.max_policy_file_size_bytes
    total_bytes = 0
    header_checked = False
    sha256 = hashlib.sha256()

    try:
        with destination.open("wb") as buffer:
            while True:
                chunk = await upload.read(CHUNK_READ_BYTES)
                if not chunk:
                    break

                if not header_checked:
                    header_checked = True
                    if not _validate_policy_header(chunk[:1024], extension):
                        raise BadRequestException(
                            f"Uploaded file content is not a valid {extension.upper().lstrip('.')} document.",
                            details={"extension": extension},
                        )

                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise AppException(
                        f"Policy file exceeds maximum allowed size of {settings.max_policy_file_size_mb} MB.",
                        code="FILE_TOO_LARGE",
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        details={"max_size_mb": settings.max_policy_file_size_mb},
                    )

                sha256.update(chunk)
                buffer.write(chunk)

        if total_bytes == 0:
            raise BadRequestException("Uploaded policy file is empty.")
    except Exception:
        if destination.exists():
            destination.unlink(missing_ok=True)
        raise
    finally:
        await upload.close()

    return StoredPolicyFile(
        original_filename=_sanitize_filename(raw_name),
        stored_filename=stored_filename,
        relative_path=stored_filename,
        file_format=extension.lstrip("."),
        file_size_bytes=total_bytes,
        checksum_sha256=sha256.hexdigest(),
    )


def resolve_policy_file_path(relative_path: str, settings: Settings) -> Path:
    """Resolve stored policy file safely within POLICY_STORAGE_DIR."""
    storage_dir = settings.resolved_policy_storage_path
    candidate = (storage_dir / Path(relative_path).name).resolve()
    if not candidate.is_relative_to(storage_dir) or not candidate.is_file():
        raise NotFoundException("Stored policy document file could not be found.")
    return candidate


def clean_extracted_text(raw_text: str) -> str:
    """Normalize whitespace, line wraps, and control characters in extracted text."""
    if not raw_text:
        return ""

    # Normalize CRLF/CR to LF and strip non-printable control bytes (keep tab/newline)
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    # Rejoin hyphenated word breaks introduced by PDF column wrapping
    text = re.sub(r"([A-Za-z])-\n([A-Za-z])", r"\1\2", text)
    # Collapse horizontal spaces and excessive blank lines
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return "\n".join(line.strip() for line in text.splitlines()).strip()


def extract_policy_pages(file_path: Path, file_format: str) -> list[ExtractedPage]:
    """Extract and clean text pages from a PDF or TXT policy document."""
    fmt = file_format.lower().strip(".")
    pages: list[ExtractedPage] = []

    if fmt == "pdf":
        try:
            reader = PdfReader(str(file_path))
        except Exception as exc:
            raise BadRequestException(
                f"Unable to parse PDF file: {exc}",
                details={"file_format": "pdf"},
            ) from exc

        for idx, page in enumerate(reader.pages, start=1):
            raw = page.extract_text() or ""
            cleaned = clean_extracted_text(raw)
            if cleaned:
                pages.append(ExtractedPage(page_number=idx, text=cleaned))
    elif fmt == "txt":
        raw_bytes = file_path.read_bytes()
        try:
            decoded = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            decoded = raw_bytes.decode("latin-1")
        cleaned = clean_extracted_text(decoded)
        if cleaned:
            pages.append(ExtractedPage(page_number=1, text=cleaned))
    else:
        raise BadRequestException(f"Unsupported policy format '{file_format}'.")

    if not pages:
        raise BadRequestException(
            "No extractable text was found in the uploaded policy document."
        )

    return pages
