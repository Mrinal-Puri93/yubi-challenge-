"""Call and Transcript database orchestration service."""

from datetime import datetime, timedelta, timezone
from typing import Optional
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings, get_settings
from app.core.exceptions import (
    BadRequestException,
    NotFoundException,
    TranscriptionException,
)
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.call import Call, Transcript
from app.schemas.call import (
    CallDetailResponse,
    CallListResponse,
    CallResponse,
    TranscribeRequest,
    TranscriptResponse,
)
from app.services.storage_service import (
    StoredAudioFile,
    delete_stored_audio,
    resolve_audio_path,
)
from app.services.transcription_service import (
    TranscriptionResult,
    parse_manual_transcript,
    transcribe_audio_file,
)

logger = get_logger(__name__)


def serialize_call(call: Call) -> CallResponse:
    """Convert a Call ORM entity to CallResponse."""
    return CallResponse(
        id=call.id,
        title=call.title,
        agent_name=call.agent_name,
        source_type=call.source_type,
        original_filename=call.original_filename,
        content_type=call.content_type,
        file_format=call.file_format,
        file_size_bytes=call.file_size_bytes,
        file_sha256=call.file_sha256,
        duration_seconds=call.duration_seconds,
        language=call.language,
        status=call.status,
        retention_expires_at=call.retention_expires_at,
        purged_at=call.purged_at,
        error_message=call.error_message,
        metadata_json=call.metadata_json,
        has_audio=bool(call.storage_path),
        has_transcript=call.transcript is not None,
        created_at=call.created_at,
        updated_at=call.updated_at,
    )


def serialize_call_detail(call: Call) -> CallDetailResponse:
    """Convert a Call ORM entity with optional Transcript to CallDetailResponse."""
    base = serialize_call(call)
    transcript_payload = (
        TranscriptResponse.model_validate(call.transcript)
        if call.transcript is not None
        else None
    )
    return CallDetailResponse(
        **base.model_dump(),
        transcript=transcript_payload,
    )


def create_uploaded_call(
    db: Session,
    stored_file: StoredAudioFile,
    *,
    title: Optional[str] = None,
    agent_name: Optional[str] = None,
    language: Optional[str] = None,
    retention_days: Optional[int] = None,
) -> Call:
    """Persist an uploaded audio call record in pending status with integrity hash and retention TTL."""
    cfg = get_settings()
    ttl_days = cfg.audio_retention_days if retention_days is None else retention_days
    expires_at = datetime.now(timezone.utc) + timedelta(days=max(1, ttl_days))
    call = Call(
        title=(title or "").strip() or stored_file.original_filename,
        agent_name=(agent_name or "").strip() or None,
        source_type="audio_upload",
        original_filename=stored_file.original_filename,
        stored_filename=stored_file.stored_filename,
        storage_path=stored_file.relative_path,
        content_type=stored_file.content_type,
        file_format=stored_file.file_format,
        file_size_bytes=stored_file.file_size_bytes,
        file_sha256=stored_file.file_sha256,
        language=(language or "").strip() or None,
        status="pending",
        retention_expires_at=expires_at,
    )
    db.add(call)
    db.commit()
    db.refresh(call)
    return call


def _upsert_transcript(db: Session, call: Call, result: TranscriptionResult) -> Call:
    """Save or replace the Transcript for a Call and mark the Call completed."""
    if call.transcript is None:
        transcript = Transcript(
            call_id=call.id,
            full_text=result.full_text,
            language=result.language,
            language_probability=result.language_probability,
            duration_seconds=result.duration_seconds,
            segments=result.segments,
            source=result.source,
            model_name=result.model_name,
            word_count=result.word_count,
        )
        db.add(transcript)
    else:
        call.transcript.full_text = result.full_text
        call.transcript.language = result.language
        call.transcript.language_probability = result.language_probability
        call.transcript.duration_seconds = result.duration_seconds
        call.transcript.segments = result.segments
        call.transcript.source = result.source
        call.transcript.model_name = result.model_name
        call.transcript.word_count = result.word_count

    call.status = "completed"
    call.error_message = None
    call.language = result.language or call.language
    call.duration_seconds = result.duration_seconds or call.duration_seconds
    call.metadata_json = {
        **(call.metadata_json or {}),
        "model_name": result.model_name,
        "language_probability": result.language_probability,
        "segment_count": len(result.segments),
        "word_count": result.word_count,
    }

    db.commit()
    db.refresh(call)
    return call


def save_manual_transcript(db: Session, payload: TranscribeRequest) -> Call:
    """Create or update a call using manually submitted transcript text/segments."""
    result = parse_manual_transcript(
        manual_text=payload.manual_text,
        segments=payload.segments,
        language=payload.language,
    )

    if payload.call_id:
        call = get_call_or_404(db, payload.call_id)
    else:
        call = Call(
            title=(payload.title or "").strip() or "Manual Transcript Entry",
            agent_name=(payload.agent_name or "").strip() or None,
            source_type="manual_transcript",
            file_format="txt",
            language=result.language,
            status="processing",
        )
        db.add(call)
        db.flush()

    return _upsert_transcript(db, call, result)


def mark_call_processing(db: Session, call: Call) -> Call:
    """Transition a call to processing status prior to Faster-Whisper execution."""
    if not call.storage_path:
        raise BadRequestException("This call does not have an uploaded audio file to transcribe.")
    call.status = "processing"
    call.error_message = None
    db.commit()
    db.refresh(call)
    return call


def execute_audio_transcription(
    db: Session,
    call_id: uuid.UUID,
    settings: Settings,
    *,
    language: Optional[str] = None,
    model_size: Optional[str] = None,
) -> Call:
    """Run Faster-Whisper transcription for a call and persist transcript or failure."""
    call = get_call_or_404(db, call_id)
    if not call.storage_path:
        raise BadRequestException("Cannot transcribe a call without an uploaded audio file.")

    try:
        audio_path = resolve_audio_path(call.storage_path, settings)
        result = transcribe_audio_file(
            audio_path,
            settings,
            language=language or call.language,
            model_size=model_size,
        )
        return _upsert_transcript(db, call, result)
    except Exception as exc:
        logger.exception("Transcription failed for call_id=%s: %s", call_id, exc)
        call.status = "failed"
        call.error_message = str(exc)
        db.commit()
        db.refresh(call)
        raise TranscriptionException(
            f"Transcription failed for call '{call_id}': {exc}",
            details={"call_id": str(call_id)},
        ) from exc


def run_background_transcription(
    call_id: uuid.UUID,
    settings: Settings,
    language: Optional[str] = None,
    model_size: Optional[str] = None,
) -> None:
    """Background worker entrypoint using an isolated database session."""
    db = SessionLocal()
    try:
        execute_audio_transcription(
            db,
            call_id,
            settings,
            language=language,
            model_size=model_size,
        )
    except Exception:
        # Failure status and error_message are already persisted by execute_audio_transcription.
        pass
    finally:
        db.close()


def get_call_or_404(db: Session, call_id: uuid.UUID) -> Call:
    """Fetch a Call with its Transcript or raise NotFoundException."""
    stmt = (
        select(Call)
        .options(joinedload(Call.transcript))
        .where(Call.id == call_id)
    )
    call = db.scalar(stmt)
    if call is None:
        raise NotFoundException(f"Call '{call_id}' not found.")
    return call


def list_calls(
    db: Session,
    *,
    status: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
) -> CallListResponse:
    """Return paginated calls ordered newest first with optional status and text filters."""
    conditions = []
    if status and status != "all":
        conditions.append(Call.status == status)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(
            or_(
                Call.title.ilike(pattern),
                Call.original_filename.ilike(pattern),
                Call.agent_name.ilike(pattern),
            )
        )

    count_stmt = select(func.count(Call.id)).where(*conditions)
    total = int(db.scalar(count_stmt) or 0)

    items_stmt = (
        select(Call)
        .options(joinedload(Call.transcript))
        .where(*conditions)
        .order_by(Call.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = list(db.scalars(items_stmt).unique().all())

    return CallListResponse(
        items=[serialize_call(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def delete_call_and_audio(
    db: Session, call_id: uuid.UUID, settings: Settings
) -> bool:
    """Delete a call record from PostgreSQL and securely unlink its audio file."""
    call = get_call_or_404(db, call_id)
    deleted_file = False
    if call.storage_path:
        deleted_file = delete_stored_audio(call.storage_path, settings)
    db.delete(call)
    db.commit()
    return deleted_file
