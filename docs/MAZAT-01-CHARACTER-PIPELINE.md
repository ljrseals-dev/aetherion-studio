# MAZAT-01 Character Pipeline — Aetherion foundation

## Purpose

Aetherion owns the first Python implementation of the engine-independent Character Intermediate Format (CIF). Mazat remains an upstream, read-only source project. The importer never edits a source .vrm or .avatar.json project.

## Current API

```python
from mingforge.character_pipeline import (
    inspect_avatar_project,
    inspect_vrm,
    write_vrm_bundle,
    load_character,
)

project = inspect_avatar_project("character.avatar.json")
character = inspect_vrm("character.vrm")
report = write_vrm_bundle("character.vrm", "exports/character-cif")
validated = load_character(open("exports/character-cif/character.cif.json", "rb").read())
```

The bundle contains:
- character.cif.json — canonical, deterministic CIF 1.0 manifest.
- source.vrm — byte-for-byte copy of the original VRM 1.0 GLB.
- conversion-report.json — explicit partial-conversion and unsupported-extension report.

A bundle destination must be empty or new. The original source file is never rewritten.

## CIF contract

CIF explicitly records:
- Stable character ID and metadata.
- Coordinate handedness, up/forward axes and meters-per-unit.
- Mesh primitives and glTF accessor references.
- Skeleton bones and local transforms.
- Material factors and retained material extensions.
- Texture/image references.
- Animation channels and morph target accessor references.
- Facial-expression metadata, provenance hashes and license state.
- Original glTF JSON in metadata extras so unrecognized source properties are not silently erased.

Canonical JSON uses UTF-8, sorted object keys, compact separators, finite numbers only and a final newline. Schema file: schemas/character-intermediate-format-1.0.schema.json.

## Security boundary

The current adapter enforces a 256 MiB VRM input limit, a 16 MiB JSON chunk limit, bounded collection counts, one embedded BIN buffer, validated GLB chunk boundaries, bufferView ranges, accessor references, node/skin/mesh/material/image references, and hierarchy cycle detection. Imported content is parsed as data only. No scripts are executed.

This is not yet a complete glTF conformance validator. Sparse accessor decoding, all extension semantics, independent image extraction and full binary geometry conversion remain outstanding. Source files are preserved so unsupported properties remain recoverable.

## Mazat source integration

The upstream Mazat repository documents Node.js 24, npm ci, npm test and npm run build. Its existing MCP server tools include inspect_avatar, replace_item_texture, offset_item_surface, avatar_options and create_avatar. The upstream AGENTS.md explicitly says not to open pull requests; this project therefore consumes Mazat as read-only upstream and does not modify that repository.

Mazat's example .avatar.json is a compact project recipe (inputVrm, name, shading). The project inspector retains the entire JSON object instead of attempting a lossy schema conversion.

## Status

PARTIAL. The CIF schema, deterministic serializer, structural validator, GLB/VRM inspector, .avatar.json inspector and immutable-source bundle writer are implemented. Dedicated CI tests pass. This is not yet a full VRM round-trip importer/exporter, MCP production service, asset variation editor or engine-neutral geometry decoder.
