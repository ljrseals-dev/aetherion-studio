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
