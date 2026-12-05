"""Separate Celery worker task for Faster-Whisper speech-to-text transcription."""

import time
from typing import Optional
import uuid

from app.core.config import get_settings
from app.services import call_service
from app.workers.base_task import (
    TransientWorkerError,
    VoiceGuardBaseTask,
    get_worker_session,
)
from app.workers.celery_app import celery_app, compute_backoff_seconds


@celery_app.task(
    bind=True,
    base=VoiceGuardBaseTask,
    name="app.workers.transcription_tasks.transcribe_call_task",
    max_retries=3,
)
def transcribe_call_task(
    self: VoiceGuardBaseTask,
    *,
    call_id: str,
    language: Optional[str] = None,
    model_size: Optional[str] = None,
    task_job_id: Optional[str] = None,
) -> dict[str, object]:
    """Run Faster-Whisper audio transcription inside the dedicated transcription queue."""
    self.queue_name = "transcription"
    settings = get_settings()
    wait_ms = self.mark_started(
        task_job_id, str(self.request.id), self.request.retries + 1
    )
    started = time.perf_counter()

    db = get_worker_session()
    try:
        updated = call_service.execute_audio_transcription(
            db,
            uuid.UUID(call_id),
            settings,
            language=language,
            model_size=model_size,
        )
        processing_ms = (time.perf_counter() - started) * 1000.0
        result = {
            "call_id": str(updated.id),
            "status": updated.status,
            "word_count": updated.transcript.word_count if updated.transcript else 0,
        }
        self.mark_completed(
            task_job_id, str(self.request.id), result, processing_ms, wait_ms
        )
        return result
    except (TransientWorkerError, ConnectionError, TimeoutError, OSError) as exc:
        if self.request.retries < settings.celery_max_retries:
            countdown = (
                0
                if celery_app.conf.task_always_eager
                else compute_backoff_seconds(self.request.retries)
            )
            raise self.retry(exc=exc, countdown=countdown, max_retries=settings.celery_max_retries)
        raise
    finally:
        db.close()
