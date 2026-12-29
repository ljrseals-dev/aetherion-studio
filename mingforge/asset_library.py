"""Content-addressed, local-only asset catalog for Aetherion projects.

The catalog stores imported bytes under SHA-256 names and records minimal
provenance in SQLite. It does not parse or execute imported content.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import sqlite3
import tempfile
from typing import Any

from .local_projects import LocalProject

SCHEMA_VERSION = 1
_CATEGORIES = {
    ".png": "image", ".jpg": "image", ".jpeg": "image", ".webp": "image",
    ".gif": "image", ".bmp": "image", ".tif": "image", ".tiff": "image",
    ".svg": "vector", ".obj": "model", ".fbx": "model", ".glb": "model",
    ".gltf": "model", ".mtl": "material", ".blend": "project",
    ".wav": "audio", ".mp3": "audio", ".flac": "audio", ".ogg": "audio",
    ".mp4": "video", ".mov": "video", ".webm": "video", ".mkv": "video",
    ".pdf": "document", ".txt": "document", ".md": "document",
    ".docx": "document", ".odt": "document", ".json": "data",
}


class AssetImportError(ValueError):
    """Raised when an asset cannot be safely imported."""


class AssetLibrary:
    """A local SQLite index backed by immutable content-addressed asset files."""

    def __init__(self, project: LocalProject, *, max_bytes: int = 20 * 1024**3):
        project.load()
        if max_bytes <= 0:
            raise ValueError("max_bytes must be positive")
        self.project = project
        self.max_bytes = max_bytes
        self.control_dir = project.control_path
        self.blob_root = self.control_dir / "asset-blobs" / "sha256"
        self.database = self.control_dir / "assets.sqlite3"
        if self.control_dir.is_symlink():
            raise AssetImportError("project control directory cannot be a symlink")
        self.blob_root.mkdir(parents=True, exist_ok=True)
        if self.blob_root.is_symlink() or self.database.is_symlink():
            raise AssetImportError("asset storage paths cannot be symlinks")
        self._initialize()

    @contextmanager
    def _connect(self):
        if self.database.is_symlink():
            raise AssetImportError("asset database cannot be a symlink")
        connection = sqlite3.connect(self.database)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS assets (
                    asset_id TEXT PRIMARY KEY,
                    sha256 TEXT NOT NULL UNIQUE,
                    blob_path TEXT NOT NULL,
                    display_name TEXT NOT NULL,
                    extension TEXT NOT NULL,
                    category TEXT NOT NULL,
                    media_type TEXT,
                    byte_size INTEGER NOT NULL CHECK(byte_size >= 0),
                    source_name TEXT NOT NULL,
                    imported_utc TEXT NOT NULL,
                    metadata_json TEXT NOT NULL
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_assets_name ON assets(display_name)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_assets_category ON assets(category)"
            )
            connection.execute(
                "CREATE TABLE IF NOT EXISTS asset_schema (version INTEGER NOT NULL)"
            )
            row = connection.execute("SELECT version FROM asset_schema LIMIT 1").fetchone()
            if row is None:
                connection.execute("INSERT INTO asset_schema(version) VALUES (?)", (SCHEMA_VERSION,))
            elif row["version"] != SCHEMA_VERSION:
                raise AssetImportError(f"unsupported asset database schema: {row['version']}")

    def import_file(self, source_path: str | Path, *, display_name: str | None = None) -> dict[str, Any]:
        source = Path(source_path).expanduser()
        try:
            source_stat = source.lstat()
        except OSError as exc:
            raise AssetImportError(f"cannot inspect asset source: {exc}") from exc
        if source.is_symlink() or not source.is_file():
            raise AssetImportError("asset source must be a regular, non-symlink file")
        if source_stat.st_size > self.max_bytes:
            raise AssetImportError(f"asset exceeds configured size limit ({self.max_bytes} bytes)")
        name = (display_name or source.name).strip()
        if not name or name in {".", ".."} or "/" in name or "\\" in name:
            raise AssetImportError("display name must be a plain filename")
        extension = source.suffix.lower()
        category = _CATEGORIES.get(extension, "other")
        media_type = mimetypes.guess_type(source.name)[0]
        prefix = source.name

        fd = None
        temporary = None
        digest = hashlib.sha256()
        byte_size = 0
        try:
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(source, flags)
            with os.fdopen(fd, "rb") as incoming:
                fd = None
                handle = tempfile.NamedTemporaryFile(prefix=".asset-", suffix=".tmp", dir=self.blob_root, delete=False)
                temporary = Path(handle.name)
                with handle as outgoing:
                    while True:
                        chunk = incoming.read(1024 * 1024)
                        if not chunk:
                            break
                        byte_size += len(chunk)
                        if byte_size > self.max_bytes:
                            raise AssetImportError(f"asset exceeds configured size limit ({self.max_bytes} bytes)")
                        digest.update(chunk)
                        outgoing.write(chunk)
                    outgoing.flush()
                    os.fsync(outgoing.fileno())
            sha = digest.hexdigest()
            target_dir = self.blob_root / sha[:2]
            target_dir.mkdir(parents=True, exist_ok=True)
            if target_dir.is_symlink():
                raise AssetImportError("asset blob directory cannot be a symlink")
            target = target_dir / sha
            if target.exists():
                temporary.unlink(missing_ok=True)
                temporary = None
            else:
                os.replace(temporary, target)
                temporary = None
            imported = datetime.now(timezone.utc).isoformat()
            metadata = {
                "extension": extension,
                "media_type": media_type,
                "byte_size": byte_size,
                "category": category,
            }
            with self._connect() as connection:
                cursor = connection.execute(
                    """INSERT OR IGNORE INTO assets
                    (asset_id, sha256, blob_path, display_name, extension, category,
                     media_type, byte_size, source_name, imported_utc, metadata_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (sha, sha, str(target.relative_to(self.project.root)), name,
                     extension, category, media_type, byte_size, prefix, imported,
                     json.dumps(metadata, ensure_ascii=False, sort_keys=True)),
                )
                inserted = cursor.rowcount == 1
                row = connection.execute("SELECT * FROM assets WHERE sha256 = ?", (sha,)).fetchone()
            result = self._row_to_dict(row)
            result["duplicate"] = not inserted
            return result
        except OSError as exc:
            raise AssetImportError(f"asset import failed: {exc}") from exc
        finally:
            if fd is not None:
                os.close(fd)
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def list_assets(self, *, category: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as connection:
            if category is None:
                rows = connection.execute("SELECT * FROM assets ORDER BY display_name COLLATE NOCASE")
            else:
                rows = connection.execute(
                    "SELECT * FROM assets WHERE category = ? ORDER BY display_name COLLATE NOCASE",
                    (category,),
                )
            return [self._row_to_dict(row) for row in rows.fetchall()]

    def search(self, query: str) -> list[dict[str, Any]]:
        needle = query.strip()
        if not needle:
            return self.list_assets()
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT * FROM assets
                   WHERE instr(lower(display_name), lower(?)) > 0
                      OR instr(lower(category), lower(?)) > 0
                      OR instr(lower(extension), lower(?)) > 0
                   ORDER BY display_name COLLATE NOCASE""",
                (needle, needle, needle),
            )
            return [self._row_to_dict(row) for row in rows.fetchall()]

    def verify(self, asset_id: str) -> bool:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM assets WHERE asset_id = ?", (asset_id,)).fetchone()
        if row is None:
            raise KeyError(asset_id)
        blob = self.project.root / row["blob_path"]
        if blob.is_symlink() or not blob.is_file():
            return False
        digest = hashlib.sha256()
        size = 0
        with blob.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                size += len(chunk)
                digest.update(chunk)
        return size == row["byte_size"] and digest.hexdigest() == row["sha256"]

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        result = dict(row)
        result["metadata"] = json.loads(result.pop("metadata_json"))
        return result
