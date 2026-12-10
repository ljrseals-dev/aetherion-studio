# Aetherion model weights

Aetherion keeps model weights outside Git. The catalog records Hugging Face repository IDs, task roles, source links and license notes; it does not redistribute checkpoints or imply that every model is suitable for every GPU or commercial deployment.

## Install the optional downloader

```bash
python -m pip install -e ".[models]"
```

## Catalog and fetch

```bash
mingforge models list
mingforge models fetch flux3-klein
mingforge models fetch flux3-klein --include "model.safetensors" --include "config.json" --include "ae.safetensors" --include "text_encoder/*"
mingforge models fetch ming-design --revision <commit-or-tag>
mingforge models fetch ming-design --cache-dir /models/aetherion
mingforge models fetch ming-design --local-files-only
```

The downloader resolves the current Hub revision to a commit SHA before snapshot download and reports that revision. HF_TOKEN is read from the environment for gated/private repositories; tokens are never accepted as command-line arguments or written to the catalog. Downloads use the Hugging Face Hub cache and are not copied into the repository. Only IDs already present in models/registry.json can be fetched.

## Search for newly updated weights

```bash
mingforge models search
mingforge models search --days 7 --limit 30
mingforge models search --query "image editing" --days 14
```

This queries Hugging Face Hub for recently modified models tagged for image generation, editing, segmentation or depth estimation. Search results are discovery candidates, not trusted additions: review the model card, source organization, license, file formats, model code, safety history and hardware requirements before adding an entry to the curated registry. Search never downloads or executes a discovered model.

## Current catalog

| ID | Model | Purpose | License note |
|---|---|---|---|
| ming-design | inclusionAI/Ming-Image-0.2-Design | Design generation | MIT |
| ming-layer | inclusionAI/Ming-Image-0.2-Design-Layer | Layer decomposition | MIT |
| flux3-klein | Black Forest Labs FLUX 3 Image Klein | Generation and editing | FLUX Kommunity License; read terms |
| qwen-edit-2511 | Qwen-Image-Edit-2511 | Image editing | Apache-2.0 |
| z-image-turbo | Z-Image-Turbo | Fast image generation | Apache-2.0 |
| ideogram-46-dev | Ideogram 4.6 dev | Generation and editing | Non-commercial with limited revenue exception |
| depth-anything-v2-small | Depth Anything V2 Small | Depth estimation | Apache-2.0 |

Ming's original model IDs, upstream links and inference path remain unchanged. This catalog is additive and does not replace the MingForge generate or decompose commands.

## Security and provenance

- Model files are never committed to Git.
- The fetch interface accepts only curated catalog IDs; it does not accept arbitrary repository IDs.
- A fetch resolves and reports an immutable Hub commit revision before downloading.
- Search results are not automatically promoted into the trusted catalog.
- Prefer safetensors and documented inference code. Do not execute repository-provided Python model code as part of fetching.
- Review each model's license independently. Open weights does not mean unrestricted commercial use.
- For reproducible releases, record the resolved revision, catalog entry, license, cache path and any local SHA-256 audit in the experiment record.