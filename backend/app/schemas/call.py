"""Pydantic schemas for calls, audio uploads, transcription requests, and transcripts."""

from datetime import datetime
from typing import Any, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field, model_validator


CallStatus = Literal["pending", "processing", "completed", "failed"]


class TranscriptSegment(BaseModel):
    """Single timestamped transcript segment with optional speaker attribution."""

    id: int = Field(..., ge=0)
    start: float = Field(..., ge=0.0)
    end: float = Field(..., ge=0.0)
    text: str
    speaker: Optional[str] = None
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class TranscriptResponse(BaseModel):
    """Serialized transcript payload returned by API endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    call_id: uuid.UUID
    full_text: str
    language: Optional[str] = None
    language_probability: Optional[float] = None
    duration_seconds: Optional[float] = None
    segments: list[TranscriptSegment] = Field(default_factory=list)
    source: str
    model_name: Optional[str] = None
    word_count: int
    created_at: datetime
    updated_at: datetime


class CallResponse(BaseModel):
    """Serialized call metadata record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    agent_name: Optional[str] = None
    source_type: str
    original_filename: Optional[str] = None
    content_type: Optional[str] = None
    file_format: Optional[str] = None
    file_size_bytes: Optional[int] = None
    file_sha256: Optional[str] = None
    duration_seconds: Optional[float] = None
    language: Optional[str] = None
    status: CallStatus
    retention_expires_at: Optional[datetime] = None
    purged_at: Optional[datetime] = None
    error_message: Optional[str] = None
    metadata_json: Optional[dict[str, Any]] = None
    has_audio: bool = False
    has_transcript: bool = False
    created_at: datetime
    updated_at: datetime


class CallDetailResponse(CallResponse):
    """Call metadata paired with optional transcript."""

    transcript: Optional[TranscriptResponse] = None


class CallListResponse(BaseModel):
    """Paginated list of calls."""

    items: list[CallResponse]
    total: int
    limit: int
    offset: int


class TranscribeRequest(BaseModel):
    """Request payload for Faster-Whisper transcription or manual transcript upload."""

    call_id: Optional[uuid.UUID] = Field(
        default=None,
        description="Existing uploaded call ID to transcribe (or attach a manual transcript to).",
    )
    title: Optional[str] = Field(
        default=None,
        max_length=255,
        description="Title when creating a manual transcript call without audio upload.",
    )
    agent_name: Optional[str] = Field(
        default=None,
        max_length=120,
        description="Optional voice agent identifier.",
    )
    language: Optional[str] = Field(
        default=None,
        max_length=16,
        description="Optional ISO-639-1 language hint (e.g., 'en').",
    )
    model_size: Optional[str] = Field(
        default=None,
        max_length=32,
        description="Optional Whisper model override (tiny, base, small, medium).",
    )
    manual_text: Optional[str] = Field(
        default=None,
        description="Manual transcript text (supports optional 'Speaker: utterance' lines).",
    )
    segments: Optional[list[TranscriptSegment]] = Field(
        default=None,
        description="Optional pre-structured timestamped/speaker segments for manual transcripts.",
    )
    background: bool = Field(
        default=False,
        description="If true, schedule Faster-Whisper transcription in the background and return processing status.",
    )

    @model_validator(mode="after")
    def validate_target(self) -> "TranscribeRequest":
        if not self.call_id and not (self.manual_text and self.manual_text.strip()) and not self.segments:
            raise ValueError(
                "Provide either 'call_id' for audio transcription or 'manual_text'/'segments' for manual upload."
            )
        return self
