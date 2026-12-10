# MingForge Visual Design Production Studio

This increment adds a local-first creative-planning layer around the existing Ming-Image inference adapter.

## Scope and truthful boundaries

MingForge now has a project workspace format, a detailed visual-director prompt, and a structured Llama planning client. The planner produces a JSON production brief; it does not generate pixels, edit images, train weights, or animate video. Existing `generate` and `decompose` commands remain the actual Ming inference path. Rendering, layer packaging and project provenance are kept as distinct stages.

## Local Llama wrapper

The client speaks the OpenAI-compatible chat-completions API exposed by llama.cpp server (or another compatible local runtime). Default endpoint is loopback-only:

```bash
llama-server -m /models/llama-3.2-1b-instruct.Q4_K_M.gguf --host 127.0.0.1 --port 8080 -c 8192 --alias llama-3.2-1b-instruct
```

Use `configs/llama32-1b-local.json` as the checked-in reference. Environment overrides:

| Variable | Default |
|---|---|
| `MINGFORGE_LLAMA_BASE_URL` | `http://127.0.0.1:8080/v1` |
| `MINGFORGE_LLAMA_MODEL` | `llama-3.2-1b-instruct` |
| `MINGFORGE_LLAMA_TIMEOUT` | `120` |
| `MINGFORGE_LLAMA_MAX_TOKENS` | `1800` |
| `MINGFORGE_LLAMA_TEMPERATURE` | `0.25` |
| `MINGFORGE_LLAMA_TOP_P` | `0.9` |
| `MINGFORGE_LLAMA_API_KEY` | optional bearer token |
| `MINGFORGE_LLAMA_ALLOW_REMOTE` | set to `1` only when intentionally using a remote endpoint |

Remote endpoints are blocked by default. The wrapper does not send prompts to cloud services unless the operator explicitly overrides the loopback restriction. No telemetry is added.

### Important note about the supplied llama32-1b-arch ZIP

The supplied archive describes a tokenizer-agnostic PyTorch Llama 3.2 1B architecture and an AES-GCM encrypted safetensors-like container. Its README explicitly describes an architecture/reference scaffold and does not include model weights. A randomly initialized architecture is not a pretrained language model. MingForge therefore uses a trained GGUF checkpoint served by llama.cpp for practical planning; it does not pretend to load the archive's architecture as a pretrained model or silently decrypt its secure-weight format.

The archive's public config values are represented in its `configs/llama32_1b.json`: 128256 vocabulary, 2048 hidden size, 8192 intermediate size, 16 layers, 32 attention heads, 8 KV heads, 131072 maximum positions and 500000 RoPE theta. Those are architecture parameters, not inference-server settings. The local wrapper's 8192 context is a runtime choice and can be raised only when the selected model/server/hardware support it.

## Production prompt

The built-in director prompt asks for:
- concept, art direction, composition and visual hierarchy;
- camera/lens/framing and lighting;
- color palette, material and texture direction;
- exact typography requirements;
- foreground/subject/prop/background/shadow/effect layer plan;
- alpha expectations, z-order and occlusion notes;
- negative prompt and quality-control checks;
- assumptions where the brief is underspecified.

The model returns a structured JSON plan. Treat it as a draft for human review. It is not allowed to execute commands or modify the repository.

## Project workspace

```bash
mingforge studio-init --project projects/skyline-campaign --title "Skyline Campaign"
mingforge studio-plan --project projects/skyline-campaign \
  --brief "Create a premium architectural campaign for a timber pavilion at blue hour." \
  --aspect-ratio 16:9 --llama-config configs/llama32-1b-local.json
```

Workspace layout:

```text
project.json
briefs/
plans/
renders/
layers/
masks/
exports/
references/
reports/
```

The project manifest records the brief and plan SHA-256 hashes and labels the run `planned-not-rendered`. It never claims that a render exists.

## Next production adapters

The interfaces are intentionally staged for subsequent work:
1. editor/UI and undoable non-destructive layer operations;
2. mask refinement and segmentation adapters;
3. export adapters for layered interchange formats;
4. model registry and reproducible benchmark harness;
5. video/game-engine adapters with explicit capability declarations.

Each adapter must preserve source assets, record model/version/seed/settings, and distinguish real model output from procedural previews.


## Built-in creative presets and mask utilities

List the included starting points:

```bash
mingforge presets
```

Preset families include commercial, architecture, fashion, product, cinematic, game environments, sports action, documentary, editorial, infographic, character and automotive.

Create a derived mask without overwriting the source, optionally thresholding, feathering and inverting:

```bash
mingforge mask-refine --input source-mask.png --out project/masks/subject-soft.png \
  --threshold 12 --feather 1.5
mingforge mask-apply --input subject.png --mask project/masks/subject-soft.png \
  --out project/layers/subject-alpha.png
```

Mask application requires matching image/mask dimensions. The source image and original mask are preserved. These are deterministic image operations, not AI segmentation; segmentation model adapters remain a separate future integration.


## Editable layered export

When actual RGBA layer files exist, package them as an OpenRaster project (`.ora`), which can be opened by compatible raster editors such as Krita and GIMP:

```bash
mingforge export-ora \
  --layer "Background=project/layers/background.png" \
  --layer "Subject=project/layers/subject.png" \
  --layer "Foreground=project/layers/foreground.png" \
  --out project/exports/campaign.ora
```

Supply layers in bottom-to-top order. The exporter writes individual PNG layers, layer metadata, a merged preview and thumbnail. It refuses mismatched canvas dimensions and preserves the input files. It does not synthesize missing layers or claim segmentation has occurred.
