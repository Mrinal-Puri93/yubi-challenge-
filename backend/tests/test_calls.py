"""Automated tests for Phase 2 voice upload, transcription, and transcript endpoints."""

import io
import struct
import wave

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.services import call_service
from app.services.transcription_service import TranscriptionResult


def _build_wav_bytes(duration_sec: float = 0.25, sample_rate: int = 16000) -> bytes:
    """Generate a valid silent PCM WAV byte payload."""
    buf = io.BytesIO()
    num_frames = int(duration_sec * sample_rate)
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack("<" + "h" * num_frames, *([0] * num_frames)))
    return buf.getvalue()


def test_upload_wav_mp3_m4a_and_audio_playback(client: TestClient, test_settings: Settings) -> None:
    wav_data = _build_wav_bytes()
    mp3_data = b"ID3\x03\x00\x00\x00\x00\x00\x10" + b"\xff\xfb\x90\x00" + b"\x00" * 64
    m4a_data = b"\x00\x00\x00\x20ftypM4A \x00\x00\x00\x00M4A isom" + b"\x00" * 64

    for filename, payload, expected_fmt in [
        ("sample.wav", wav_data, "wav"),
        ("sample.mp3", mp3_data, "mp3"),
        ("sample.m4a", m4a_data, "m4a"),
    ]:
        res = client.post(
            "/api/v1/calls/upload",
            files={"file": (filename, payload, "application/octet-stream")},
            data={"title": f"Call {expected_fmt}", "agent_name": "VG-Support-Alpha"},
        )
        assert res.status_code == 201
        body = res.json()
        assert body["status"] == "pending"
        assert body["file_format"] == expected_fmt
        assert body["has_audio"] is True
        assert body["has_transcript"] is False

        # Verify audio streaming works
        audio_res = client.get(f"/api/v1/calls/{body['id']}/audio")
        assert audio_res.status_code == 200
        assert audio_res.content == payload

    stored_files = list(test_settings.resolved_audio_storage_path.iterdir())
    assert len(stored_files) == 3


def test_reject_invalid_format_magic_bytes_and_oversize(
    client: TestClient, test_settings: Settings
) -> None:
    # Unsupported extension
    bad_ext = client.post(
        "/api/v1/calls/upload",
        files={"file": ("malware.exe", b"MZ\x90\x00" + b"\x00" * 20, "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Spoofed .wav extension with non-WAV header
    bad_magic = client.post(
        "/api/v1/calls/upload",
        files={"file": ("fake.wav", b"NOT_A_WAV_HEADER_1234", "audio/wav")},
    )
    assert bad_magic.status_code == 400

    # Oversize (> 1 MB configured in test_settings)
    oversize_payload = b"RIFF\x00\x00\x00\x00WAVE" + b"\x00" * (1024 * 1024 + 128)
    too_big = client.post(
        "/api/v1/calls/upload",
        files={"file": ("huge.wav", oversize_payload, "audio/wav")},
    )
    assert too_big.status_code == 413

    assert list(test_settings.resolved_audio_storage_path.iterdir()) == []


def test_transcribe_uploaded_audio_and_fetch_transcript(
    client: TestClient, monkeypatch
) -> None:
    def fake_transcribe(audio_path, settings, *, language=None, model_size=None):
        assert audio_path.exists()
        return TranscriptionResult(
            full_text="Hello, please verify my account refund.",
            language=language or "en",
            language_probability=0.992,
            duration_seconds=3.4,
            segments=[
                {
                    "id": 0,
                    "start": 0.0,
                    "end": 3.4,
                    "text": "Hello, please verify my account refund.",
                    "speaker": None,
                    "confidence": 0.94,
                }
            ],
            model_name="faster-whisper/tiny",
            source="faster_whisper",
            word_count=6,
        )

    monkeypatch.setattr(call_service, "transcribe_audio_file", fake_transcribe)

    upload_res = client.post(
        "/api/v1/calls/upload",
        files={"file": ("refund_call.wav", _build_wav_bytes(), "audio/wav")},
        data={"title": "Refund Inquiry", "agent_name": "VG-Billing-Assist"},
    )
    assert upload_res.status_code == 201
    call_id = upload_res.json()["id"]

    tr_res = client.post(
        "/api/v1/calls/transcribe",
        json={"call_id": call_id, "language": "en"},
    )
    assert tr_res.status_code == 200
    tr_body = tr_res.json()
    assert tr_body["status"] == "completed"
    assert tr_body["has_transcript"] is True
    assert tr_body["transcript"]["full_text"] == "Hello, please verify my account refund."
    assert len(tr_body["transcript"]["segments"]) == 1

    # Verify GET /calls, GET /calls/{id}, GET /calls/{id}/transcript
    list_res = client.get("/api/v1/calls?status=completed")
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 1

    detail_res = client.get(f"/api/v1/calls/{call_id}")
    assert detail_res.status_code == 200
    assert detail_res.json()["transcript"]["word_count"] == 6

    transcript_res = client.get(f"/api/v1/calls/{call_id}/transcript")
    assert transcript_res.status_code == 200
    assert transcript_res.json()["segments"][0]["end"] == 3.4


def test_transcription_failure_marks_call_failed(client: TestClient, monkeypatch) -> None:
    def broken_transcribe(*_args, **_kwargs):
        raise RuntimeError("Simulated Whisper runtime failure")

    monkeypatch.setattr(call_service, "transcribe_audio_file", broken_transcribe)

    upload_res = client.post(
        "/api/v1/calls/upload",
        files={"file": ("broken.wav", _build_wav_bytes(), "audio/wav")},
    )
    call_id = upload_res.json()["id"]

    fail_res = client.post("/api/v1/calls/transcribe", json={"call_id": call_id})
    assert fail_res.status_code == 500

    detail_res = client.get(f"/api/v1/calls/{call_id}")
    assert detail_res.status_code == 200
    assert detail_res.json()["status"] == "failed"
    assert "Simulated Whisper runtime failure" in detail_res.json()["error_message"]


def test_manual_transcript_upload_parses_speakers_and_timestamps(client: TestClient) -> None:
    manual_payload = {
        "title": "Manual Escalation Transcript",
        "agent_name": "VG-Triage-Core",
        "language": "en",
        "manual_text": (
            "[0.0 - 2.5] Caller: I need to update my callback number.\n"
            "[2.5 - 6.0] Agent: Certainly, please confirm your verification PIN."
        ),
    }
    res = client.post("/api/v1/calls/transcribe", json=manual_payload)
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "completed"
    assert body["source_type"] == "manual_transcript"
    assert body["transcript"]["source"] == "manual"
    assert len(body["transcript"]["segments"]) == 2
    assert body["transcript"]["segments"][0]["speaker"] == "Caller"
    assert body["transcript"]["segments"][1]["speaker"] == "Agent"
    assert body["transcript"]["segments"][1]["end"] == 6.0
