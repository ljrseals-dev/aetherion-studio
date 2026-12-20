"""Bounded, read-only GLB/VRM 1.0 inspection adapter.

This stage extracts metadata and structural references. It does not claim to decode
or convert every glTF accessor, image codec, extension, or shader feature.
"""
from __future__ import annotations
import hashlib
import json
import struct
from pathlib import Path
from typing import Any

MAX_FILE = 256 * 1024 * 1024
MAX_JSON = 16 * 1024 * 1024
MAX_ITEMS = 65536

def _array(doc: dict, key: str, limit: int = MAX_ITEMS) -> list:
    value = doc.get(key, [])
    if not isinstance(value, list) or len(value) > limit:
        raise ValueError(f"invalid or oversized {key}")
    return value

def inspect_vrm(source: str | Path | bytes) -> dict[str, Any]:
    raw = Path(source).read_bytes() if isinstance(source, (str, Path)) else bytes(source)
    if not 28 <= len(raw) <= MAX_FILE:
        raise ValueError("VRM file size outside 28-byte..256-MiB limit")
    magic, version, declared = struct.unpack_from("<III", raw, 0)
    if magic != 0x46546C67 or version != 2 or declared != len(raw):
        raise ValueError("invalid GLB header or declared length")
    offset, doc, binary = 12, None, None
    while offset < len(raw):
        if offset + 8 > len(raw):
            raise ValueError("truncated GLB chunk header")
        size, kind = struct.unpack_from("<II", raw, offset)
        offset += 8
        end = offset + size
        if size % 4 or end > len(raw):
            raise ValueError("invalid GLB chunk bounds/alignment")
        chunk = raw[offset:end]
        if kind == 0x4E4F534A:
            if doc is not None or size > MAX_JSON:
                raise ValueError("duplicate or oversized GLB JSON chunk")
            doc = json.loads(chunk.decode("utf-8").rstrip(" \x00"))
        elif kind == 0x004E4942:
            if binary is not None:
                raise ValueError("duplicate GLB BIN chunk")
            binary = chunk
        else:
            raise ValueError(f"unsupported GLB chunk type 0x{kind:08x}")
        offset = end
    if not isinstance(doc, dict) or not isinstance(binary, (bytes, bytearray)):
        raise ValueError("VRM must contain one JSON and one BIN chunk")
    if "VRMC_vrm" not in doc.get("extensions", {}):
        raise ValueError("GLB is not a VRM 1.0 avatar")
    buffers = _array(doc, "buffers", 8)
    if len(buffers) != 1 or buffers[0].get("uri") is not None:
        raise ValueError("expected one embedded GLB buffer")
    buffer_length = buffers[0].get("byteLength", -1)
    if not isinstance(buffer_length, int) or buffer_length < 0 or buffer_length > len(binary):
        raise ValueError("declared GLB buffer length is invalid")
    nodes = _array(doc, "nodes")
    meshes = _array(doc, "meshes")
    materials = _array(doc, "materials")
    textures = _array(doc, "textures")
    images = _array(doc, "images")
    animations = _array(doc, "animations")
    skins = _array(doc, "skins")
    accessors = _array(doc, "accessors")
    views = _array(doc, "bufferViews")
    for i, view in enumerate(views):
        if view.get("buffer", 0) != 0:
            raise ValueError(f"bufferView {i}: external buffer reference unsupported")
        start, length = view.get("byteOffset", 0), view.get("byteLength", -1)
        if not isinstance(start, int) or not isinstance(length, int) or start < 0 or length < 0 or start + length > buffer_length:
            raise ValueError(f"bufferView {i}: out-of-bounds declared buffer range")
    for i, acc in enumerate(accessors):
        view = acc.get("bufferView")
        if view is not None and (not isinstance(view, int) or not 0 <= view < len(views)):
            raise ValueError(f"accessor {i}: invalid bufferView")
        count = acc.get("count", -1)
        if not isinstance(count, int) or not 0 <= count <= 10_000_000:
            raise ValueError(f"accessor {i}: invalid count")
    for i, node in enumerate(nodes):
        for child in node.get("children", []):
            if not isinstance(child, int) or not 0 <= child < len(nodes) or child == i:
                raise ValueError(f"node {i}: invalid child reference")
        mesh = node.get("mesh")
        if mesh is not None and (not isinstance(mesh, int) or not 0 <= mesh < len(meshes)):
            raise ValueError(f"node {i}: invalid mesh reference")
        skin = node.get("skin")
        if skin is not None and (not isinstance(skin, int) or not 0 <= skin < len(skins)):
            raise ValueError(f"node {i}: invalid skin reference")
    source_hash = hashlib.sha256(raw).hexdigest()
    vrm = doc["extensions"]["VRMC_vrm"]
    meta = vrm.get("meta", {})
    bone_nodes = set()
    for skin in skins:
        for joint in skin.get("joints", []):
            if not isinstance(joint, int) or not 0 <= joint < len(nodes):
                raise ValueError("skin contains invalid joint node")
            bone_nodes.add(joint)
    parents = {}
    for i, node in enumerate(nodes):
        for child in node.get("children", []):
            if child in parents:
                raise ValueError("node has multiple parents")
            parents[child] = i
    def node_depth(index):
        seen = set()
        depth = 0
        current = index
        while current in parents:
            if current in seen:
                raise ValueError("node hierarchy contains a cycle")
            seen.add(current)
            current = parents[current]
            depth += 1
            if depth > len(nodes):
                raise ValueError("node hierarchy depth exceeds node count")
        return depth
    bones = []
    for index in sorted(bone_nodes, key=lambda item: (node_depth(item), item)):
        node = nodes[index]
        bones.append({"id": f"node:{index}", "name": str(node.get("name", f"node_{index}")),
                      "parent": f"node:{parents[index]}" if index in parents and parents[index] in bone_nodes else None,
                      "translation": node.get("translation", [0,0,0]),
                      "rotation": node.get("rotation", [0,0,0,1]),
                      "scale": node.get("scale", [1,1,1])})
    material_rows = []
    for i, material in enumerate(materials):
        pbr = material.get("pbrMetallicRoughness", {})
        material_rows.append({"id": f"material:{i}", "name": str(material.get("name", f"material_{i}")),
            "base_color": pbr.get("baseColorFactor", [1,1,1,1]),
            "metallic": pbr.get("metallicFactor", 1), "roughness": pbr.get("roughnessFactor", 1),
            "extensions": material.get("extensions", {})})
    texture_rows = []
    for i, texture in enumerate(textures):
        image_index = texture.get("source")
        if not isinstance(image_index, int) or not 0 <= image_index < len(images):
            raise ValueError(f"texture {i}: invalid image source")
        image = images[image_index]
        view_index = image.get("bufferView")
        if view_index is not None and (not isinstance(view_index, int) or not 0 <= view_index < len(views)):
            raise ValueError(f"image {image_index}: invalid bufferView")
        texture_rows.append({"id": f"texture:{i}", "mime_type": image.get("mimeType", "application/octet-stream"),
                             "image": image_index, "buffer_view": view_index, "uri": image.get("uri")})
    mesh_rows = []
    morph_rows = []
    for i, mesh in enumerate(meshes):
        primitives = []
        for pi, primitive in enumerate(mesh.get("primitives", [])):
            attrs = primitive.get("attributes", {})
            for semantic, accessor in attrs.items():
                if not isinstance(accessor, int) or not 0 <= accessor < len(accessors):
                    raise ValueError(f"mesh {i} primitive {pi}: invalid {semantic} accessor")
            index = primitive.get("indices")
            if index is not None and (not isinstance(index, int) or not 0 <= index < len(accessors)):
                raise ValueError(f"mesh {i} primitive {pi}: invalid index accessor")
            material = primitive.get("material")
            if material is not None and (not isinstance(material, int) or not 0 <= material < len(materials)):
                raise ValueError(f"mesh {i} primitive {pi}: invalid material")
            targets = primitive.get("targets", [])
            for ti, target in enumerate(targets):
                for semantic, accessor in target.items():
                    if not isinstance(accessor, int) or not 0 <= accessor < len(accessors):
                        raise ValueError(f"mesh {i} morph target {ti}: invalid accessor")
                names = mesh.get("extras", {}).get("targetNames", [])
                morph_rows.append({"id": f"mesh:{i}:morph:{ti}", "name": names[ti] if ti < len(names) else f"morph_{ti}",
                                   "mesh": f"mesh:{i}", "primitive": pi, "accessors": target})
            primitives.append({"mode": primitive.get("mode", 4), "attributes": attrs, "indices": index,
                               "material": f"material:{material}" if material is not None else None,
                               "targets": targets})
        mesh_rows.append({"id": f"mesh:{i}", "name": str(mesh.get("name", f"mesh_{i}")), "primitives": primitives})
    animation_rows = []
    for i, animation in enumerate(animations):
        duration = 0.0
        channels = []
        for channel in animation.get("channels", []):
            sampler_index = channel.get("sampler")
            if not isinstance(sampler_index, int) or not 0 <= sampler_index < len(animation.get("samplers", [])):
                raise ValueError(f"animation {i}: invalid sampler")
            sampler = animation["samplers"][sampler_index]
            input_index = sampler.get("input")
            if not isinstance(input_index, int) or not 0 <= input_index < len(accessors):
                raise ValueError(f"animation {i}: invalid input accessor")
            duration = max(duration, float(accessors[input_index].get("max", [0])[0]))
            channels.append({"target": channel.get("target", {}), "sampler": sampler})
        animation_rows.append({"id": f"animation:{i}", "name": str(animation.get("name", f"animation_{i}")),
                               "duration_seconds": duration, "channels": channels})
    return {"format":"CIF", "version":"1.0.0", "id":f"vrm:{source_hash[:24]}",
      "metadata":{"name":str(meta.get("name") or "Imported VRM"),"author":", ".join(meta.get("authors", [])),
                  "source_format":"VRM 1.0","extras":{"vrm_meta":meta,"extensions_used":doc.get("extensionsUsed",[]),"source_document":doc,"unsupported_extensions":[x for x in doc.get("extensionsUsed",[]) if x not in ("VRMC_vrm","VRMC_materials_mtoon","KHR_materials_unlit","KHR_texture_transform")]}},
      "coordinate_system":{"handedness":"right","up":"Y","forward":"Z"},
      "units":{"length":"meter","meters_per_unit":1.0},
      "meshes":mesh_rows,"skeleton":{"bones":bones},"materials":material_rows,"textures":texture_rows,
      "animations":animation_rows,"morph_targets":morph_rows,
      "facial_expressions":vrm.get("expressions",{}),"camera":None,
      "provenance":{"source_sha256":source_hash,"converter":"aetherion-character-pipeline/0.1"},
      "license":{"status":"unknown","name":meta.get("licenseUrl",""),"attribution":", ".join(meta.get("authors",[]))},
      "resources":[{"id":"vrm:glb-bin","kind":"buffer","byte_length":len(binary),"sha256":hashlib.sha256(binary).hexdigest()}]}

def inspect_avatar_project(source: str | Path | bytes) -> dict[str, Any]:
    raw = Path(source).read_bytes() if isinstance(source, (str, Path)) else bytes(source)
    if len(raw) > 16 * 1024 * 1024:
        raise ValueError("avatar project exceeds 16-MiB JSON limit")
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("avatar project must be a JSON object")
    # Project recipes are intentionally retained verbatim; no unsupported keys are discarded.
    if not isinstance(value.get("recipe", value), dict):
        raise ValueError("avatar project recipe must be an object")
    return {"format":"mazat-avatar-project","version":value.get("version"),"keys":sorted(value.keys()),
            "recipe":value.get("recipe",value),"source_sha256":hashlib.sha256(raw).hexdigest()}
