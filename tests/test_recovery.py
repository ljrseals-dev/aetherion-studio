from __future__ import annotations

import json
from pathlib import Path

import pytest

from mingforge.local_projects import LocalProject
from mingforge.recovery import RecoveryIntegrityError, RecoveryStore


def make_store(tmp_path: Path) -> RecoveryStore:
    return RecoveryStore(LocalProject.create(tmp_path / "project", "Recovery Test"))


def test_autosave_round_trip_and_replace(tmp_path: Path):
    store = make_store(tmp_path)
    first = store.autosave({"canvas": {"zoom": 1.25}, "title": "東京"})
    second = store.autosave({"canvas": {"zoom": 2.0}, "title": "Final"})
    loaded = store.load_autosave()
    assert first["sha256"] != second["sha256"]
    assert loaded["state"]["canvas"]["zoom"] == 2.0
    assert loaded["state"]["title"] == "Final"


def test_autosave_detects_corruption(tmp_path: Path):
    store = make_store(tmp_path)
    store.autosave({"layers": [1, 2, 3]})
    data = json.loads(store.autosave_path.read_text(encoding="utf-8"))
    data["state"]["layers"].append(4)
    store.autosave_path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(RecoveryIntegrityError, match="SHA-256"):
        store.load_autosave()


def test_journal_appends_and_verifies_hash_chain(tmp_path: Path):
    store = make_store(tmp_path)
    first = store.append({"operation": "create-layer", "layer_id": "background"})
    second = store.append({"operation": "rename-layer", "layer_id": "background", "title": "Sky"})
    entries = store.read_journal()
    assert len(entries) == 2
    assert first["sequence"] == 1
    assert second["sequence"] == 2
    assert second["previous_sha256"] == first["sha256"]


def test_journal_rejects_tampering_and_does_not_silently_recover(tmp_path: Path):
    store = make_store(tmp_path)
    store.append({"operation": "create-layer"})
    lines = store.journal_path.read_text(encoding="utf-8").splitlines()
    record = json.loads(lines[0])
    record["event"]["operation"] = "delete-project"
    store.journal_path.write_text(json.dumps(record) + "\n", encoding="utf-8")
    with pytest.raises(RecoveryIntegrityError, match="hash mismatch"):
        store.read_journal()


def test_journal_rejects_truncated_tail(tmp_path: Path):
    store = make_store(tmp_path)
    store.append({"operation": "checkpoint"})
    with store.journal_path.open("ab") as stream:
        stream.write(b'{"format":"truncated"')
    with pytest.raises(RecoveryIntegrityError, match="malformed"):
        store.read_journal()


def test_recovery_data_is_bound_to_project_identity(tmp_path: Path):
    store = make_store(tmp_path)
    store.autosave({"document": "one"})
    other = RecoveryStore(LocalProject.create(tmp_path / "other", "Other"))
    other.autosave_path.parent.mkdir(parents=True, exist_ok=True)
    other.autosave_path.write_bytes(store.autosave_path.read_bytes())
    with pytest.raises(RecoveryIntegrityError, match="different project"):
        other.load_autosave()
