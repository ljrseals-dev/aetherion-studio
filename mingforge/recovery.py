"""Local autosave checkpoints and tamper-evident recovery journals.

No networking, model loading, or command execution occurs in this module.
Journal recovery fails closed on malformed records or broken hash chains.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
import threading
from typing import Any

from .local_projects import LocalProject

JOURNAL_FILE = "recovery.jsonl"
AUTOSAVE_FILE = "autosave.json"
JOURNAL_FORMAT = "aetherion-recovery-v1"
AUTOSAVE_FORMAT = "aetherion-autosave-v1"
_GENESIS = "0" * 64


class RecoveryIntegrityError(ValueError):
    """Raised when a recovery journal cannot be verified completely."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.parent.is_symlink():
        raise ValueError("refusing to write through a symlinked recovery directory")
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


class RecoveryStore:
    """Stores atomic autosave snapshots and an append-only hash-chain journal."""

    _lock = threading.RLock()

    def __init__(self, project: LocalProject):
        project.load()
        self.project = project
        self.directory = project.control_path / "recovery"
        self.journal_path = self.directory / JOURNAL_FILE
        self.autosave_path = self.directory / AUTOSAVE_FILE

    def autosave(self, state: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(state, dict):
            raise TypeError("autosave state must be a JSON object")
        payload = {
            "format": AUTOSAVE_FORMAT,
            "project_id": self.project.load()["project_id"],
            "saved_utc": datetime.now(timezone.utc).isoformat(),
            "state": state,
        }
        payload["sha256"] = hashlib.sha256(_canonical(payload)).hexdigest()
        encoded = (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
        with self._lock:
            _atomic_write(self.autosave_path, encoded)
        return {"path": str(self.autosave_path), "sha256": payload["sha256"], "saved_utc": payload["saved_utc"]}

    def load_autosave(self) -> dict[str, Any] | None:
        if not self.autosave_path.exists():
            return None
        try:
            payload = json.loads(self.autosave_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RecoveryIntegrityError(f"autosave is unreadable: {exc}") from exc
        if not isinstance(payload, dict) or payload.get("format") != AUTOSAVE_FORMAT:
            raise RecoveryIntegrityError("autosave format is invalid")
        supplied = payload.get("sha256")
        unsigned = dict(payload)
        unsigned.pop("sha256", None)
        expected = hashlib.sha256(_canonical(unsigned)).hexdigest()
        if not isinstance(supplied, str) or not hashlib.compare_digest(supplied, expected):
            raise RecoveryIntegrityError("autosave SHA-256 verification failed")
        if payload.get("project_id") != self.project.load()["project_id"]:
            raise RecoveryIntegrityError("autosave belongs to a different project")
        if not isinstance(payload.get("state"), dict):
            raise RecoveryIntegrityError("autosave state is invalid")
        return payload

    def append(self, event: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(event, dict) or not event:
            raise ValueError("journal event must be a non-empty object")
        with self._lock:
            entries = self.read_journal()
            previous = entries[-1]["sha256"] if entries else _GENESIS
            unsigned = {
                "format": JOURNAL_FORMAT,
                "sequence": len(entries) + 1,
                "recorded_utc": datetime.now(timezone.utc).isoformat(),
                "project_id": self.project.load()["project_id"],
                "previous_sha256": previous,
                "event": event,
            }
            record = dict(unsigned)
            record["sha256"] = hashlib.sha256(_canonical(unsigned)).hexdigest()
            self.directory.mkdir(parents=True, exist_ok=True)
            if self.directory.is_symlink() or self.journal_path.is_symlink():
                raise ValueError("refusing to write through a symlinked recovery path")
            with self.journal_path.open("ab") as stream:
                stream.write(_canonical(record) + b"\n")
                stream.flush()
                os.fsync(stream.fileno())
            return record

    def read_journal(self) -> list[dict[str, Any]]:
        if not self.journal_path.exists():
            return []
        if self.journal_path.is_symlink():
            raise RecoveryIntegrityError("journal path is a symlink")
        try:
            raw_lines = self.journal_path.read_bytes().splitlines()
        except OSError as exc:
            raise RecoveryIntegrityError(f"journal cannot be read: {exc}") from exc
        entries: list[dict[str, Any]] = []
        previous = _GENESIS
        project_id = self.project.load()["project_id"]
        for index, raw in enumerate(raw_lines, start=1):
            try:
                record = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise RecoveryIntegrityError(f"journal record {index} is malformed") from exc
            if not isinstance(record, dict):
                raise RecoveryIntegrityError(f"journal record {index} is not an object")
            supplied = record.get("sha256")
            unsigned = dict(record)
            unsigned.pop("sha256", None)
            expected = hashlib.sha256(_canonical(unsigned)).hexdigest()
            if not isinstance(supplied, str) or not __import__("hmac").compare_digest(supplied, expected):
                raise RecoveryIntegrityError(f"journal record {index} hash mismatch")
            if record.get("format") != JOURNAL_FORMAT or record.get("sequence") != index:
                raise RecoveryIntegrityError(f"journal record {index} has invalid format or sequence")
            if record.get("previous_sha256") != previous:
                raise RecoveryIntegrityError(f"journal record {index} breaks the hash chain")
            if record.get("project_id") != project_id or not isinstance(record.get("event"), dict):
                raise RecoveryIntegrityError(f"journal record {index} has invalid project or event")
            entries.append(record)
            previous = supplied
        return entries
