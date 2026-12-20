# MAZAT-01 repository discovery and architecture record

Discovery date: 2026-12-20. This is an initial source-tree and integration audit, not a claim that every source file or third-party asset has been exhaustively reviewed.

## Repository baselines

| Repository | Default branch | Audited base commit | Working branch | Current head |
|---|---|---|---|---|
| maravillalabs/mazat | main | 235ef9f24057759fb42347df7ea4d60bb1aef7cd | none (read-only upstream) | unchanged |
| ljrseals-dev/game-engine-files | main | bacade9434a7cd8f69746dff5a02de321033e238 | feat/mazat-character-assets-01 | 8aced188a6548fcf08c0dd0de86e4ee53b2c73ab |
| ljrseals-dev/aetherion-studio | main | e64223022ac7a2dcc134001ca41230c5cf6ea53f | feat/mazat-character-pipeline-01 | 29c2d61773f370f9d73f1b63c066e7553bfd54cd |
| ljrseals-dev/dc-sdk | main | b416709029274d089f09959502c8c863e0d7bb3e | feat/mazat-dreamcast-exporter-01 | a518322aea761787ba3b664805b1d541d9449b44 |

## Independent architecture inventory

### Mazat
- JavaScript ES modules; Node.js 24 is the documented development runtime.
- package scripts: npm ci, npm test, npm run build; Vite site build.
- Runtime dependencies include Three.js 0.180, @pixiv/three-vrm 3.5.4, MCP SDK 1.25, zod 4.6, meshoptimizer and fast-png.
- Source inspected: AGENTS.md, package.json, README, docs/compatibility.md, avatar/project/rig/shading modules, tools/mcp.js, compatibility manifest, agent skills and public library metadata.
- Existing MCP tools: list_items, search_stock, list_pieces, inspect_avatar, replace_item_texture, offset_item_surface, avatar_options, create_avatar.
- .avatar.json example is a compact project recipe with inputVrm, name and shading. Imported projects are retained as project data.
- VRM reader expects binary GLB / VRM 1.0, one embedded buffer and VRMC_vrm. Its parser is not a complete security validator for every glTF extension.
- Upstream AGENTS.md says do not open pull requests. Upstream source is read-only for this effort.
- No .vrm fixture is checked into the inspected repository tree. Current automated adapter fixtures are synthetic minimal GLBs.

### Unrealistic Engine
- Header-only C++17, standard library-only architecture.
- Existing reusable types include ue::anim::Skeleton, Pose, RetargetMap, animation bridge, resource manager and unlit software-renderer Material.
- Existing material type does not implement full MToon shading.
- CMake, CTest, GCC/Clang and sanitizer workflows exist.
- Open PRs #7, #9, #10, #12 and #18 overlap installation, animation/skeletal files, CMake and validation. Character work is isolated in new include/character paths; CMake registration is deferred.

### Aetherion Studio
- Python 3.10+ package, pytest, NumPy and Pillow; optional model and distillation dependencies.
- Existing image inference, layer decomposition, project planning, provenance/evidence and export infrastructure is retained.
- New character package is under mingforge/character_pipeline; image generation modules and pyproject are untouched.
- Open PRs #2, #7, #22 and #24 exist. PR #22 and #2 modify pyproject.toml; the character branch avoids that file.

### Dreamcast SDK
- Python tooling plus C11/C++17 platform and KallistiOS SH-4 targets.
- Existing KOS setup, platform contracts, build/deploy workflows and DC-ML code remain separate.
- Repository README reports missing gitlinks for engine/docs submodules; KOS-only setup is the documented constrained path.
- Open PRs #27–#32 include an active DC-ML-12 dependency chain. New exporter paths avoid the build orchestrator and submodule files.
- Zero remains untouched.

## Architecture and dependency map

Mazat VRM 1.0 / .avatar.json
    -> Aetherion CIF schema + bounded inspection + immutable source bundle
    -> CIF manifest + preserved original VRM binary
        -> Unrealistic Engine C++17 typed CharacterAsset (decoder still outstanding)
        -> DCA1 mesh-only conversion (current exporter)

CIF is the interchange boundary. The Aetherion Python implementation is authoring/conversion tooling, not a runtime dependency of Unrealistic Engine or KallistiOS. Dreamcast consumes the original VRM alongside a hash-matched CIF manifest in this first increment; it does not run VRM natively.

## Existing pull-request inventory at discovery

- Unrealistic Engine: #18 R3 implementation; #12 roadmap; #10 animation production runtime; #9 animation graph/skeletal retargeting; #7 installation foundation.
- Aetherion: #24 post-training scheduler; #22 Happy Little Worlds; #7 home-computer inference; #2 identity migration.
- Dreamcast SDK: #32 R6.5 KOS build acceptance; #31 R6.4 SH-4 build; #30 R6.3 build completion; #29 R6.2 runtime; #28 R6.1 acceptance; #27 README revert.
- Mazat: upstream guidance says not to open pull requests.

All new project pull requests are drafts. No PR was merged.

## Licensing and provenance

- Mazat source code declares MIT.
- Mazat README states characters created with Mazat may be used commercially without royalties or required attribution.
- Mazat README separately warns that third-party assets featured in Canopy Walk retain their own licenses and imported assets retain their original terms.
- public/library/index.json exposes asset IDs, paths and hashes but no per-item license field. tools/library-lock.json supplies group-level file counts, byte counts and SHA-256 digests, not individual license grants.
- Therefore code license, exported-character usage permission and individual source-asset licenses are separate records. Per-item asset licensing remains UNKNOWN until source provenance/credit notices are checked. Do not infer a blanket license for all bundled assets from the repository MIT license.

## Runtime and validation evidence

- Mazat npm ci / npm test / npm run build: NOT RUN in this integration session.
- Aetherion focused CIF/VRM, bundle and resource-path tests: PASS, GitHub Actions run 50611963815.
- Aetherion full pytest: FAIL on pre-existing import error in tests/test_fire_steel_forge.py; same failure reproduced on main at run 50610806367. Benchmark job passed.
- Unrealistic Engine focused C++17 compile and standalone acceptance: PASS, run 50611220650. Full native build, CTest and AddressSanitizer stages passed in run 50611220633; UndefinedBehaviorSanitizer test stage was still running at report time.
- Dreamcast exporter focused tests: PASS, run 50611854124.
- KOS cross-compile, PVR runtime, emulator and physical Dreamcast acceptance: NOT RUN.

## Phase 0 status

PARTIAL. Repository identities, baselines, key architecture files, relevant workflows, open PR inventories, runtime requirements and major license boundaries have been recorded. Full source-by-source review, all nested instructions in every possible dependency, all asset-level licenses and full Mazat build/test execution remain outstanding.
