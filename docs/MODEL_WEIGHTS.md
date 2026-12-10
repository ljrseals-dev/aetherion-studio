# Aetherion model weights

Aetherion keeps model weights outside Git. The catalog records Hugging Face repository IDs, task roles, source links and license notes; it does not redistribute checkpoints or imply that every model is suitable for every GPU or commercial deployment.

## Install the optional downloader

```bash
python -m pip install -e ".[models]"
```

## Weights form: browse, filter and fetch

The model catalog is the source of truth for selectable weights. The current repository exposes the workflow through the Studio's model-catalog CLI; a graphical weights form is not present in this repository yet.

```bash
mingforge models list
mingforge models fetch flux3-klein
mingforge models fetch ming-design --revision <commit-or-tag>
mingforge models fetch ming-design --cache-dir /models/aetherion
mingforge models fetch ming-design --include "model.safetensors" --include "config.json"
mingforge models fetch ming-design --local-files-only
```

The `mingforge` compatibility executable remains available:

```bash
mingforge models list
mingforge models fetch ming-design
```

Fetch options include immutable revision pinning, cache location, include/exclude patterns, local-cache-only mode and force-download mode. HF_TOKEN is read from the environment for gated/private repositories; tokens are never accepted as command-line arguments or written to the catalog. Downloads use the Hugging Face Hub cache and are not copied into the repository. Only IDs already present in models/registry.json can be fetched.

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
- **Stop** terminates the current transfer but retains the job-specific cache. Resume restarts the worker and can reuse completed Hub cache objects.
- **Cancel** terminates the transfer and removes only that job's isolated cache after the worker exits. It does not delete other jobs' caches or files in a user-supplied shared cache.
- Controls require POSIX process signals (Linux/macOS). On Windows, use synchronous `models fetch`.
- Status is lifecycle-based. Hugging Face's snapshot downloader does not expose a stable byte-progress callback through this wrapper, so the CLI does not invent a percentage.
- Each job records its model ID, requested/resolved revision, include/exclude filters, process ID, state, snapshot path and log path.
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
