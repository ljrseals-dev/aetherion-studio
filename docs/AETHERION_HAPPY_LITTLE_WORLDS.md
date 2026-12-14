# Aetherion: Happy Little Worlds

## Status

The first implementation slice adds a deterministic landscape scene planner, read-only TreeGen asset discovery/validation, a dedicated CLI, a test suite, and an Unreal Editor vegetation placement adapter.

It does not yet generate terrain, water, mountains, cabins, painterly images, or complete Unreal levels. Neural image inference is not claimed by the procedural planner.

## TreeGen source contract

TreeGen is consumed as an external asset source. Extract its three Unreal packages into one folder, preserving the original directory structure. Do not edit the upstream FBX, texture, tree.json, or generator files.

The validator expects each extracted species folder to contain tree.json, LOD0 and LOD1 FBX entries, and BC/N/ORM texture entries for each declared part. It checks that referenced files exist and rejects path traversal. The current validator does not parse FBX geometry, prove collision contents, inspect texture channel semantics, or verify licenses; those require deeper asset-level validation.

TreeGen's own README documents 36 bundled species, two LODs, trunk collision, 512x512 PBR textures, and the generator's MIT/NOTICE files. See https://github.com/ljrseals-dev/TreeGen.

## Install and use

Install the project with its test extra:

    python -m pip install -e ".[test]"

Validate extracted TreeGen assets:

    aetherion-landscape validate-treegen --assets /path/to/TreeGen-Unreal/Trees --out artifacts/treegen-validation.json

Create a reproducible landscape plan:

    aetherion-landscape plan --concept "A quiet alpine lake beneath distant snow-capped peaks" --environment alpine_lake --season summer --time-of-day golden_hour --seed 42 --treegen-assets /path/to/TreeGen-Unreal/Trees --out artifacts/happy-little-world.json

Supported environments: alpine_lake, woodland_stream, meadow_hills, waterfall_valley, wilderness_cabin.

Supported seasons: spring, summer, autumn, winter.

Supported lighting presets: sunrise, golden_hour, overcast, twilight.

The planner uses a private seeded PRNG. The same brief and same asset inventory produce the same JSON plan. It deliberately reserves a central focal corridor and places foreground framing trees separately from midground woodland clusters.

## Unreal Editor integration

1. Import the extracted TreeGen pack using its original Scripts/TreeGen_ImportToUnreal.py inside Unreal Editor.
2. Generate a scene plan using the CLI above.
3. Run tools/unreal/aetherion_build_landscape.py inside Unreal Editor, passing the plan JSON path.
4. Inspect the Output Log for [Aetherion] messages.

The initial Unreal adapter only places existing /Game/TreeGen/<Asset>/SM_<Asset> static meshes. It does not modify source assets or delete actors. The script currently expects the plan path to be present as a quoted or unquoted .json argument in the editor command line; if a particular Unreal version does not expose that argument to the Python script, copy the path into plan_path as a local configuration.

## Tests

    pytest -q tests/test_landscape_planner.py

Tests cover deterministic output, seed variation, invalid briefs, required asset files, missing LODs, and path traversal rejection. These tests must be run in a local checkout before reporting them as passing.

## Next engineering slices

- Deep FBX validation: verify LOD mesh presence, UCX collision naming/geometry, coordinate conventions, and mesh hashes.
- Material/texture validation: inspect dimensions, channels, color-space expectations, and material-slot mappings.
- Expand scene planning into terrain profiles, water bodies, mountain layers, trails, cabins, rocks, and wildflower scatter.
- Add camera and lighting construction to Unreal.
- Add a separate painterly image-generation adapter using the existing Aetherion inference boundary; procedural previews must remain labeled as procedural.
- Add full scene manifests with source hashes, generator revision, plan hash, Unreal version, and import report.
