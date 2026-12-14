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


## Ideogram 4.6 Dev: optional generation and editing backend

Ideogram is available as an additional selectable backend; it does not replace
Ming generation or Ming layer decomposition. The model catalog exposes three
weight variants:

| Catalog ID | Hugging Face repository | Download size | Precision |
|---|---|---:|---|
| `ideogram-46-dev` | `ideogram-ai/Ideogram-4.6-dev` | 38 GB | BF16 |
| `ideogram-46-dev-fp8` | `ideogram-ai/Ideogram-4.6-dev-fp8` | 21 GB | FP8 |
| `ideogram-46-dev-nf4` | `ideogram-ai/Ideogram-4.6-dev-nf4` | 14 GB | NF4 |

Install the Aetherion model downloader, accept the license gate on the
corresponding Hugging Face model page, and authenticate with `hf auth login`
(or provide `HF_TOKEN` through the environment):

```bash
python -m pip install -e ".[models]"
mingforge models fetch ideogram-46-dev-fp8 --accept-license
# Or choose the BF16 or NF4 catalog ID.
```

Install the official inference code into a separate checkout/environment:

```bash
git clone https://github.com/ideogram-oss/ideogram4.6
python -m pip install -e ".[models]"
python -m pip install -e ./ideogram4.6
```

Install a PyTorch/torchvision build matching the target device before installing
the Ideogram project. Keep this environment isolated from Aetherion's base
dependencies; the upstream project has a distinct, rapidly evolving PyTorch and
Transformers dependency stack.

Choose Ideogram explicitly:

```bash
mingforge ideogram-generate \\
  --ideogram-repo /path/to/ideogram4.6 \\
  --precision fp8 \\
  --accept-license \\
  --prompt "A picturesque alpine lake at golden hour" \\
  --width 1536 --height 1024 \\
  --out artifacts/ideogram/alpine-lake.png
```

For an edit, pass one or more reference images:

```bash
mingforge ideogram-generate \\
  --ideogram-repo /path/to/ideogram4.6 \\
  --precision nf4 --accept-license \\
  --prompt "Make the sky warmer while preserving the composition" \\
  --reference-image assets/source.png \\
  --out artifacts/ideogram/edited.png
```

The CLI defaults to no magic-prompt expansion to avoid silently selecting a
prompt-rewriting service; opt in with `--magic-prompt` to use the upstream
local Qwen3-VL LoRA path. The output path is never overwritten. Reference
images remain local when using the upstream local magic-prompt mode or disabling
magic prompting. Do not configure a remote magic-prompt URL unless the user
intends to send prompt/reference data to that server.

Aetherion invokes the official upstream `run_inference.py` CLI. It does not
vendor or execute code from the downloaded weight snapshot. The upstream CLI
supports image generation and reference-image editing; Aetherion's adapter does
not claim that the weights have been downloaded or that inference has passed
until those steps are run on the target host.

## Direct3D-V3 1.1 built-in ComfyUI installer

The curated ID `direct3d-v3` points to [Comfy-Org/Direct3D-v3](https://huggingface.co/Comfy-Org/Direct3D-v3). Aetherion includes an installer that downloads a selected 1.1 weight profile from the pinned Hugging Face snapshot and copies the files into the standard ComfyUI model directories. The multi-gigabyte checkpoint files remain outside Git.

Install the optional downloader:

```bash
python -m pip install -e ".[models]"
```

Install the default INT8 1536 refinement stage and its DINOv3 encoder:

```bash
mingforge models install direct3d-v3 \\
  --comfyui-dir /path/to/ComfyUI \\
  --profile int8-1536 \\
  --accept-dinov3-license
```

Available built-in profiles:

| Profile | Downloaded components | Intended use |
|---|---|---|
| `int8-1536` | 1536 INT8 ConvRot + DINOv3 encoder | Smallest one-stage install |
| `int8-all` | 512, 1024, 1536 INT8 ConvRot + encoder | Full INT8 cascade |
| `bf16-1536` | 1536 BF16 + encoder | One-stage BF16 workflow |
| `bf16-all` | 512, 1024, 1536 BF16 + encoder | Full BF16 cascade |

The installer places diffusion checkpoints in `ComfyUI/models/diffusion_models/` and the encoder in `ComfyUI/models/clip_vision/`. It resolves the selected Hub ref to an immutable commit SHA, computes SHA-256 for every installed file, skips identical existing files, and refuses to overwrite different files unless `--overwrite` is supplied. The JSON result reports the pinned revision, installed paths and hashes.

**License gate:** Direct3D-V3 is MIT-licensed; the DINOv3 encoder is separately licensed by Meta. Review the [DINOv3 license](https://ai.meta.com/resources/models-and-libraries/dinov3-license/) and explicitly pass `--accept-dinov3-license` before downloading/installing a profile containing that encoder. The flag records acknowledgment; it does not grant rights beyond the license.

The installer supplies weights only. It does not install/update ComfyUI or its Direct3D-V3 nodes, generate the required coarse mesh, or run inference. Direct3D-V3 is a mesh-refinement stage: provide a compatible coarse mesh and a matching reference image. Use a ComfyUI build with Direct3D-V3 1.1 checkpoint support and follow the upstream workflow. Record the output revision and SHA-256 values with each production artifact.
