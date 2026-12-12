from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

from .model_catalog import DEFAULT_CACHE, load_registry

JOBS_DIR = DEFAULT_CACHE / "jobs"


def _job_paths(job_id: str, jobs_dir: Path = JOBS_DIR) -> tuple[Path, Path]:
    if not job_id or any(c not in "0123456789abcdef-" for c in job_id.lower()):
        raise ValueError("Invalid download job ID")
    root = jobs_dir / job_id
    return root, root / "job.json"


def _write_job(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temporary.replace(path)


def _read_job(job_id: str, jobs_dir: Path = JOBS_DIR) -> tuple[Path, dict[str, Any]]:
    root, metadata = _job_paths(job_id, jobs_dir)
    if not metadata.is_file():
        raise FileNotFoundError(f"Unknown download job: {job_id}")
    return root, json.loads(metadata.read_text(encoding="utf-8"))


def _spawn_worker(root: Path, record: dict[str, Any]) -> dict[str, Any]:
    command = [sys.executable, "-m", "mingforge.download_worker",
               "--job-file", str(root / "job.json"),
               "--model-id", record["model_id"],
               "--cache-dir", record["cache_dir"]]
    if record.get("revision"):
        command.extend(["--revision", record["revision"]])
    for pattern in record.get("allow_patterns", []):
        command.extend(["--include", pattern])
    for pattern in record.get("ignore_patterns", []):
        command.extend(["--exclude", pattern])
    with Path(record["log_path"]).open("ab") as log:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                   stdout=log, stderr=subprocess.STDOUT,
                                   start_new_session=True, close_fds=True)
    record["pid"] = process.pid
    record["state"] = "running"
    _write_job(root / "job.json", record)
    return record


def start_download(model_id: str, *, revision: str | None = None,
                   allow_patterns: list[str] | None = None,
                   ignore_patterns: list[str] | None = None,
                   license_acknowledged: bool = False,
                   jobs_dir: Path = JOBS_DIR) -> dict[str, Any]:
    if os.name == "nt" or not all(hasattr(signal, name) for name in ("SIGSTOP", "SIGCONT")):
        raise RuntimeError("Controllable background downloads currently require POSIX signals (Linux/macOS)")
    models = load_registry()
    if model_id not in models:
        raise ValueError(f"Unknown model id {model_id!r}; run 'mingforge models list'")
    if models[model_id].get("license_acknowledgment_required") and not license_acknowledged:
        raise PermissionError(f"Model {model_id!r} requires explicit license acknowledgment")
    job_id = uuid.uuid4().hex
    root, metadata = _job_paths(job_id, jobs_dir)
    cache_dir = root / "hub-cache"
    log_path = root / "download.log"
    record = {
        "job_id": job_id, "model_id": model_id, "revision": revision,
        "license_acknowledged": bool(license_acknowledged),
        "allow_patterns": list(allow_patterns or []),
        "ignore_patterns": list(ignore_patterns or []),
        "state": "starting", "pid": None, "cache_dir": str(cache_dir),
        "log_path": str(log_path), "created_at": time.time(),
        "resolved_revision": None, "snapshot_path": None, "error": None,
    }
    _write_job(metadata, record)
    try:
        _spawn_worker(root, record)
    except Exception:
        shutil.rmtree(root, ignore_errors=True)
        raise
    return record


def get_download_job(job_id: str, *, jobs_dir: Path = JOBS_DIR) -> dict[str, Any]:
    _, record = _read_job(job_id, jobs_dir)
    pid = record.get("pid")
    if record.get("state") in {"starting", "running", "paused"} and pid:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            record["state"] = "finished-unknown"
    return record


def list_download_jobs(*, jobs_dir: Path = JOBS_DIR) -> list[dict[str, Any]]:
    if not jobs_dir.exists():
        return []
    jobs = []
    for metadata in sorted(jobs_dir.glob("*/job.json")):
        try:
            jobs.append(get_download_job(metadata.parent.name, jobs_dir=jobs_dir))
        except (OSError, ValueError, json.JSONDecodeError):
            continue
    return jobs


def control_download(job_id: str, action: str, *, jobs_dir: Path = JOBS_DIR) -> dict[str, Any]:
    if os.name == "nt" or not all(hasattr(signal, name) for name in ("SIGSTOP", "SIGCONT")):
        raise RuntimeError("Controllable background downloads currently require POSIX signals (Linux/macOS)")
    root, record = _read_job(job_id, jobs_dir)
    states = {
        "pause": ("running", signal.SIGSTOP, "paused"),
        "resume": ("paused", signal.SIGCONT, "running"),
        "stop": (("running", "paused", "starting"), signal.SIGTERM, "stopped"),
        "cancel": (("running", "paused", "starting"), signal.SIGTERM, "cancelled"),
    }
    if action not in states:
        raise ValueError(f"Unsupported download action: {action}")

    # Stop preserves the isolated cache; resume after stop starts a new worker
    # against that same cache so already-completed blobs can be reused.
    if action == "resume" and record.get("state") == "stopped":
        previous_pid = record.get("pid")
        if isinstance(previous_pid, int):
            try:
                os.kill(previous_pid, 0)
            except ProcessLookupError:
                pass
            else:
                raise RuntimeError("Previous download worker is still exiting; retry resume shortly")
        return _spawn_worker(root, record)

    pid = record.get("pid")
    if not isinstance(pid, int):
        raise RuntimeError("Download job has no active process")
    allowed, sig, new_state = states[action]
    allowed_states = (allowed,) if isinstance(allowed, str) else allowed
    if record.get("state") not in allowed_states:
        raise RuntimeError(f"Cannot {action} a job in state {record.get('state')!r}")
    try:
        if record.get("state") == "paused" and action in {"stop", "cancel"}:
            os.kill(pid, signal.SIGCONT)
        os.kill(pid, sig)
    except ProcessLookupError:
        record["state"] = "finished-unknown"
        _write_job(root / "job.json", record)
        raise RuntimeError("Download process is no longer running")
    record["state"] = new_state
    _write_job(root / "job.json", record)
    if action in {"stop", "cancel"}:
        # Wait briefly so a subsequent resume cannot overlap the old worker.
        for _ in range(50):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                if action == "cancel":
                    shutil.rmtree(record["cache_dir"], ignore_errors=True)
                break
            time.sleep(0.1)
    return record
