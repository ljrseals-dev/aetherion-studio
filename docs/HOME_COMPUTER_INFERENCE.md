# Home-computer inference guidance

## What hardware detection means

Run:

```bash
aetherion hardware
```

The report inventories the host CPU, available system memory, PyTorch runtime, CUDA devices and VRAM, Apple Silicon identity, and PyTorch MPS availability when those details can be detected. Detection is advisory. It does not prove that a model can load, fit in memory, or complete generation.

## Ming-Image requirements and validated configuration

Aetherion invokes the official `inclusionAI/Ming-Image` inference repository. Its current upstream documentation requires Python 3.10 or newer and CUDA-capable PyTorch for full model inference. The documented minimum validated deployment is one CUDA GPU with at least 80 GiB of VRAM using BF16.

The 80 GiB configuration is an upstream validation statement, not a benchmark performed by Aetherion. This repository has not independently validated Ming inference on an 80 GiB device.

The Aetherion adapter forwards the upstream options:

- `--device`: inference device, such as `cuda:0`, `cpu`, or `mps`.
- `--device-map`: `balanced`, `none`, or `auto`.
- `--num-gpus`: visible GPU count required by balanced placement.
- `--dtype`: `bfloat16`, `float16`, or `float32`.

The upstream `balanced` placement mode is CUDA-oriented and requires the requested number of visible GPUs. It reserves GPU 0 for fixed image modules and shards the language-model layers. `auto` delegates language-model placement to the upstream model loader; it is not a guarantee of full-pipeline CPU offload. For a non-balanced experimental placement attempt, use `--device-map none`.

## Experimental device attempts

These commands select execution parameters; they do not guarantee compatibility or successful inference.

CPU attempt:

```bash
aetherion generate --device cpu --device-map none --dtype float32 \
  --width 1024 --height 1024 \
  --prompt "A product design study" \
  --out artifacts/cpu-experiment
```

Apple MPS attempt:

```bash
aetherion generate --device mps --device-map none --dtype float32 \
  --width 1024 --height 1024 \
  --prompt "A product design study" \
  --out artifacts/mps-experiment
```

The upstream project documents CUDA-capable PyTorch for full inference. CPU and Apple MPS support are therefore experimental and are **NOT VERIFIED** by this repository. Do not interpret a detected CPU, Apple Silicon processor, or available MPS backend as proof that Ming supports that device.

Smaller CUDA devices, including consumer GPUs, are also unverified unless the exact checkpoint, runtime, precision, dimensions, and generation task complete a real inference test. A successful CLI argument-forwarding test is not a model execution test.

## Recording a real inference result

A real inference verification record should capture:

- Exact Ming source commit and model revision.
- SHA-256 hashes for model files and relevant runtime artifacts.
- Python, PyTorch, CUDA, driver, and device versions.
- Backend, device placement, precision, and visible GPU count.
- Input prompt or input-image hash and requested dimensions.
- Output dimensions, file hashes, and alpha-channel characteristics.
- Wall-clock duration and peak CPU/GPU memory where available.
- Full command, exit status, stdout/stderr, and reproducibility details.

Mark unavailable hardware and unexecuted configurations as **NOT RUN**. A hardware inventory, mocked adapter test, or successful `--validate-only` check must never be recorded as successful image inference.

## Offline operation

Offline inference requires the complete model checkpoint and processor files to already exist locally. Use the adapter's `--offline` option to request local-files-only behavior. Aetherion does not silently download missing model weights during an offline generation request.

Model downloads are separate user-initiated operations. Verify model hashes, source provenance, and license terms independently; a successful download does not approve a model for use.


## Pinned-source and output acceptance gate

Production adapter invocations require the Ming-Image checkout to be a clean Git worktree at upstream commit
`041945f5c36d20cbf0fc6debc0a810a747e19644`. A missing Git revision, a different commit, or local modifications fail closed before the inference subprocess is started. This pins the inference code independently of the Hugging Face model revision supplied with `--revision`.

After a successful upstream process exit, the adapter accepts only newly created or changed PNG files. It decodes and verifies each PNG, records its dimensions, mode, alpha-channel presence, byte size, and SHA-256, and checks that text-to-image dimensions match the request. Old files already present in the output directory are not treated as current-run outputs.

Each accepted run writes `inference-evidence.json` in the output directory. It records the task, model and model revision, verified upstream source commit, prompt/input-image hashes, execution parameters, runtime versions, command, exit status, elapsed time, output hashes, and captured stdout/stderr. The report explicitly does not claim image quality or hardware compatibility. A mocked test fixture may bypass source pin verification through the Python constructor's test-only `expected_upstream_commit=None`; the public CLI does not expose that bypass.

This report proves that the configured subprocess returned success and that the listed output files passed structural PNG validation. It is not a substitute for a real GPU smoke test, visual review, or checkpoint/license approval.


## Immutable checkpoint revision requirement

Production Ming generation and layer-decomposition commands require `--revision` to be a full 40-character Hugging Face model commit SHA. Mutable branch names such as `main`, tags, omitted revisions, and abbreviated hashes are rejected before the upstream inference process starts. This pins the model repository revision independently from the already pinned Ming-Image source-code commit.

Example (replace the placeholder with the reviewed commit SHA for the selected checkpoint):

```bash
aetherion generate --revision <40-character-model-commit-sha> \\
  --prompt "A product design study" --out artifacts/ming-generation
```

The revision is recorded in `inference-evidence.json`. This commit pin makes the checkpoint reference immutable, but it is not a substitute for approving the checkpoint's license or recording SHA-256 hashes of the actual downloaded weight files. Those checks remain required before a checkpoint is approved for production use.


## Checkpoint byte-integrity and approval gate

Production Ming inference now requires a **materialized local checkpoint directory**, an approval manifest stored outside that directory, the manifest's independently pinned SHA-256, and an explicit accepted-license allowlist. The adapter verifies the exact file inventory and every file's size and SHA-256 before starting the upstream process, passes that verified local directory as upstream `--model`, then verifies it again after inference. A changed checkpoint prevents an accepted evidence record.

The manifest records:

- Model repository ID, immutable 40-character revision, variant, and task.
- Every regular checkpoint file's relative path, size, and SHA-256.
- License identifier and HTTPS source reference.
- Explicit approval status, approval authority, approval timestamp, and manifest creation timestamp.

The manifest is **not self-authenticating**. Keep its SHA-256 in a separate trusted location and supply that digest to every verification/inference command. If the manifest changes, its pinned digest no longer matches. This trust-anchor design does not provide a digital signature or prove that the named approver had legal authority; organizations needing cryptographic approval should sign the manifest through their own key-management process.

### Materialize and review before approval

Do not point the production adapter at a mutable Hub ID or an unverified Hub cache snapshot. Materialize the exact pinned snapshot into a dedicated local directory containing regular files (not symlinks). The verifier rejects symlinks, missing files, extra files, and altered bytes. Keep the manifest outside the checkpoint directory.

Review the model card and full license terms for the exact model and revision. The model catalog's license label is descriptive metadata, not approval. Do not use `MIT` or any other license identifier merely because it appears in the catalog; supply the identifier only after reviewing the authoritative license source and obtaining the required approval.

### Create the approval manifest

The following is an example workflow; replace all placeholders and timestamps with verified values. The `--approve-license` flag is an explicit operator attestation, not an automated legal review.

```bash
aetherion checkpoint-manifest \
  --checkpoint-dir /models/ming-design-materialized \
  --model-id inclusionAI/Ming-Image-0.2-Design \
  --revision <40-character-model-commit-sha> \
  --variant design \
  --task text-to-image \
  --license-id <reviewed-license-identifier> \
  --license-source-url <https-license-source-url> \
  --approved-by <approval-authority> \
  --approved-at <ISO-8601-time-with-timezone> \
  --created-at <ISO-8601-time-with-timezone> \
  --approve-license \
  --out approvals/ming-design-manifest.json
```

The command measures actual local file bytes and prints the manifest SHA-256. Record that digest outside the checkpoint directory and manifest (for example, in a reviewed deployment configuration). Never invent or copy hashes from a different snapshot.

Verify the approval manifest before inference:

```bash
aetherion checkpoint-verify \
  --checkpoint-dir /models/ming-design-materialized \
  --manifest approvals/ming-design-manifest.json \
  --manifest-sha256 <pinned-manifest-sha256> \
  --model-id inclusionAI/Ming-Image-0.2-Design \
  --revision <same-40-character-model-commit-sha> \
  --task text-to-image \
  --accepted-license <reviewed-license-identifier>
```

### Run generation with the verified snapshot

```bash
aetherion generate \
  --model inclusionAI/Ming-Image-0.2-Design \
  --revision <same-40-character-model-commit-sha> \
  --checkpoint-dir /models/ming-design-materialized \
  --checkpoint-manifest approvals/ming-design-manifest.json \
  --checkpoint-manifest-sha256 <pinned-manifest-sha256> \
  --accepted-license <reviewed-license-identifier> \
  --prompt "A product design study" \
  --out artifacts/ming-generation
```

For layer decomposition, create a separate manifest for the exact `inclusionAI/Ming-Image-0.2-Design-Layer` snapshot with task `layer-decompose`, then supply that manifest and its own pinned digest to `aetherion decompose`.

The inference evidence records the verified manifest digest and the verified checkpoint file inventory. The pre/post checks reduce the risk of a checkpoint changing during execution, but the local checkpoint directory must remain under trusted, non-concurrent control for the duration of the run. The manifest and digest do not prove image quality, model-card authenticity, legal compliance, or GPU compatibility.

A manifest can be generated only after a human has reviewed and explicitly attested to the license approval. A valid manifest with a license identifier is accepted only when that identifier is also explicitly included in the runtime `--accepted-license` allowlist.
