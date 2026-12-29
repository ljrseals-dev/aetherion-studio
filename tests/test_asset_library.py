from __future__ import annotations

from pathlib import Path

import pytest

from mingforge.local_projects import LocalProject
from mingforge.asset_library import AssetImportError, AssetLibrary


def make_library(tmp_path: Path, *, max_bytes: int = 1024) -> AssetLibrary:
    return AssetLibrary(LocalProject.create(tmp_path / "project", "Asset Test"), max_bytes=max_bytes)


def test_import_indexes_content_and_verifies_blob(tmp_path: Path):
    library = make_library(tmp_path)
    source = tmp_path / "concept.png"
    source.write_bytes(b"not-a-real-png-but-safe-binary")
    asset = library.import_file(source)
    assert asset["category"] == "image"
    assert asset["display_name"] == "concept.png"
    assert asset["byte_size"] == source.stat().st_size
    assert asset["duplicate"] is False
    assert library.verify(asset["asset_id"]) is True


def test_duplicate_content_is_deduplicated(tmp_path: Path):
    library = make_library(tmp_path)
    first = tmp_path / "first.txt"
    second = tmp_path / "renamed.txt"
    first.write_bytes(b"same bytes")
    second.write_bytes(b"same bytes")
    original = library.import_file(first)
    duplicate = library.import_file(second)
    assert duplicate["asset_id"] == original["asset_id"]
    assert duplicate["duplicate"] is True
    assert len(library.list_assets()) == 1


def test_search_and_category_filter_are_offline(tmp_path: Path):
    library = make_library(tmp_path)
    image = tmp_path / "hero.webp"
    note = tmp_path / "brief.md"
    image.write_bytes(b"image-data")
    note.write_text("creative brief", encoding="utf-8")
    library.import_file(image)
    library.import_file(note)
    assert len(library.search("hero")) == 1
    assert len(library.list_assets(category="document")) == 1


def test_rejects_symlink_and_oversized_source(tmp_path: Path):
    library = make_library(tmp_path, max_bytes=4)
    source = tmp_path / "source.txt"
    source.write_text("too large", encoding="utf-8")
    with pytest.raises(AssetImportError, match="size limit"):
        library.import_file(source)
    target = tmp_path / "target.txt"
    target.write_text("ok", encoding="utf-8")
    link = tmp_path / "link.txt"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks unavailable on this platform")
    with pytest.raises(AssetImportError, match="regular"):
        library.import_file(link)


def test_display_name_and_integrity_validation(tmp_path: Path):
    library = make_library(tmp_path)
    source = tmp_path / "asset.dat"
    source.write_bytes(b"payload")
    with pytest.raises(AssetImportError, match="plain filename"):
        library.import_file(source, display_name="../escape")
    asset = library.import_file(source)
    blob = library.project.root / asset["blob_path"]
    blob.write_bytes(b"tampered")
    assert library.verify(asset["asset_id"]) is False
