from __future__ import annotations

import json
from pathlib import Path

import pytest

from mingforge.local_projects import LocalProject, PROJECT_FORMAT, open_project


def test_create_project_offline_and_unicode(tmp_path: Path):
    project = LocalProject.create(tmp_path / "studio", "東京 — Winter Garden")
    manifest = project.load()
    assert manifest["format"] == PROJECT_FORMAT
    assert manifest["title"] == "東京 — Winter Garden"
    assert manifest["revision"] == 0
    assert (project.root / "assets").is_dir()
    assert len(project.history()) == 1


def test_updates_create_immutable_history_and_restore(tmp_path: Path):
    project = LocalProject.create(tmp_path / "p", "Concept")
    first_id = project.load()["project_id"]
    project.update({"description": "first"})
    project.update({"description": "second"})
    assert [item["revision"] for item in project.history()] == [0, 1, 2]
    restored = project.restore(1)
    assert restored["description"] == "first"
    assert restored["revision"] == 3
    assert restored["project_id"] == first_id
    assert [item["revision"] for item in project.history()] == [0, 1, 2, 3]


def test_rejects_reserved_fields_and_empty_changes(tmp_path: Path):
    project = LocalProject.create(tmp_path / "p", "Concept")
    with pytest.raises(ValueError, match="reserved"):
        project.update({"revision": 500})
    with pytest.raises(ValueError, match="non-empty"):
        project.update({})


def test_rejects_invalid_or_missing_projects_and_revisions(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        open_project(tmp_path / "missing")
    project = LocalProject.create(tmp_path / "p", "Concept")
    with pytest.raises(FileNotFoundError):
        project.restore(99)
    project.manifest_path.write_text(json.dumps({"format": "wrong"}), encoding="utf-8")
    with pytest.raises(ValueError, match="unsupported"):
        project.load()


def test_duplicate_creation_does_not_overwrite_existing_project(tmp_path: Path):
    root = tmp_path / "p"
    LocalProject.create(root, "Original")
    with pytest.raises(FileExistsError):
        LocalProject.create(root, "Replacement")
    assert json.loads((root / "project.json").read_text(encoding="utf-8"))["title"] == "Original"
