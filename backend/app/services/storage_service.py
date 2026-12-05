"""Secure local audio file validation and storage utilities."""

from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
from typing import Optional
import uuid

from fastapi import UploadFile, status

from app.core.config import Settings
from app.core.exceptions import AppException, BadRequestException, NotFoundException

ALLOWED_EXTENSIONS: dict[str, str] = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
}

CHUNK_SIZE_BYTES = 1024 * 1024  # 1 MiB


@dataclass(frozen=True)
class StoredAudioFile:
    """Metadata describing a validated and persisted local audio file."""

    original_filename: str
    stored_filename: str
    relative_path: str
    file_format: str
    content_type: str
    file_size_bytes: int
    file_sha256: str


def _sanitize_filename(filename: Optional[str] = None) -> str:
    base = Path(filename or "audio").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    return cleaned or "audio"


def _validate_magic_bytes(header: bytes, extension: str) -> bool:
    """Verify file magic header matches the declared audio extension."""
    if len(header) < 12:
        return False

    if extension == ".wav":
        return header[:4] == b"RIFF" and header[8:12] == b"WAVE"

    if extension == ".mp3":
        if header[:3] == b"ID3":
            return True
        # MPEG audio frame sync: 11 set bits (0xFF followed by 0xE0 mask)
        return header[0] == 0xFF and (header[1] & 0xE0) == 0xE0

    if extension == ".m4a":
        # ISO Base Media File Format container ('ftyp' box at bytes 4..8)
        return header[4:8] == b"ftyp"

    return False


async def save_uploaded_audio(
    upload: UploadFile,
    settings: Settings,
) -> StoredAudioFile:
    """Validate format, magic bytes, and size while streaming an audio upload to disk."""
    raw_name = upload.filename or ""
    extension = Path(raw_name).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise BadRequestException(
            "Unsupported audio file format. Allowed formats: WAV, MP3, M4A.",
            details={"allowed_formats": ["wav", "mp3", "m4a"], "received": extension or None},
        )

    storage_dir = settings.resolved_audio_storage_path
    storage_dir.mkdir(parents=True, exist_ok=True)

    stored_filename = f"{uuid.uuid4().hex}{extension}"
    destination = (storage_dir / stored_filename).resolve()
    if not destination.is_relative_to(storage_dir):
        raise BadRequestException("Invalid storage destination path.")

    max_bytes = settings.max_audio_file_size_bytes
    total_bytes = 0
    header_bytes = b""
    hasher = hashlib.sha256()

    try:
        with destination.open("wb") as buffer:
            while True:
                chunk = await upload.read(CHUNK_SIZE_BYTES)
                if not chunk:
                    break

                if not header_bytes:
                    header_bytes = chunk[:32]
                    if not _validate_magic_bytes(header_bytes, extension):
                        raise BadRequestException(
                            f"File content does not match valid {extension.upper().lstrip('.')} audio data.",
                            details={"extension": extension},
                        )

                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise AppException(
                        f"Audio file exceeds maximum allowed size of {settings.max_audio_file_size_mb} MB.",
                        code="FILE_TOO_LARGE",
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        details={"max_size_mb": settings.max_audio_file_size_mb},
                    )

                hasher.update(chunk)
                buffer.write(chunk)

        if total_bytes == 0:
            raise BadRequestException("Uploaded audio file is empty.")

    except Exception:
        if destination.exists():
            destination.unlink(missing_ok=True)
        raise
    finally:
        await upload.close()

    return StoredAudioFile(
        original_filename=_sanitize_filename(raw_name),
        stored_filename=stored_filename,
        relative_path=stored_filename,
        file_format=extension.lstrip("."),
        content_type=ALLOWED_EXTENSIONS[extension],
        file_size_bytes=total_bytes,
        file_sha256=hasher.hexdigest(),
    )


def resolve_audio_path(relative_path: str, settings: Settings) -> Path:
    """Resolve a stored relative audio filename safely within AUDIO_STORAGE_DIR."""
    storage_dir = settings.resolved_audio_storage_path
    candidate = (storage_dir / Path(relative_path).name).resolve()
    if not candidate.is_relative_to(storage_dir) or not candidate.is_file():
        raise NotFoundException("Stored audio file could not be found.")
    return candidate


def verify_audio_integrity(file_path: Path, expected_sha256: Optional[str]) -> bool:
    """Verify stored audio binary SHA-256 digest when present."""
    if not expected_sha256:
        return True
    hasher = hashlib.sha256()
    with file_path.open("rb") as fh:
        while chunk := fh.read(CHUNK_SIZE_BYTES):
            hasher.update(chunk)
    return hasher.hexdigest() == expected_sha256


def delete_stored_audio(relative_path: str, settings: Settings) -> bool:
    """Safely delete a stored audio file inside AUDIO_STORAGE_DIR."""
    storage_dir = settings.resolved_audio_storage_path
    candidate = (storage_dir / Path(relative_path).name).resolve()
    if not candidate.is_relative_to(storage_dir) or not candidate.is_file():
        return False
    candidate.unlink(missing_ok=True)
    return True
