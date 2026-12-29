"""Crash-conscious local project metadata and revision history.

Dependency-free local project storage. This module never contacts a network
and complements the legacy mingforge.studio scaffold additively.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import threading
from typing import Any
import uuid

PROJECT_FILE = "project.json"
CONTROL_DIR = ".aetherion"
HISTORY_DIR = "history"
PROJECT_FORMAT = "aetherion-project-v1"
_RESERVED = {"format", "project_id", "created_utc", "updated_utc", "revision"}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:64] or "untitled-project"


def _atomic_write(path: Path, data: bytes) -> None:
    """Write beside destination, fsync, then atomically replace it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        try:
            directory_fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except OSError:
            pass
    except BaseException:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


class LocalProject:
    """A local project manifest with immutable JSON revision snapshots."""

    _lock = threading.RLock()

    def __init__(self, root: str | Path):
        self.root = Path(root).expanduser().resolve()
        self.manifest_path = self.root / PROJECT_FILE
        self.control_path = self.root / CONTROL_DIR
        self.history_path = self.control_path / HISTORY_DIR

    @classmethod
    def create(cls, root: str | Path, title: str) -> "LocalProject":
        clean_title = title.strip()
        if not clean_title:
            raise ValueError("project title cannot be empty")
        project = cls(root)
        with cls._lock:
            if project.manifest_path.exists():
                raise FileExistsError(f"project already exists: {project.manifest_path}")
            project.root.mkdir(parents=True, exist_ok=True)
            for name in ("assets", "briefs", "documents", "exports", "renders", "references"):
                (project.root / name).mkdir(exist_ok=True)
            now = _utc_now()
            manifest = {
                "format": PROJECT_FORMAT,
                "project_id": str(uuid.uuid4()),
                "title": clean_title,
                "slug": _safe_slug(clean_title),
                "created_utc": now,
                "updated_utc": now,
                "revision": 0,
                "status": "active",
                "assets": [],
                "documents": [],
                "notes": [],
            }
            project._write_manifest(manifest)
            project._write_snapshot(manifest)
        return project

    def load(self) -> dict[str, Any]:
        if not self.manifest_path.is_file():
            raise FileNotFoundError(f"not an Aetherion project: {self.manifest_path}")
        try:
            manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"project manifest is unreadable: {exc}") from exc
        if not isinstance(manifest, dict) or manifest.get("format") != PROJECT_FORMAT:
            raise ValueError("unsupported or invalid Aetherion project manifest")
        if not isinstance(manifest.get("revision"), int) or manifest["revision"] < 0:
            raise ValueError("invalid project revision")
        return manifest

    def update(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Apply metadata changes as a new revision; reserved fields are immutable."""
        if not isinstance(changes, dict) or not changes:
            raise ValueError("changes must be a non-empty object")
        forbidden = _RESERVED.intersection(changes)
        if forbidden:
            raise ValueError(f"reserved project fields cannot be changed: {', '.join(sorted(forbidden))}")
        with self._lock:
            current = self.load()
            updated = dict(current)
            updated.update(changes)
            updated["revision"] = current["revision"] + 1
            updated["updated_utc"] = _utc_now()
            self._write_manifest(updated)
            self._write_snapshot(updated)
            return updated

    def history(self) -> list[dict[str, Any]]:
        if not self.history_path.is_dir():
            return []
        entries = []
        for path in sorted(self.history_path.glob("revision-*.json")):
            try:
                raw = path.read_bytes()
                snapshot = json.loads(raw.decode("utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                continue
            if isinstance(snapshot, dict) and snapshot.get("format") == PROJECT_FORMAT:
                entries.append({
                    "revision": snapshot.get("revision"),
                    "updated_utc": snapshot.get("updated_utc"),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "path": str(path.relative_to(self.root)),
                })
        return entries

    def restore(self, revision: int) -> dict[str, Any]:
        """Restore a snapshot while preserving monotonic revision numbering."""
        if not isinstance(revision, int) or revision < 0:
            raise ValueError("revision must be a non-negative integer")
        source = self.history_path / f"revision-{revision:08d}.json"
        if not source.is_file():
            raise FileNotFoundError(f"revision {revision} does not exist")
        try:
            historical = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"revision snapshot is unreadable: {exc}") from exc
        if not isinstance(historical, dict) or historical.get("format") != PROJECT_FORMAT:
            raise ValueError("revision snapshot has an invalid format")
        with self._lock:
            current = self.load()
            restored = dict(historical)
            restored["revision"] = current["revision"] + 1
            restored["updated_utc"] = _utc_now()
            self._write_manifest(restored)
            self._write_snapshot(restored)
            return restored

    def _write_manifest(self, manifest: dict[str, Any]) -> None:
        data = (json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
        _atomic_write(self.manifest_path, data)

    def _write_snapshot(self, manifest: dict[str, Any]) -> None:
        self.history_path.mkdir(parents=True, exist_ok=True)
        revision = manifest["revision"]
        target = self.history_path / f"revision-{revision:08d}.json"
        if target.exists():
            raise FileExistsError(f"revision snapshot already exists: {target}")
        data = (json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
        _atomic_write(target, data)


def open_project(root: str | Path) -> LocalProject:
    """Open and validate an existing local project."""
    project = LocalProject(root)
    project.load()
    return project
