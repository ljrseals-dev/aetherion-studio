"""Fail-closed integrity and approval checks for local Ming checkpoints.

The manifest is intentionally stored outside the checkpoint directory. Its
SHA-256 must be pinned separately by the operator and supplied at verification
time; this makes edits to the approval record detectable.
"""
from __future__ import annotations

from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
from typing import Any

MANIFEST_SCHEMA_VERSION = 1
VALID_TASKS = {"text-to-image", "layer-decompose"}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
REVISION_RE = re.compile(r"^[0-9a-fA-F]{40}$")


class CheckpointVerificationError(ValueError):
    """Raised when a checkpoint cannot be proven to match its approval manifest."""


def _timestamp(value: Any, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise CheckpointVerificationError(f"{field} must be a non-empty ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise CheckpointVerificationError(f"{field} is not a valid ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise CheckpointVerificationError(f"{field} must include a timezone offset")


def _safe_relative_path(value: Any) -> str:
    if not isinstance(value, str) or not value or "\\" in value:
        raise CheckpointVerificationError("checkpoint file paths must be non-empty POSIX relative paths")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
        raise CheckpointVerificationError(f"unsafe checkpoint file path: {value!r}")
    normalized = path.as_posix()
    if normalized != value:
        raise CheckpointVerificationError(f"checkpoint file path is not canonical: {value!r}")
    return normalized


def _regular_file_inventory(root: Path) -> dict[str, Path]:
    if not root.exists() or not root.is_dir():
        raise CheckpointVerificationError(f"checkpoint directory does not exist: {root}")
    inventory: dict[str, Path] = {}
    for path in root.rglob("*"):
        if path.is_symlink():
            raise CheckpointVerificationError(f"checkpoint symlinks are not accepted: {path}")
        if path.is_dir():
            continue
        if not path.is_file():
            raise CheckpointVerificationError(f"checkpoint contains a non-regular file: {path}")
        relative = path.relative_to(root).as_posix()
        _safe_relative_path(relative)
        inventory[relative] = path
    if not inventory:
        raise CheckpointVerificationError("checkpoint directory contains no regular files")
    return inventory


def _sha256_file(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_checkpoint_manifest(
    checkpoint_dir: str | Path,
    *,
    model_id: str,
    revision: str,
    variant: str,
    task: str,
    license_id: str,
    license_source_url: str,
    approved_by: str,
    approved_at: str,
    created_at: str,
) -> dict[str, Any]:
    """Build a manifest from measured bytes; approval fields are explicit operator assertions."""
    root = Path(checkpoint_dir).expanduser().resolve()
    if not isinstance(model_id, str) or not model_id.strip() or "/" not in model_id:
        raise CheckpointVerificationError("model_id must be a non-empty Hugging Face repository ID")
    if not isinstance(revision, str) or not REVISION_RE.fullmatch(revision):
        raise CheckpointVerificationError("revision must be a full 40-character model commit SHA")
    if not isinstance(variant, str) or not variant.strip():
        raise CheckpointVerificationError("variant must be non-empty")
    if task not in VALID_TASKS:
        raise CheckpointVerificationError(f"task must be one of {sorted(VALID_TASKS)}")
    if not isinstance(license_id, str) or not license_id.strip():
        raise CheckpointVerificationError("license_id must be explicitly supplied")
    if not isinstance(license_source_url, str) or not license_source_url.startswith("https://"):
        raise CheckpointVerificationError("license_source_url must be an HTTPS source")
    if not isinstance(approved_by, str) or not approved_by.strip():
        raise CheckpointVerificationError("approved_by must identify the approval authority")
    _timestamp(approved_at, "approved_at")
    _timestamp(created_at, "created_at")
    files = []
    for relative, path in sorted(_regular_file_inventory(root).items()):
        files.append({
            "path": relative,
            "sha256": _sha256_file(path),
            "size_bytes": path.stat().st_size,
        })
    return {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "model_id": model_id,
        "revision": revision.lower(),
        "variant": variant,
        "task": task,
        "checkpoint_files": files,
        "license": {"identifier": license_id, "source_url": license_source_url},
        "approval": {
            "status": "approved",
            "approved_by": approved_by,
            "approved_at": approved_at,
        },
        "created_at": created_at,
    }


def verify_checkpoint_manifest(
    manifest_path: str | Path,
    checkpoint_dir: str | Path,
    *,
    expected_manifest_sha256: str,
    expected_model_id: str,
    expected_revision: str,
    expected_task: str,
    accepted_licenses: set[str] | frozenset[str],
) -> dict[str, Any]:
    """Verify manifest trust anchor, approval, license policy, and exact file inventory."""
    manifest_file = Path(manifest_path).expanduser().resolve()
    root = Path(checkpoint_dir).expanduser().resolve()
    if manifest_file == root or root in manifest_file.parents:
        raise CheckpointVerificationError("manifest must be stored outside the checkpoint directory")
    try:
        raw_bytes = manifest_file.read_bytes()
    except OSError as exc:
        raise CheckpointVerificationError(f"cannot read checkpoint manifest: {exc}") from exc
    manifest_digest = sha256(raw_bytes).hexdigest()
    if not isinstance(expected_manifest_sha256, str) or not SHA256_RE.fullmatch(expected_manifest_sha256):
        raise CheckpointVerificationError("expected manifest SHA-256 must be 64 lowercase hexadecimal characters")
    if manifest_digest != expected_manifest_sha256:
        raise CheckpointVerificationError("checkpoint manifest SHA-256 does not match the pinned trust anchor")
    try:
        manifest = json.loads(raw_bytes)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CheckpointVerificationError("checkpoint manifest is not valid UTF-8 JSON") from exc
    if not isinstance(manifest, dict):
        raise CheckpointVerificationError("checkpoint manifest must be a JSON object")
    required = {
        "schema_version", "model_id", "revision", "variant", "task",
        "checkpoint_files", "license", "approval", "created_at",
    }
    if set(manifest) != required:
        raise CheckpointVerificationError(
            f"manifest fields must be exactly {sorted(required)}"
        )
    if type(manifest["schema_version"]) is not int or manifest["schema_version"] != MANIFEST_SCHEMA_VERSION:
        raise CheckpointVerificationError("unsupported checkpoint manifest schema_version")
    if manifest["model_id"] != expected_model_id:
        raise CheckpointVerificationError("checkpoint manifest model_id does not match requested model")
    if not isinstance(manifest["revision"], str) or not REVISION_RE.fullmatch(manifest["revision"]):
        raise CheckpointVerificationError("manifest revision must be a full 40-character commit SHA")
    if manifest["revision"].lower() != expected_revision.lower():
        raise CheckpointVerificationError("checkpoint manifest revision does not match requested revision")
    if manifest["task"] != expected_task or expected_task not in VALID_TASKS:
        raise CheckpointVerificationError("checkpoint manifest task does not match requested inference task")
    if not isinstance(manifest["variant"], str) or not manifest["variant"].strip():
        raise CheckpointVerificationError("manifest variant must be non-empty")
    _timestamp(manifest["created_at"], "created_at")

    license_info = manifest["license"]
    if not isinstance(license_info, dict) or set(license_info) != {"identifier", "source_url"}:
        raise CheckpointVerificationError("manifest license must contain identifier and source_url")
    license_id = license_info["identifier"]
    if not isinstance(license_id, str) or not license_id.strip() or license_id not in accepted_licenses:
        raise CheckpointVerificationError("checkpoint license is not in the explicitly accepted license policy")
    if not isinstance(license_info["source_url"], str) or not license_info["source_url"].startswith("https://"):
        raise CheckpointVerificationError("license source must be an HTTPS URL")

    approval = manifest["approval"]
    if not isinstance(approval, dict) or set(approval) != {"status", "approved_by", "approved_at"}:
        raise CheckpointVerificationError("manifest approval record is incomplete")
    if approval["status"] != "approved":
        raise CheckpointVerificationError("checkpoint approval status is not approved")
    if not isinstance(approval["approved_by"], str) or not approval["approved_by"].strip():
        raise CheckpointVerificationError("checkpoint approval authority is missing")
    _timestamp(approval["approved_at"], "approved_at")

    entries = manifest["checkpoint_files"]
    if not isinstance(entries, list) or not entries:
        raise CheckpointVerificationError("checkpoint_files must be a non-empty list")
    declared: dict[str, dict[str, Any]] = {}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"path", "sha256", "size_bytes"}:
            raise CheckpointVerificationError("each checkpoint file entry must contain path, sha256, and size_bytes")
        relative = _safe_relative_path(entry["path"])
        if relative in declared:
            raise CheckpointVerificationError(f"duplicate checkpoint file entry: {relative}")
        if not isinstance(entry["sha256"], str) or not SHA256_RE.fullmatch(entry["sha256"]):
            raise CheckpointVerificationError(f"invalid SHA-256 for checkpoint file: {relative}")
        if type(entry["size_bytes"]) is not int or entry["size_bytes"] < 0:
            raise CheckpointVerificationError(f"invalid size_bytes for checkpoint file: {relative}")
        declared[relative] = entry

    actual = _regular_file_inventory(root)
    if set(actual) != set(declared):
        missing = sorted(set(declared) - set(actual))
        unexpected = sorted(set(actual) - set(declared))
        raise CheckpointVerificationError(
            f"checkpoint file inventory mismatch; missing={missing}, unexpected={unexpected}"
        )
    verified_files = []
    for relative, path in sorted(actual.items()):
        entry = declared[relative]
        size = path.stat().st_size
        if size != entry["size_bytes"]:
            raise CheckpointVerificationError(f"checkpoint file size mismatch: {relative}")
        digest = _sha256_file(path)
        if digest != entry["sha256"]:
            raise CheckpointVerificationError(f"checkpoint file SHA-256 mismatch: {relative}")
        verified_files.append({"path": relative, "sha256": digest, "size_bytes": size})

    return {
        "status": "verified",
        "manifest_sha256": manifest_digest,
        "model_id": manifest["model_id"],
        "revision": manifest["revision"].lower(),
        "task": manifest["task"],
        "license": license_id,
        "checkpoint_files": verified_files,
        "checkpoint_file_count": len(verified_files),
    }
