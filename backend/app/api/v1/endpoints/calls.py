"""Voice call audio upload, Faster-Whisper transcription, playback, and secure deletion endpoints."""

from typing import Optional
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException, NotFoundException
from app.core.security import AuthenticatedPrincipal, get_current_principal, record_security_audit, require_roles
from app.db.session import get_db
from app.schemas.call import (
    CallDetailResponse,
    CallListResponse,
    TranscribeRequest,
    TranscriptResponse,
)
from app.services import call_service
from app.services.storage_service import (
    resolve_audio_path,
    save_uploaded_audio,
    verify_audio_integrity,
)

router = APIRouter(prefix="/calls", tags=["Calls & Voice Processing"])


@router.post(
    "/upload",
    response_model=CallDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a voice call audio file",
    description="Validates WAV, MP3, or M4A audio files, computes SHA-256 digest, and persists metadata.",
)
async def upload_call_audio(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    agent_name: Optional[str] = Form(default=None),
    language: Optional[str] = Form(default=None),
    auto_transcribe: bool = Form(default=False),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    principal: AuthenticatedPrincipal = Depends(require_roles("admin", "operator")),
) -> CallDetailResponse:
    """Validate and store an uploaded audio file, optionally queuing Faster-Whisper transcription."""
    stored_file = await save_uploaded_audio(file, settings)
    call = call_service.create_uploaded_call(
        db,
        stored_file,
        title=title,
        agent_name=agent_name,
        language=language,
        retention_days=settings.audio_retention_days,
    )

    if auto_transcribe:
        call = call_service.mark_call_processing(db, call)
        if settings.use_celery_queue:
            from app.services import performance_service

            performance_service.dispatch_transcription_job(
                db, call.id, settings, language=language, model_size=None
            )
            db.refresh(call)
        else:
            background_tasks.add_task(
                call_service.run_background_transcription,
                call.id,
                settings,
                language,
                None,
            )

    record_security_audit(
        db,
        actor_username=principal.username,
        actor_role=principal.role,
        action="upload_call_audio",
        resource_type="call",
        resource_id=str(call.id),
        outcome="success",
        ip_address=request.client.host if request.client else None,
        details={"file_sha256": call.file_sha256, "format": call.file_format},
    )
    return call_service.serialize_call_detail(call)


@router.post(
    "/transcribe",
    response_model=CallDetailResponse,
    summary="Transcribe an uploaded audio call or save a manual transcript",
)
def transcribe_call(
    payload: TranscribeRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _principal: AuthenticatedPrincipal = Depends(require_roles("admin", "operator")),
) -> CallDetailResponse:
    """Trigger Faster-Whisper transcription or persist a manual transcript."""
    if payload.manual_text or payload.segments:
        call = call_service.save_manual_transcript(db, payload)
        return call_service.serialize_call_detail(call)

    call = call_service.get_call_or_404(db, payload.call_id)
    call = call_service.mark_call_processing(db, call)

    if payload.background:
        if settings.use_celery_queue:
            from app.services import performance_service

            performance_service.dispatch_transcription_job(
                db,
                call.id,
                settings,
                language=payload.language,
                model_size=payload.model_size,
            )
            db.refresh(call)
        else:
            background_tasks.add_task(
                call_service.run_background_transcription,
                call.id,
                settings,
                payload.language,
                payload.model_size,
            )
        return call_service.serialize_call_detail(call)

    updated = call_service.execute_audio_transcription(
        db,
        call.id,
        settings,
        language=payload.language,
        model_size=payload.model_size,
    )
    return call_service.serialize_call_detail(updated)


@router.get(
    "",
    response_model=CallListResponse,
    summary="List uploaded calls and manual transcripts",
)
def get_calls(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _principal: AuthenticatedPrincipal = Depends(get_current_principal),
) -> CallListResponse:
    """List calls stored in PostgreSQL with pagination and status filtering."""
    return call_service.list_calls(
        db,
        status=status_filter,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{call_id}",
    response_model=CallDetailResponse,
    summary="Get call metadata and optional transcript",
)
def get_call_detail(
    call_id: uuid.UUID,
    db: Session = Depends(get_db),
    _principal: AuthenticatedPrincipal = Depends(get_current_principal),
) -> CallDetailResponse:
    """Return full call metadata and nested transcript if available."""
    call = call_service.get_call_or_404(db, call_id)
    return call_service.serialize_call_detail(call)


@router.get(
    "/{call_id}/transcript",
    response_model=TranscriptResponse,
    summary="Get transcript for a specific call",
)
def get_call_transcript(
    call_id: uuid.UUID,
    db: Session = Depends(get_db),
    _principal: AuthenticatedPrincipal = Depends(get_current_principal),
) -> TranscriptResponse:
    """Return the persisted transcript and segments for a call."""
    call = call_service.get_call_or_404(db, call_id)
    if call.transcript is None:
        raise NotFoundException(
            f"Transcript for call '{call_id}' is not available yet (status: {call.status})."
        )
    return TranscriptResponse.model_validate(call.transcript)


@router.get(
    "/{call_id}/audio",
    summary="Stream uploaded audio for playback",
)
def stream_call_audio(
    call_id: uuid.UUID,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _principal: AuthenticatedPrincipal = Depends(get_current_principal),
) -> FileResponse:
    """Verify integrity and stream stored audio file with no-store cache headers."""
    call = call_service.get_call_or_404(db, call_id)
    if not call.storage_path:
        raise NotFoundException(f"Call '{call_id}' does not have an audio file.")
    audio_path = resolve_audio_path(call.storage_path, settings)
    if not verify_audio_integrity(audio_path, call.file_sha256):
        raise AppException(
            "Stored audio failed SHA-256 integrity verification.",
            code="AUDIO_INTEGRITY_ERROR",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    return FileResponse(
        path=audio_path,
        media_type=call.content_type or "application/octet-stream",
        filename=call.original_filename or audio_path.name,
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete(
    "/{call_id}",
    summary="Delete a call record and securely unlink its audio file",
)
def delete_call(
    call_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    principal: AuthenticatedPrincipal = Depends(require_roles("admin", "operator")),
) -> dict[str, object]:
    """Delete call metadata and associated stored audio binary."""
    deleted_file = call_service.delete_call_and_audio(db, call_id, settings)
    record_security_audit(
        db,
        actor_username=principal.username,
        actor_role=principal.role,
        action="delete_call",
        resource_type="call",
        resource_id=str(call_id),
        outcome="success",
        ip_address=request.client.host if request.client else None,
        details={"deleted_audio_file": deleted_file},
    )
    return {"call_id": str(call_id), "deleted_audio_file": deleted_file, "status": "deleted"}
