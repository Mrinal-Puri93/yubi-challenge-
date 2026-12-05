"""Locust load testing suite for VoiceGuard AI Phase 9 scalability verification."""

import io
import os
import random
import uuid

from locust import HttpUser, between, task

from load_tests.fixtures import SAMPLE_TRANSCRIPTS, SYNTHETIC_WAV_BYTES


class VoiceGuardMixedUser(HttpUser):
    """Simulates realistic mixed workload: uploads, call transcripts, safety evals, queues, reads."""

    wait_time = between(0.05, 0.25)

    def on_start(self) -> None:
        self.created_call_ids: list[str] = []
        self.client_key = f"locust-{uuid.uuid4().hex[:8]}"
        self._headers = {"X-RateLimit-Client": self.client_key}
        admin_user = os.getenv("AUTH_BOOTSTRAP_ADMIN_USERNAME", "admin")
        admin_pass = os.getenv("AUTH_BOOTSTRAP_ADMIN_PASSWORD", "")
        if not admin_pass:
            raise RuntimeError(
                "AUTH_BOOTSTRAP_ADMIN_PASSWORD must be set in environment to run authenticated Locust tests."
            )
        self.client.post("/api/v1/auth/bootstrap", headers=self._headers)
        login_res = self.client.post(
            "/api/v1/auth/login",
            json={
                "username": admin_user,
                "password": admin_pass,
            },
            headers=self._headers,
            name="/api/v1/auth/login",
        )
        if login_res.status_code == 200:
            token = login_res.json().get("access_token")
            if token:
                self._headers["Authorization"] = f"Bearer {token}"
        self._submit_transcript_call()

    def _submit_transcript_call(self) -> str | None:
        transcript_text = random.choice(SAMPLE_TRANSCRIPTS)
        resp = self.client.post(
            "/api/v1/calls/transcribe",
            json={
                "title": f"LoadTest Call {uuid.uuid4().hex[:6]}",
                "agent_name": "VG-Support-Pro",
                "manual_text": transcript_text,
            },
            headers=self._headers,
            name="/api/v1/calls/transcribe",
        )
        if resp.status_code == 200:
            cid = resp.json().get("id")
            if cid:
                self.created_call_ids.append(cid)
                if len(self.created_call_ids) > 25:
                    self.created_call_ids.pop(0)
            return cid
        return None

    @task(4)
    def submit_call_transcript(self) -> None:
        self._submit_transcript_call()

    @task(2)
    def upload_wav_audio(self) -> None:
        files = {
            "file": (
                f"load_{uuid.uuid4().hex[:6]}.wav",
                io.BytesIO(SYNTHETIC_WAV_BYTES),
                "audio/wav",
            )
        }
        data = {
            "title": "LoadTest WAV Upload",
            "agent_name": "VG-Voice-Ingest",
            "auto_transcribe": "false",
        }
        self.client.post(
            "/api/v1/calls/upload",
            files=files,
            data=data,
            headers=self._headers,
            name="/api/v1/calls/upload",
        )

    @task(3)
    def evaluate_call_safety(self) -> None:
        if not self.created_call_ids:
            return
        cid = random.choice(self.created_call_ids)
        self.client.post(
            f"/api/v1/safety/evaluate/{cid}",
            json={"run_llm": False, "run_rag": False},
            headers=self._headers,
            name="/api/v1/safety/evaluate/{call_id}",
        )

    @task(2)
    def dispatch_async_pipeline(self) -> None:
        if not self.created_call_ids:
            return
        cid = random.choice(self.created_call_ids)
        self.client.post(
            f"/api/v1/performance/pipeline/{cid}",
            json={
                "run_safety": True,
                "run_invariants": True,
                "run_llm": False,
                "run_rag": False,
            },
            headers=self._headers,
            name="/api/v1/performance/pipeline/{call_id}",
        )

    @task(2)
    def list_calls_and_violations(self) -> None:
        self.client.get(
            "/api/v1/calls?status=completed&limit=20",
            headers=self._headers,
            name="/api/v1/calls",
        )
        self.client.get(
            "/api/v1/safety/violations?limit=20",
            headers=self._headers,
            name="/api/v1/safety/violations",
        )


class BurstCallSpikeUser(VoiceGuardMixedUser):
    """Aggressive zero-wait burst profile simulating traffic spikes."""

    wait_time = between(0.01, 0.05)


if os.getenv("LOCUST_BURST_ONLY") == "1":
    VoiceGuardMixedUser.weight = 1
    BurstCallSpikeUser.weight = 4
else:
    BurstCallSpikeUser.weight = 0
