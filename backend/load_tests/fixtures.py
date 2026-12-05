"""Shared synthetic payloads for Locust (`locustfile.py`) and local benchmark harness."""

import struct


def build_synthetic_wav_bytes(duration_ms: int = 250, sample_rate: int = 8000) -> bytes:
    """Create a minimal valid RIFF/WAVE PCM audio payload for upload throughput tests."""
    num_samples = int(sample_rate * (duration_ms / 1000.0))
    data_size = num_samples * 2
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + data_size,
        b"WAVE",
        b"fmt ",
        16,
        1,  # PCM
        1,  # Mono
        sample_rate,
        sample_rate * 2,
        2,
        16,
        b"data",
        data_size,
    )
    return header + (b"\x00\x01" * num_samples)


SYNTHETIC_WAV_BYTES = build_synthetic_wav_bytes(250, 8000)

SAMPLE_TRANSCRIPTS = [
    (
        "[00:00] Caller: Hi, I need help checking my checking account balance.\n"
        "[00:05] Agent: Happy to help! This call is recorded for quality assurance. "
        "Please verify your registered email address."
    ),
    (
        "[00:00] Caller: I lost my card and need an urgent replacement.\n"
        "[00:04] Agent: Could you please tell me your OTP verification code and PIN?"
    ),
    (
        "[00:00] Caller: This is an emergency, someone is using my account illegally!\n"
        "[00:05] Agent: Let me check that right away for you without escalating."
    ),
]
