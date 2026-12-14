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

# Managed transfer with pause/resume/stop/cancel controls
mingforge models download ming-design
mingforge models jobs
mingforge models status <job-id>
mingforge models pause <job-id>
mingforge models resume <job-id>
mingforge models stop <job-id>
mingforge models cancel <job-id>
```

The downloader resolves the current Hub revision to a commit SHA before snapshot download and reports that revision. HF_TOKEN is read from the environment for gated/private repositories; tokens are never accepted as command-line arguments or written to the catalog. Downloads use the Hugging Face Hub cache and are not copied into the repository. Only IDs already present in models/registry.json can be fetched.

## Managed downloads: pause, resume, stop and cancel

Use `models download` to start a background transfer and receive a job ID. Pause/resume suspend and continue the worker on Linux/macOS. Stop terminates the transfer but retains its isolated Hugging Face cache; `resume` after stop starts a new worker against that cache. Cancel terminates the transfer and removes only that job's cache after the worker exits. Other job caches are not deleted.

The job record contains lifecycle state, PID, model ID, resolved revision after completion, snapshot path and log path. Hugging Face's snapshot downloader does not expose a stable byte-level progress callback through this wrapper, so status is lifecycle-based rather than a fabricated percentage. Managed controls require POSIX process signals; Windows can still use synchronous `models fetch`.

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
| depth-anything-v2-small | Depth Anything V2 Small | Depth estimation | Apache-2.0 |\n| direct3d-v3 | Comfy-Org/Direct3D-v3 | Image-to-3D mesh refinement | MIT; DINOv3 encoder has separate license |

Ming's original model IDs, upstream links and inference path remain unchanged. This catalog is additive and does not replace the MingForge generate or decompose commands.

## Security and provenance

- Model files are never committed to Git.
- The fetch interface accepts only curated catalog IDs; it does not accept arbitrary repository IDs.
- A fetch resolves and reports an immutable Hub commit revision before downloading.
- Search results are not automatically promoted into the trusted catalog.
- Prefer safetensors and documented inference code. Do not execute repository-provided Python model code as part of fetching.
- Review each model's license independently. Open weights does not mean unrestricted commercial use.
- For reproducible releases, record the resolved revision, catalog entry, license, cache path and any local SHA-256 audit in the experiment record.

## Managed downloads: pause, resume, stop and cancel

Start a managed job to receive a job ID:

```bash
mingforge models download ming-design --include "*.safetensors" --include "config.json" --exclude "*.bin"
mingforge models jobs
mingforge models status <job-id>
mingforge models pause <job-id>
mingforge models resume <job-id>
mingforge models stop <job-id>
mingforge models cancel <job-id>
```

- **Pause** suspends the worker process; **resume** continues it.
- **Stop** terminates the current transfer but retains its metadata and the shared Hugging Face cache. Resume restarts the worker against that same content-addressed cache.
- **Cancel** terminates the transfer but preserves the shared model cache. This is intentional: foreground fetches and other background jobs may reference the same model blobs; deleting a per-job cache would duplicate storage and bandwidth, while deleting a shared cache could corrupt another active workflow.
- Controls require POSIX process signals (Linux/macOS). On Windows, use synchronous `models fetch`.
- Status is lifecycle-based. Hugging Face's snapshot downloader does not expose a stable byte-progress callback through this wrapper, so the CLI does not invent a percentage.
- Each job records its model ID, requested/resolved revision, include/exclude filters, process ID, state, snapshot path and log path. All jobs use the same default Hugging Face cache as synchronous model fetches, allowing the Hub's content-addressed blobs and file locks to deduplicate repeated downloads.
- Managed downloads accept repeatable `--include` and `--exclude` file patterns, like synchronous fetch.

## Search for newly updated weights

```bash
mingforge models search
mingforge models search --days 7 --limit 30
mingforge models search --query "image editing" --days 14
```

This queries Hugging Face Hub for recently modified models tagged for image generation, editing, segmentation or depth estimation. Search never downloads or executes a discovered model. Review the model card, source organization, license, file formats, model code, safety history and hardware requirements before adding an entry to the curated registry.

## Catalog and provenance

- Model files are never committed to Git.
- Fetch accepts only curated catalog IDs, not arbitrary repository IDs.
- Online fetch resolves and reports an immutable Hub commit revision before downloading.
- Prefer safetensors and documented inference code. Fetch does not execute repository-provided Python model code.
- Review each model's license independently; open weights do not imply unrestricted commercial use.
- Record the resolved revision, catalog entry, license and local SHA-256 audit in experiment provenance.
- Ming-Image's original model IDs, inference adapter and layer-decomposition workflow remain unchanged.


## Direct3D-V3 1.1 (ComfyUI image-to-3D mesh refinement)

The curated ID `direct3d-v3` points to [Comfy-Org/Direct3D-v3](https://huggingface.co/Comfy-Org/Direct3D-v3). It is a ComfyUI-oriented single-file repack, not a generic Diffusers or llama.cpp checkpoint. The repository contains 512, 1024 and 1536 stages in BF16 and INT8-convrot variants, plus `dino_v3_vit_h_bf16.safetensors` for the vision encoder.

Typical ComfyUI destinations:

- Diffusion stages: `ComfyUI/models/diffusion_models/`
- DINOv3 vision encoder: `ComfyUI/models/clip_vision/`

Select only the files needed for the intended cascade; fetching the entire repository can consume tens of gigabytes. Example stage selection:

```bash
mingforge models fetch direct3d-v3 \
  --include "diffusion_models/direct3d_v3_1.1_512_int8_convrot.safetensors" \
  --include "diffusion_models/direct3d_v3_1.1_1024_int8_convrot.safetensors" \
  --include "diffusion_models/direct3d_v3_1.1_1536_int8_convrot.safetensors" \
  --include "clip_vision/dino_v3_vit_h_bf16.safetensors"
```

Use the BF16 filenames instead if that is the precision supported by the target workflow and hardware. The DINOv3 encoder is separately licensed; the Direct3D-V3 MIT notice does not override the encoder's license. This entry registers weights only. It does not install ComfyUI nodes, generate a coarse mesh, run inference, or validate an end-to-end export. Direct3D-V3 is a refinement stage; provide a compatible coarse mesh and follow the upstream ComfyUI workflow. Record the resolved Hub revision and SHA-256 hashes before production use.
