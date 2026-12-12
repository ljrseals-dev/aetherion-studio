"""Create strict, portable benchmark-evidence records for downstream consumers.

This module does not run inference. Callers must supply metrics from a completed
local inference run and identify immutable artifacts and source revisions.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from typing import Any
import json


def file_sha256(path: str) -> str:
    digest = sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_evidence_record(
    *,
    record_id: str,
    model_id: str,
    model_source_url: str,
    model_revision: str | None,
    license_name: str,
    license_acknowledged: bool,
    task: str,
    quantization: str,
    artifact_files: list[dict[str, str]],
    runtime_name: str,
    runtime_version: str,
    hardware: dict[str, Any],
    source_commit: str,
    measurement_kind: str,
    metrics: dict[str, Any] | None = None,
    benchmark_run_id: str | None = None,
    prompt_set_sha256: str | None = None,
    seed_set: list[int] | None = None,
    outputs: list[str] | None = None,
    limitations: list[str] | None = None,
) -> dict[str, Any]:
    """Build a schema-v1 record; benchmarked status requires real measurements."""
    if not record_id or len(record_id) < 8:
        raise ValueError("record_id must contain at least 8 characters")
    if not model_id or not task or not quantization or not runtime_name or not runtime_version:
        raise ValueError("model, task, quantization, and runtime identity are required")
    if not artifact_files:
        raise ValueError("at least one artifact file hash is required")
    for item in artifact_files:
        if set(item) - {"role", "sha256", "source_url"} or not item.get("role"):
            raise ValueError("artifact entries require role, sha256, and optional source_url")
        digest = item.get("sha256", "")
        if len(digest) != 64 or any(c not in "0123456789abcdefABCDEF" for c in digest):
            raise ValueError("artifact sha256 must be 64 hexadecimal characters")
    if len(source_commit) < 7 or any(c not in "0123456789abcdefABCDEF" for c in source_commit):
        raise ValueError("source_commit must be a hexadecimal Git commit")
    if measurement_kind not in {"measured", "estimated", "simulated"}:
        raise ValueError("measurement_kind must be measured, estimated, or simulated")
    status = "catalog_verified"
    if measurement_kind == "measured":
        if not benchmark_run_id or not metrics or not isinstance(metrics.get("samples"), int) or metrics["samples"] < 1:
            raise ValueError("measured records require benchmark_run_id and metrics.samples >= 1")
        status = "benchmarked"
    elif benchmark_run_id:
        raise ValueError("estimated/simulated records must not claim a benchmark_run_id")
    required_hardware = {"tier", "cpu", "ram_gb"}
    if not required_hardware.issubset(hardware):
        raise ValueError(f"hardware must include {sorted(required_hardware)}")
    record: dict[str, Any] = {
        "schema_version": 1,
        "record_id": record_id,
        "status": status,
        "model": {
            "id": model_id, "source_url": model_source_url, "revision": model_revision,
            "license": license_name, "license_acknowledged": bool(license_acknowledged),
        },
        "task": task,
        "artifact": {"quantization": quantization, "files": artifact_files},
        "runtime": {"name": runtime_name, "version": runtime_version},
        "hardware": hardware,
        "provenance": {
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "source_commit": source_commit,
            "measurement_kind": measurement_kind,
            "benchmark_run_id": benchmark_run_id,
            "prompt_set_sha256": prompt_set_sha256,
            "seed_set": seed_set or [],
        },
        "outputs": outputs or [],
        "limitations": limitations or [],
    }
    if metrics is not None:
        record["metrics"] = metrics
    return record


def serialize_evidence_record(record: dict[str, Any]) -> str:
    """Stable JSON representation suitable for a versioned artifact bundle."""
    if record.get("schema_version") != 1:
        raise ValueError("unsupported evidence schema version")
    return json.dumps(record, sort_keys=True, indent=2) + "\n"
