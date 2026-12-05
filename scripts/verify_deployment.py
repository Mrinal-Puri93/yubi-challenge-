"""VoiceGuard AI local runtime readiness, dependency connectivity, and API health verifier.

Run against a running local stack:
  backend/.venv/Scripts/python.exe scripts/verify_deployment.py --api-url http://127.0.0.1:8000
"""

import argparse
from pathlib import Path
import sys
from typing import Any
import urllib.error
import urllib.request

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
BACKEND_DIR = ROOT_DIR
VENV_DIR = ROOT_DIR / "backend"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from alembic.config import Config as AlembicConfig
from alembic.script import ScriptDirectory

from app.core.config import Settings, get_settings
from app.db.session import ping_database
from app.services.qdrant_service import ping_qdrant
from app.services.redis_service import ping_redis


def format_connectivity_error(service: str, target: str, exc: Exception) -> str:
    """Build an actionable, credential-free diagnostic error message for service probe failures."""
    return (
        f"{service} unreachable at {target} ({type(exc).__name__}: {exc}). "
        f"Verify local configuration in .env or ensure the target service is running."
    )


def _check_static_configs(settings: Settings) -> list[dict[str, str]]:
    checks: list[dict[str, str]] = []

    venv_py = VENV_DIR / ".venv" / "Scripts" / "python.exe"
    checks.append(
        {
            "check": "backend_environment",
            "status": "PASSED" if (BACKEND_DIR / "pyproject.toml").exists() else "FAILED",
            "detail": (
                f"Backend ready (venv={'present' if venv_py.exists() else 'system'})"
            ),
        }
    )

    frontend_pkg = ROOT_DIR / "frontend" / "package.json"
    checks.append(
        {
            "check": "frontend_workspace",
            "status": "PASSED" if frontend_pkg.exists() else "FAILED",
            "detail": "React + Vite JavaScript frontend manifest present",
        }
    )

    storage_ok = True
    try:
        settings.resolved_audio_storage_path.mkdir(parents=True, exist_ok=True)
        settings.resolved_policy_storage_path.mkdir(parents=True, exist_ok=True)
    except Exception:
        storage_ok = False
    checks.append(
        {
            "check": "local_storage_paths",
            "status": "PASSED" if storage_ok else "FAILED",
            "detail": f"audio={settings.resolved_audio_storage_path.name}, policies={settings.resolved_policy_storage_path.name}",
        }
    )

    cfg = AlembicConfig(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    heads = ScriptDirectory.from_config(cfg).get_heads()
    checks.append(
        {
            "check": "alembic_single_head",
            "status": "PASSED" if len(heads) == 1 else "FAILED",
            "detail": f"Heads: {heads}",
        }
    )

    return checks


def _check_live_service(name: str, target: str, fn) -> dict[str, str]:
    try:
        msg = fn()
        return {"check": name, "status": "PASSED", "detail": f"{msg} ({target})"}
    except Exception as exc:
        return {
            "check": name,
            "status": "FAILED",
            "detail": format_connectivity_error(name, target, exc),
        }


def _check_api_health(api_url: str, timeout: float) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    for path, name in [
        ("/api/v1/health", "api_health"),
        ("/api/v1/health/ready", "api_readiness"),
    ]:
        url = f"{api_url.rstrip('/')}{path}"
        try:
            with urllib.request.urlopen(url, timeout=timeout) as resp:
                results.append(
                    {
                        "check": name,
                        "status": "PASSED" if resp.status == 200 else "FAILED",
                        "detail": f"HTTP {resp.status} from {url}",
                    }
                )
        except urllib.error.HTTPError as exc:
            detail_body = ""
            try:
                detail_body = exc.read().decode("utf-8", errors="ignore")[:250]
            except Exception:
                pass
            results.append(
                {
                    "check": name,
                    "status": "FAILED",
                    "detail": f"HTTP {exc.code} from {url}: {detail_body or exc.reason}",
                }
            )
        except Exception as exc:
            results.append(
                {
                    "check": name,
                    "status": "FAILED",
                    "detail": format_connectivity_error(name, url, exc),
                }
            )
    return results


def run_verification(
    *, api_url: str = "http://127.0.0.1:8000", timeout: float = 3.0, skip_live: bool = False
) -> tuple[dict[str, Any], Settings]:
    """Run all local config checks and optional live connectivity probes."""
    settings = get_settings()
    report: dict[str, Any] = {
        "static_checks": _check_static_configs(settings),
        "connectivity_checks": [],
        "api_checks": [],
    }

    if not skip_live:
        db_target = settings.database_url.split("://")[0]
        redis_target = f"{settings.redis_host}:{settings.redis_port}/{settings.redis_db}"
        qdrant_target = settings.qdrant_url
        report["connectivity_checks"] = [
            _check_live_service("database_connectivity", db_target, ping_database),
            _check_live_service("qdrant_connectivity", qdrant_target, ping_qdrant),
            _check_live_service("redis_connectivity", redis_target, ping_redis),
        ]
        report["api_checks"] = _check_api_health(api_url, timeout)
    else:
        for name in ("database_connectivity", "qdrant_connectivity", "redis_connectivity"):
            report["connectivity_checks"].append(
                {
                    "check": name,
                    "status": "NOT TESTED",
                    "detail": "Skipped (--skip-live specified)",
                }
            )
    return report, settings


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify VoiceGuard AI local runtime readiness")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    parser.add_argument("--timeout", type=float, default=3.0)
    parser.add_argument("--skip-live", action="store_true")
    args = parser.parse_args()

    report, settings = run_verification(
        api_url=args.api_url, timeout=args.timeout, skip_live=args.skip_live
    )

    print(f"Environment: app_env={settings.app_env}, database_dialect={settings.database_url.split(':')[0]}")
    for section in ("static_checks", "connectivity_checks", "api_checks"):
        for item in report[section]:
            print(f"[{item['status']:10s}] {item['check']}: {item['detail']}")

    all_items = (
        report["static_checks"] + report["connectivity_checks"] + report["api_checks"]
    )
    has_failure = any(i["status"] == "FAILED" for i in all_items)
    return 1 if has_failure else 0


if __name__ == "__main__":
    sys.exit(main())
