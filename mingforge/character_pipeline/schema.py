"""Validation and deterministic serialization for Character Intermediate Format (CIF)."""
from __future__ import annotations
import hashlib
import json
import math
import re
from pathlib import PurePosixPath, PureWindowsPath
from typing import Any

MAX_ITEMS = 65536
MAX_JSON_BYTES = 64 * 1024 * 1024
_ID = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")

def _finite(value: Any, path: str = "$") -> None:
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"{path}: non-finite number")
    if isinstance(value, dict):
        for key, item in value.items():
            _finite(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _finite(item, f"{path}[{index}]")

def _validate_bundle_uri(uri: Any) -> None:
    if not isinstance(uri, str) or not uri or len(uri) > 1024:
        raise ValueError("resource URI must be a non-empty relative path")
    if any(ord(ch) == 0 for ch in uri) or chr(92) in uri or uri.startswith("/") or PurePosixPath(uri).is_absolute() or PureWindowsPath(uri).is_absolute():
        raise ValueError("absolute or platform-specific resource paths are forbidden")
    if ":" in uri.split("/", 1)[0] or any(part in ("", ".", "..") for part in uri.split("/")):
        raise ValueError("resource URI contains an unsafe path segment")

def validate_character(value: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(value, dict) or value.get("format") != "CIF" or value.get("version") != "1.0.0":
        raise ValueError("expected CIF version 1.0.0")
    required = {"id", "metadata", "coordinate_system", "units", "meshes", "skeleton", "materials", "textures", "animations", "provenance", "license"}
    missing = required - value.keys()
    if missing:
        raise ValueError(f"missing required fields: {', '.join(sorted(missing))}")
    if not isinstance(value["id"], str) or not _ID.fullmatch(value["id"]):
        raise ValueError("invalid stable character id")
    coords = value["coordinate_system"]
    if coords.get("handedness") not in ("right", "left") or coords.get("up") not in ("X","Y","Z","-X","-Y","-Z") or coords.get("forward") not in ("X","Y","Z","-X","-Y","-Z"):
        raise ValueError("invalid coordinate system")
    if coords["up"].lstrip("-") == coords["forward"].lstrip("-"):
        raise ValueError("up and forward axes must be distinct")
    units = value["units"]
    scale = units.get("meters_per_unit")
    if not isinstance(scale, (int, float)) or not math.isfinite(scale) or not 0 < scale <= 1000:
        raise ValueError("invalid meters_per_unit")
    for name in ("meshes", "materials", "textures", "animations"):
        if not isinstance(value[name], list) or len(value[name]) > 4096:
            raise ValueError(f"{name} must be a bounded array")
    bones = value["skeleton"].get("bones")
    if not isinstance(bones, list) or len(bones) > 4096:
        raise ValueError("skeleton.bones must be a bounded array")
    bone_ids = set()
    for bone in bones:
        bid = bone.get("id")
        if not isinstance(bid, str) or not _ID.fullmatch(bid) or bid in bone_ids:
            raise ValueError("bone ids must be valid and unique")
        bone_ids.add(bid)
        for field, size in (("translation", 3), ("rotation", 4), ("scale", 3)):
            vector = bone.get(field)
            if not isinstance(vector, list) or len(vector) != size or not all(isinstance(x, (int,float)) and math.isfinite(x) for x in vector):
                raise ValueError(f"bone {bid}: invalid {field}")
        parent = bone.get("parent")
        if parent is not None and parent not in bone_ids:
            raise ValueError(f"bone {bid}: parent must precede child and exist")
    material_ids = {m.get("id") for m in value["materials"]}
    mesh_ids = {m.get("id") for m in value["meshes"]}
    texture_ids = {t.get("id") for t in value["textures"]}
    if len(material_ids) != len(value["materials"]) or len(mesh_ids) != len(value["meshes"]) or len(texture_ids) != len(value["textures"]):
        raise ValueError("mesh, material, and texture ids must be unique")
    for mesh in value["meshes"]:
        if not isinstance(mesh.get("primitives"), list):
            raise ValueError("mesh primitives must be an array")
        for primitive in mesh["primitives"]:
            material = primitive.get("material")
            if material is not None and material not in material_ids:
                raise ValueError(f"mesh {mesh.get('id')}: missing material reference {material}")
    for texture in value["textures"]:
        if texture.get("sha256") and not re.fullmatch(r"[a-f0-9]{64}", texture["sha256"]):
            raise ValueError("invalid texture SHA-256")
        if texture.get("uri") is not None:
            _validate_bundle_uri(texture["uri"])
    resources = value.get("resources", [])
    if not isinstance(resources, list) or len(resources) > MAX_ITEMS:
        raise ValueError("resources must be a bounded array")
    for resource in resources:
        if resource.get("uri") is not None:
            _validate_bundle_uri(resource["uri"])
        if not isinstance(resource.get("byte_length"), int) or not 0 <= resource["byte_length"] <= 268435456:
            raise ValueError("resource byte_length exceeds configured limits")
    _finite(value)
    encoded = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
    if len(encoded) > MAX_JSON_BYTES:
        raise ValueError("CIF document exceeds 64 MiB")
    return value

def canonical_bytes(value: dict[str, Any]) -> bytes:
    validate_character(value)
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")

def content_sha256(value: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()

def load_character(data: bytes | str) -> dict[str, Any]:
    raw = data.encode("utf-8") if isinstance(data, str) else data
    if len(raw) > MAX_JSON_BYTES:
        raise ValueError("CIF document exceeds 64 MiB")
    value = json.loads(raw)
    return validate_character(value)
