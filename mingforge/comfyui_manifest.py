"""Create reproducible manifests for completed ComfyUI image runs.

This records artifact identity and observed execution metadata. It does not
interpret image quality or turn wall-clock duration into model-only latency.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any
import json
import re


_HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_GIT_SHA = re.compile(r"^[0-9a-fA-F]{7,64}$")


def sha256_file(path: str | Path) -> str:
    """Return the SHA-256 digest of a file, streaming large artifacts."""
    digest = sha256()
    with Path(path).expanduser().open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _required_text(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def build_comfyui_run_manifest(
    *,
    result: Any,
    workflow_path: str | Path,
    model_components: list[dict[str, str]],
    comfyui_version: str,
    custom_node_versions: dict[str, str],
    hardware: dict[str, Any],
    source_commit: str,
    run_id: str,
) -> dict[str, Any]:
    """Build a manifest from a completed ComfyUIResult and explicit identities.

    Each model component is {"role": ..., "path": ...}; file hashes are computed
    here, not accepted from caller-supplied digest strings.
    """
    run_id = _required_text(run_id, "run_id")
    comfyui_version = _required_text(comfyui_version, "comfyui_version")
    source_commit = _required_text(source_commit, "source_commit")
    if not _GIT_SHA.fullmatch(source_commit):
        raise ValueError("source_commit must be a hexadecimal Git commit SHA")
    if not isinstance(custom_node_versions, dict) or any(
        not isinstance(k, str) or not k.strip() or not isinstance(v, str) or not v.strip()
        for k, v in custom_node_versions.items()
    ):
        raise ValueError("custom_node_versions must map non-empty names to versions")
    if not isinstance(hardware, dict) or not hardware:
        raise ValueError("hardware must be a non-empty explicitly supplied mapping")
    if not isinstance(model_components, list) or not model_components:
        raise ValueError("at least one model component is required")

    workflow = Path(workflow_path).expanduser()
    if not workflow.is_file():
        raise FileNotFoundError(f"workflow file does not exist: {workflow}")
    components = []
    for component in model_components:
        if not isinstance(component, dict) or set(component) != {"role", "path"}:
            raise ValueError("each model component must contain exactly role and path")
        role = _required_text(component["role"], "model component role")
        path = Path(component["path"]).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"model component file does not exist: {path}")
        components.append({
            "role": role,
            "filename": path.name,
            "size_bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        })

    prompt_id = _required_text(getattr(result, "prompt_id", None), "result.prompt_id")
    elapsed = getattr(result, "elapsed_seconds", None)
    if isinstance(elapsed, bool) or not isinstance(elapsed, (int, float)) or elapsed < 0:
        raise ValueError("result.elapsed_seconds must be a non-negative number")
    output_files = getattr(result, "output_files", None)
    if not isinstance(output_files, (tuple, list)) or not output_files:
        raise ValueError("completed result must contain at least one output file")
    outputs = []
    for output in output_files:
        path = Path(output)
        if not path.is_file():
            raise FileNotFoundError(f"generated output does not exist: {path}")
        outputs.append({
            "filename": path.name,
            "size_bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        })

    return {
        "manifest_version": 1,
        "run_id": run_id,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "runtime": {
            "name": "ComfyUI",
            "version": comfyui_version,
            "custom_nodes": dict(sorted(custom_node_versions.items())),
        },
        "execution": {
            "prompt_id": prompt_id,
            "elapsed_wall_time_seconds": float(elapsed),
            "timing_scope": "submit_poll_and_output_download",
        },
        "workflow": {
            "filename": workflow.name,
            "size_bytes": workflow.stat().st_size,
            "sha256": sha256_file(workflow),
        },
        "model_components": sorted(components, key=lambda item: item["role"]),
        "hardware": hardware,
        "source_commit": source_commit.lower(),
        "outputs": sorted(outputs, key=lambda item: item["filename"]),
        "measurement_limits": [
            "Elapsed time covers submission, polling, and output download; it is not model-only inference latency.",
            "No image-quality metric, prompt adherence score, or hardware utilization metric is inferred.",
            "A manifest records supplied identity and observed files; it does not prove model compatibility or license rights.",
        ],
    }


def serialize_run_manifest(manifest: dict[str, Any]) -> str:
    """Serialize a version-1 manifest as stable, human-readable JSON."""
    if manifest.get("manifest_version") != 1:
        raise ValueError("unsupported ComfyUI run manifest version")
    return json.dumps(manifest, sort_keys=True, indent=2) + "\n"
