"""Speech-to-text transcription using Faster-Whisper and manual transcript parsing."""

from dataclasses import dataclass
from functools import lru_cache
import math
from pathlib import Path
import re
from typing import Any, Optional

import av
from faster_whisper import WhisperModel
import numpy as np

from app.core.config import Settings
from app.core.logging import get_logger
from app.schemas.call import TranscriptSegment

logger = get_logger(__name__)

SPEAKER_LINE_PATTERN = re.compile(
    r"^(?:\[(?P<start>\d+(?:\.\d+)?)\s*[-–]\s*(?P<end>\d+(?:\.\d+)?)\]\s*)?"
    r"(?:(?P<speaker>[A-Za-z][A-Za-z0-9 _-]{1,30}):\s+)?"
    r"(?P<text>.+)$"
)


@dataclass
class TranscriptionResult:
    """Normalized transcription output persisted in the database."""

    full_text: str
    language: Optional[str]
    language_probability: Optional[float]
    duration_seconds: Optional[float]
    segments: list[dict[str, Any]]
    model_name: str
    source: str
    word_count: int


@lru_cache(maxsize=4)
def _get_whisper_model(
    model_size: str,
    device: str,
    compute_type: str,
) -> WhisperModel:
    """Load and cache a Faster-Whisper model instance."""
    logger.info(
        "Loading Faster-Whisper model=%s device=%s compute_type=%s",
        model_size,
        device,
        compute_type,
    )
    return WhisperModel(model_size, device=device, compute_type=compute_type)


def _decode_audio_16k_mono(audio_path: Path) -> np.ndarray:
    """Decode WAV/MP3/M4A audio via PyAV into 16 kHz mono float32 PCM for Faster-Whisper."""
    resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
    chunks: list[np.ndarray] = []

    with av.open(str(audio_path), mode="r") as container:
        audio_stream = next((s for s in container.streams if s.type == "audio"), None)
        if audio_stream is None:
            raise ValueError("No audio stream found in uploaded file.")

        for frame in container.decode(audio_stream):
            resampled_frames = resampler.resample(frame)
            if not isinstance(resampled_frames, list):
                resampled_frames = [resampled_frames]
            for out_frame in resampled_frames:
                if out_frame is None:
                    continue
                arr = out_frame.to_ndarray().reshape(-1)
                chunks.append(arr)

        flushed = resampler.resample(None)
        if flushed:
            if not isinstance(flushed, list):
                flushed = [flushed]
            for out_frame in flushed:
                if out_frame is not None:
                    chunks.append(out_frame.to_ndarray().reshape(-1))

    if not chunks:
        return np.zeros(0, dtype=np.float32)

    pcm_s16 = np.concatenate(chunks)
    return pcm_s16.astype(np.float32) / 32768.0


def transcribe_audio_file(
    audio_path: Path,
    settings: Settings,
    *,
    language: Optional[str] = None,
    model_size: Optional[str] = None,
) -> TranscriptionResult:
    """Run Faster-Whisper speech-to-text on a local WAV, MP3, or M4A file."""
    chosen_model = model_size or settings.whisper_model_size
    model = _get_whisper_model(
        chosen_model,
        settings.whisper_device,
        settings.whisper_compute_type,
    )

    audio_samples = _decode_audio_16k_mono(audio_path)

    segments_iter, info = model.transcribe(
        audio_samples,
        language=language or None,
        vad_filter=settings.whisper_vad_filter,
        beam_size=5,
    )

    structured_segments: list[dict[str, Any]] = []
    text_parts: list[str] = []

    for idx, seg in enumerate(segments_iter):
        clean_text = (seg.text or "").strip()
        if not clean_text:
            continue

        confidence: Optional[float] = None
        if getattr(seg, "avg_logprob", None) is not None:
            confidence = round(min(1.0, max(0.0, math.exp(seg.avg_logprob))), 3)

        structured_segments.append(
            {
                "id": idx,
                "start": round(float(seg.start), 2),
                "end": round(float(seg.end), 2),
                "text": clean_text,
                "speaker": None,
                "confidence": confidence,
            }
        )
        text_parts.append(clean_text)

    full_text = " ".join(text_parts).strip()
    word_count = len(full_text.split()) if full_text else 0

    return TranscriptionResult(
        full_text=full_text,
        language=getattr(info, "language", language),
        language_probability=(
            round(float(info.language_probability), 4)
            if getattr(info, "language_probability", None) is not None
            else None
        ),
        duration_seconds=(
            round(float(info.duration), 2)
            if getattr(info, "duration", None) is not None
            else None
        ),
        segments=structured_segments,
        model_name=f"faster-whisper/{chosen_model}",
        source="faster_whisper",
        word_count=word_count,
    )


def parse_manual_transcript(
    *,
    manual_text: Optional[str] = None,
    segments: Optional[list[TranscriptSegment]] = None,
    language: Optional[str] = None,
) -> TranscriptionResult:
    """Normalize manually uploaded transcript text or structured segments."""
    if segments:
        segment_dicts = [seg.model_dump() for seg in segments]
        full_text = (manual_text or "").strip() or " ".join(
            seg.text.strip() for seg in segments if seg.text.strip()
        )
        duration = max((seg.end for seg in segments), default=0.0)
        return TranscriptionResult(
            full_text=full_text,
            language=language or "en",
            language_probability=1.0,
            duration_seconds=round(float(duration), 2) if duration > 0 else None,
            segments=segment_dicts,
            model_name="manual-input",
            source="manual",
            word_count=len(full_text.split()) if full_text else 0,
        )

    cleaned = (manual_text or "").strip()
    lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
    parsed_segments: list[dict[str, Any]] = []
    cursor_sec = 0.0

    for idx, line in enumerate(lines):
        match = SPEAKER_LINE_PATTERN.match(line)
        if not match:
            continue

        speaker = match.group("speaker")
        text = match.group("text").strip()
        start_raw = match.group("start")
        end_raw = match.group("end")

        if start_raw is not None and end_raw is not None:
            start = float(start_raw)
            end = max(start, float(end_raw))
            cursor_sec = end
        else:
            start = cursor_sec
            estimated_duration = max(1.5, round(len(text.split()) * 0.45, 2))
            end = round(start + estimated_duration, 2)
            cursor_sec = end

        parsed_segments.append(
            {
                "id": idx,
                "start": round(start, 2),
                "end": round(end, 2),
                "text": text,
                "speaker": speaker.strip() if speaker else None,
                "confidence": 1.0,
            }
        )

    duration_seconds = round(cursor_sec, 2) if parsed_segments else None
    return TranscriptionResult(
        full_text=cleaned,
        language=language or "en",
        language_probability=1.0,
        duration_seconds=duration_seconds,
        segments=parsed_segments,
        model_name="manual-input",
        source="manual",
        word_count=len(cleaned.split()) if cleaned else 0,
    )
