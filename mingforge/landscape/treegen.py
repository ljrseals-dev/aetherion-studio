"""Read-only discovery and validation for TreeGen Unreal asset folders."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _safe_file(root: Path, relative: str) -> Path:
    candidate = (root / relative).resolve()
    candidate.relative_to(root.resolve())
    return candidate


def validate_tree_asset(tree_dir: str | Path) -> dict[str, Any]:
    root = Path(tree_dir).resolve()
    result: dict[str, Any] = {"asset": root.name, "valid": False, "errors": [], "files": {}}
    metadata_path = root / "tree.json"
    if not metadata_path.is_file():
        result["errors"].append("missing tree.json")
        return result
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        result["errors"].append(f"unreadable tree.json: {exc}")
        return result
    result["name"] = metadata.get("name", root.name)
    result["asset"] = metadata.get("asset", root.name)
    lods = metadata.get("lods")
    if not isinstance(lods, list) or not lods:
        result["errors"].append("tree.json must contain a non-empty lods list")
    else:
        lod_numbers = {item.get("lod") for item in lods if isinstance(item, dict)}
        for required in (0, 1):
            if required not in lod_numbers:
                result["errors"].append(f"missing LOD{required}")
        for item in lods:
            if not isinstance(item, dict) or not isinstance(item.get("file"), str):
                result["errors"].append("invalid LOD entry")
                continue
            try:
                path = _safe_file(root, item["file"])
            except (ValueError, OSError):
                result["errors"].append(f"unsafe LOD path: {item['file']}")
                continue
            exists = path.is_file()
            result["files"][item["file"]] = exists
            if not exists:
                result["errors"].append(f"missing LOD file: {item['file']}")
    parts = metadata.get("parts", {})
    if not isinstance(parts, dict) or not parts:
        result["errors"].append("tree.json must contain texture parts")
    else:
        for part, info in parts.items():
            textures = info.get("textures", {}) if isinstance(info, dict) else {}
            for channel in ("BC", "N", "ORM"):
                filename = textures.get(channel)
                if not isinstance(filename, str):
                    result["errors"].append(f"{part}: missing {channel} texture entry")
                    continue
                try:
                    path = _safe_file(root / "Textures", filename)
                except (ValueError, OSError):
                    result["errors"].append(f"{part}: unsafe texture path: {filename}")
                    continue
                exists = path.is_file()
                result["files"][f"Textures/{filename}"] = exists
                if not exists:
                    result["errors"].append(f"{part}: missing texture: {filename}")
    result["valid"] = not result["errors"]
    return result


def discover_treegen_assets(asset_root: str | Path) -> dict[str, Any]:
    root = Path(asset_root).resolve()
    if not root.is_dir():
        return {"root": str(root), "discovered": 0, "valid": 0, "assets": [], "error": "asset root does not exist"}
    assets = [validate_tree_asset(path.parent) for path in sorted(root.glob("*/tree.json"))]
    return {
        "root": str(root),
        "discovered": len(assets),
        "valid": sum(1 for asset in assets if asset["valid"]),
        "assets": assets,
    }
