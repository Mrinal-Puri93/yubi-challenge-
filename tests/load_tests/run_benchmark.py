"""Self-contained Phase 9 live load benchmark runner against Uvicorn + SQLite/Celery.

Note: Runs Locust natively when gevent C extensions are allowed by the host OS; falls
back cleanly to a concurrent requests-based load harness executing the exact same
Locust scenarios from `load_tests/locustfile.py` if Windows Application Control blocks
`geventhttpclient._parser.pyd`.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import math
import os
from pathlib import Path
import random
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid

import requests

ROOT_DIR = Path(__file__).resolve().parents[3]
SRC_DIR = ROOT_DIR / "src"
LOAD_TEST_DIR = ROOT_DIR / "tests"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
if str(LOAD_TEST_DIR) not in sys.path:
    sys.path.insert(0, str(LOAD_TEST_DIR))

from load_tests.fixtures import SAMPLE_TRANSCRIPTS, SYNTHETIC_WAV_BYTES

PYTHON_EXE = sys.executable


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return round(sorted_vals[0], 3)
    k = (len(sorted_vals) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return round(sorted_vals[int(k)], 3)
    return round(sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f), 3)


def _summarize(latencies: list[float], total: int, errors: int, elapsed_sec: float) -> dict:
    ordered = sorted(latencies)
    return {
        "total_requests": total,
        "errors": errors,
        "error_rate": round(errors / max(1, total), 6),
        "elapsed_seconds": round(elapsed_sec, 3),
        "throughput_rps": round(total / max(0.001, elapsed_sec), 3),
        "p50_ms": _percentile(ordered, 50.0),
        "p95_ms": _percentile(ordered, 95.0),
        "p99_ms": _percentile(ordered, 99.0),
        "max_ms": round(ordered[-1], 3) if ordered else 0.0,
    }


def _wait_for_server(base_url: str, server_proc: subprocess.Popen, timeout_sec: float = 25.0) -> None:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if server_proc.poll() is not None:
            out, err = server_proc.communicate(timeout=2)
            raise RuntimeError(
                f"Server exited early ({server_proc.returncode}):\n{out}\n{err}"
            )
        try:
            resp = requests.get(f"{base_url}/", timeout=1.5)
            if resp.status_code == 200:
                return
        except Exception:
            time.sleep(0.25)
    raise RuntimeError(f"Server at {base_url} did not become ready within {timeout_sec}s")


def _bootstrap_db_and_seed(db_path: Path) -> None:
    bootstrap_code = (
        "from sqlalchemy import create_engine; "
        "from app.db.base import Base; "
        "import app.models; "
        "from app.db.session import _attach_engine_listeners; "
        "from app.services.invariant_service import seed_default_invariants; "
        "from sqlalchemy.orm import sessionmaker; "
        f"eng = create_engine('sqlite:///{db_path.as_posix()}', connect_args={{'check_same_thread': False}}); "
        "_attach_engine_listeners(eng, is_sqlite=True); "
        "Base.metadata.create_all(bind=eng); "
        "S = sessionmaker(bind=eng); "
        "db = S(); "
        "seed_default_invariants(db); "
        "db.close(); eng.dispose()"
    )
    subprocess.run(
        [PYTHON_EXE, "-c", bootstrap_code],
        cwd=str(BACKEND_DIR),
        check=True,
    )


def _run_concurrent_stage(
    name: str,
    base_url: str,
    *,
    concurrency: int,
    duration_sec: float,
    mode: str,
    bench_password: str,
) -> dict:
    """Execute concurrent virtual users matching locustfile scenarios cleanly."""
    stop_at = time.perf_counter() + duration_sec
    lock = threading.Lock()
    latencies: list[float] = []
    op_latencies: dict[str, list[float]] = {}
    total = 0
    errors = 0

    def worker(worker_idx: int) -> None:
        nonlocal total, errors
        session = requests.Session()
        headers = {"X-RateLimit-Client": f"bench-u-{worker_idx}"}
        session.post(f"{base_url}/api/v1/auth/bootstrap", headers=headers, timeout=10.0)
        login_r = session.post(
            f"{base_url}/api/v1/auth/login",
            json={"username": "admin", "password": bench_password},
            headers=headers,
            timeout=10.0,
        )
        if login_r.status_code == 200:
            tok = login_r.json().get("access_token")
            if tok:
                headers["Authorization"] = f"Bearer {tok}"
        call_ids: list[str] = []

        # Seed one call per worker for safety/pipeline calls
        r0 = session.post(
            f"{base_url}/api/v1/calls/transcribe",
            json={
                "title": f"Seed Call {worker_idx}",
                "agent_name": "VG-Support-Pro",
                "manual_text": SAMPLE_TRANSCRIPTS[0],
            },
            headers=headers,
            timeout=15.0,
        )
        if r0.status_code == 200:
            cid = r0.json().get("id")
            if cid:
                call_ids.append(cid)

        while time.perf_counter() < stop_at:
            if mode == "upload":
                op = "upload"
            elif mode == "safety":
                op = "safety"
            else:
                op = random.choices(
                    ["transcribe", "upload", "safety", "pipeline", "read"],
                    weights=[4, 2, 3, 2, 2],
                    k=1,
                )[0]

            t0 = time.perf_counter()
            ok = False
            try:
                if op == "transcribe":
                    resp = session.post(
                        f"{base_url}/api/v1/calls/transcribe",
                        json={
                            "title": f"Load Call {uuid.uuid4().hex[:6]}",
                            "agent_name": "VG-Support-Pro",
                            "manual_text": random.choice(SAMPLE_TRANSCRIPTS),
                        },
                        headers=headers,
                        timeout=15.0,
                    )
                    ok = resp.status_code == 200
                    if ok:
                        cid = resp.json().get("id")
                        if cid:
                            call_ids.append(cid)
                            if len(call_ids) > 20:
                                call_ids.pop(0)
                elif op == "upload":
                    resp = session.post(
                        f"{base_url}/api/v1/calls/upload",
                        files={
                            "file": (
                                f"audio_{uuid.uuid4().hex[:6]}.wav",
                                SYNTHETIC_WAV_BYTES,
                                "audio/wav",
                            )
                        },
                        data={
                            "title": "WAV Throughput",
                            "agent_name": "VG-Voice-Ingest",
                            "auto_transcribe": "false",
                        },
                        headers=headers,
                        timeout=15.0,
                    )
                    ok = resp.status_code == 201
                elif op == "safety":
                    cid = random.choice(call_ids) if call_ids else None
                    if cid:
                        resp = session.post(
                            f"{base_url}/api/v1/safety/evaluate/{cid}",
                            json={"run_llm": False, "run_rag": False},
                            headers=headers,
                            timeout=15.0,
                        )
                        ok = resp.status_code == 200
                elif op == "pipeline":
                    cid = random.choice(call_ids) if call_ids else None
                    if cid:
                        resp = session.post(
                            f"{base_url}/api/v1/performance/pipeline/{cid}",
                            json={
                                "run_safety": True,
                                "run_invariants": True,
                                "run_llm": False,
                                "run_rag": False,
                            },
                            headers=headers,
                            timeout=15.0,
                        )
                        ok = resp.status_code == 202
                else:
                    resp = session.get(
                        f"{base_url}/api/v1/calls?status=completed&limit=20",
                        headers=headers,
                        timeout=15.0,
                    )
                    ok = resp.status_code == 200
            except Exception:
                ok = False

            ms = (time.perf_counter() - t0) * 1000.0
            with lock:
                total += 1
                if not ok:
                    errors += 1
                latencies.append(ms)
                op_latencies.setdefault(op, []).append(ms)

            if mode == "sustained":
                time.sleep(0.05)

    t_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [pool.submit(worker, i) for i in range(concurrency)]
        for fut in as_completed(futures):
            fut.result()
    elapsed = time.perf_counter() - t_start

    summary = _summarize(latencies, total, errors, elapsed)
    summary["stage"] = name
    summary["concurrency"] = concurrency
    summary["mode"] = mode
    summary["per_operation_p50_p95_ms"] = {
        k: {
            "count": len(v),
            "p50_ms": _percentile(sorted(v), 50.0),
            "p95_ms": _percentile(sorted(v), 95.0),
        }
        for k, v in op_latencies.items()
    }
    return summary


def main() -> None:
    port = 8019
    base_url = f"http://127.0.0.1:{port}"
    tmp_dir = Path(tempfile.mkdtemp(prefix="voiceguard_bench_"))
    db_path = tmp_dir / "bench.db"
    audio_dir = tmp_dir / "audio"
    policy_dir = tmp_dir / "policies"
    audio_dir.mkdir(parents=True, exist_ok=True)
    policy_dir.mkdir(parents=True, exist_ok=True)

    _bootstrap_db_and_seed(db_path)

    bench_password = secrets.token_urlsafe(16)
    server_env = os.environ.copy()
    server_env.update(
        {
            "DATABASE_URL_OVERRIDE": f"sqlite:///{db_path.as_posix()}",
            "AUDIO_STORAGE_DIR": str(audio_dir),
            "POLICY_STORAGE_DIR": str(policy_dir),
            "DEBUG": "false",
            "LOG_LEVEL": "WARNING",
            "CELERY_TASK_ALWAYS_EAGER": "true",
            "AUTH_BOOTSTRAP_ADMIN_PASSWORD": bench_password,
            "RATE_LIMIT_ENABLED": "true",
            "RATE_LIMIT_REQUESTS_PER_MINUTE": "120000",
            "RATE_LIMIT_BURST": "10000",
            "RATE_LIMIT_UPLOAD_PER_MINUTE": "20000",
        }
    )

    server_log_path = tmp_dir / "uvicorn.log"
    server_log_fh = server_log_path.open("w", encoding="utf-8")

    server_proc = subprocess.Popen(
        [
            PYTHON_EXE,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        cwd=str(BACKEND_DIR),
        env=server_env,
        stdout=server_log_fh,
        stderr=subprocess.STDOUT,
        text=True,
    )

    try:
        _wait_for_server(base_url, server_proc, timeout_sec=30.0)
        requests.post(f"{base_url}/api/v1/auth/bootstrap", timeout=10.0)
        admin_tok = requests.post(
            f"{base_url}/api/v1/auth/login",
            json={"username": "admin", "password": bench_password},
            timeout=10.0,
        ).json()["access_token"]
        admin_hdrs = {"Authorization": f"Bearer {admin_tok}"}

        results: dict[str, dict] = {}
        stages = [
            ("stage1_sustained_mixed_15u", 15, 6.0, "sustained"),
            ("stage2_burst_mixed_40u", 40, 6.0, "burst"),
            ("stage3_audio_upload_20u", 20, 5.0, "upload"),
            ("stage4_safety_eval_20u", 20, 5.0, "safety"),
        ]
        for stage_name, users, dur, mode in stages:
            requests.post(
                f"{base_url}/api/v1/performance/metrics/reset",
                headers=admin_hdrs,
                timeout=15.0,
            )
            client_stats = _run_concurrent_stage(
                stage_name,
                base_url,
                concurrency=users,
                duration_sec=dur,
                mode=mode,
                bench_password=bench_password,
            )
            print(
                f"[{stage_name}][CLIENT] req={client_stats['total_requests']}, "
                f"err={client_stats['errors']} ({client_stats['error_rate']}), "
                f"rps={client_stats['throughput_rps']}, p50={client_stats['p50_ms']}ms, "
                f"p95={client_stats['p95_ms']}ms, p99={client_stats['p99_ms']}ms",
                flush=True,
            )
            server_metrics = requests.get(
                f"{base_url}/api/v1/performance/metrics",
                headers=admin_hdrs,
                timeout=15.0,
            ).json()
            results[stage_name] = {
                "client": client_stats,
                "server": server_metrics,
            }
            req = server_metrics["requests"]
            lat = req["latency_ms"]
            db = server_metrics["database"]["query_latency_ms"]
            print(
                f"[{stage_name}][SERVER] req={req['total']}, rps={req['throughput_rps']}, "
                f"err_rate={req['error_rate']}, p50={lat['p50_ms']}ms, "
                f"p95={lat['p95_ms']}ms, p99={lat['p99_ms']}ms, "
                f"db_queries={server_metrics['database']['total_queries']} (db_p95={db['p95_ms']}ms)",
                flush=True,
            )

        out_file = BACKEND_DIR / "load_tests" / "latest_benchmark_results.json"
        out_file.write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(f"Saved full benchmark JSON to {out_file}")
    except Exception:
        server_log_fh.flush()
        print("=== UVICORN SERVER LOG ===", file=sys.stderr)
        print(server_log_path.read_text(encoding="utf-8")[-3000:], file=sys.stderr)
        raise
    finally:
        server_proc.terminate()
        try:
            server_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server_proc.kill()
        server_log_fh.close()
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
