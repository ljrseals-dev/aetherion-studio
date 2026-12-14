from __future__ import annotations

import json
from pathlib import Path

import pytest

from mingforge.landscape.models import LandscapeBrief
from mingforge.landscape.planner import plan_landscape
from mingforge.landscape.treegen import discover_treegen_assets, validate_tree_asset


def test_plan_is_deterministic():
    brief = LandscapeBrief("quiet alpine lake", seed=19, tree_count=24)
    assert plan_landscape(brief).to_dict() == plan_landscape(brief).to_dict()


def test_seed_changes_placements():
    a = plan_landscape(LandscapeBrief("quiet alpine lake", seed=1, tree_count=24))
    b = plan_landscape(LandscapeBrief("quiet alpine lake", seed=2, tree_count=24))
    assert a.vegetation != b.vegetation


def test_invalid_brief_rejected():
    with pytest.raises(ValueError):
        plan_landscape(LandscapeBrief("", tree_count=2))


def test_treegen_discovery_validates_required_files(tmp_path: Path):
    tree = tmp_path / "English_Oak"
    (tree / "Textures").mkdir(parents=True)
    (tree / "SM_English_Oak_LOD0.fbx").write_bytes(b"placeholder")
    (tree / "SM_English_Oak_LOD1.fbx").write_bytes(b"placeholder")
    for channel in ("BC", "N", "ORM"):
        (tree / "Textures" / f"Oak_{channel}.png").write_bytes(b"placeholder")
    metadata = {
        "name": "English Oak", "asset": "English_Oak",
        "lods": [{"lod": 0, "file": "SM_English_Oak_LOD0.fbx"}, {"lod": 1, "file": "SM_English_Oak_LOD1.fbx"}],
        "parts": {"bark": {"textures": {"BC": "Oak_BC.png", "N": "Oak_N.png", "ORM": "Oak_ORM.png"}}},
    }
    (tree / "tree.json").write_text(json.dumps(metadata), encoding="utf-8")
    result = validate_tree_asset(tree)
    assert result["valid"] is True
    assert discover_treegen_assets(tmp_path)["valid"] == 1


def test_treegen_rejects_missing_lod_and_path_traversal(tmp_path: Path):
    tree = tmp_path / "BadTree"
    tree.mkdir()
    (tree / "tree.json").write_text(json.dumps({
        "asset": "BadTree", "lods": [{"lod": 0, "file": "../outside.fbx"}],
        "parts": {"bark": {"textures": {}}},
    }), encoding="utf-8")
    result = validate_tree_asset(tree)
    assert result["valid"] is False
    assert any("unsafe LOD path" in error for error in result["errors"])
    assert any("missing LOD1" in error for error in result["errors"])
