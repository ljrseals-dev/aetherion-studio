# Aetherion model capability matrix

This registry separates **task support**, **runtime compatibility**, **weight format**, and **hardware evidence**. A model family name alone does not prove that a particular checkpoint, quantization, loader and device combination works.

## Inspect the catalog

```bash
mingforge capabilities
mingforge capabilities --vram-gb 8
mingforge capabilities --vram-gb 24
```

## Ming GGUF is an alternative backend

The curated weight catalog includes `realrebelai/Ming-Image-Design-0.2_GGUFs` as `ming-design-02-gguf`. This does not replace `ming-design` or the official `MingCLI` path.

The GGUF entry is declared for **ComfyUI-GGUF only**. Do not pass these weights to stock `llama.cpp` or the existing official `infer.py` adapter on the assumption that generic GGUF support implies DiT support. The exact ComfyUI-GGUF loader, patched conversion/quantization provenance, text encoder, VAE, model revision and hashes must be recorded for each selected artifact.

The registry lists community quantization labels as candidates, not measured performance guarantees. A reported 8 GB W6A8 run is not evidence that GGUF Q4/Q2 variants fit the same machine. Aetherion-local measurements are required for peak VRAM, latency and image quality.

## Ideogram 4.6 Dev is an optional generation/editing backend

Aetherion registers Ideogram 4.6 Dev separately from Ming. Select it explicitly with
`mingforge ideogram-generate`; the existing `mingforge generate` and
`mingforge decompose` commands continue to use the official Ming adapters.

The official runtime is the upstream `ideogram-oss/ideogram4.6` checkout.
The BF16, FP8 and NF4 weight repositories are separate choices. FP8 and NF4
quantized weights are documented to fit a 24 GB GPU; NF4 requires NVIDIA or AMD.
BF16 is 38 GB and is the Diffusers-supported checkpoint. These are upstream
download/memory descriptions, not Aetherion hardware-fit guarantees. Run a
local benchmark for the exact GPU, driver, PyTorch build, precision and resolution.

The weight agreement is **Ideogram 4.6 Non-Commercial**. Commercial use is
limited to organizations below USD 1 million annual revenue, including affiliates;
offering the model as a hosted/API service requires a separate agreement.
Review the model agreement and acknowledge it explicitly before downloading or
running the weights. Code is Apache-2.0; weights have a separate license.

The upstream CLI warns that prompt/reference/output moderation is disabled when
Hive keys are not configured. Review `docs/safety.md` upstream and configure
the moderation keys required by your deployment policy; Aetherion does not
silently claim moderation is active.

## Capability status meanings

- `meets-declared-baseline`: measured VRAM meets a declared baseline. This is not a guarantee of successful inference.
- `candidate-no-discrete-gpu-baseline`: model/runtime may support CPU or other backends; measure the actual configuration.
- `unverified-requires-local-benchmark`: no defensible minimum VRAM is recorded for this exact combination.

## Model/runtime notes

- FLUX.1 Kontext [dev] and FLUX.1 Fill [dev] carry non-commercial developer-weight terms. Aetherion blocks CLI, managed, and weights-UI downloads until the user explicitly acknowledges the model terms. Use `--accept-license` on `models fetch` or `models download` after reviewing the model card. This records acknowledgment for the download job; it does not grant commercial rights.
- Qwen-Image-Edit is a separate 20B editing family; quantization artifacts need independent provenance and quality checks.
- SDXL has broad inpainting and ControlNet support. Do not assume the ComfyUI-GGUF loader is suitable for convolution-heavy SDXL components.
- Real-ESRGAN uses a restoration/upscaling path, not a text-to-image adapter.
- Wan video and Shap-E 3D are separate workloads with their own memory, export and benchmark requirements.

## Provenance record required before a model is promoted

Record model repository and immutable commit, selected filenames, SHA-256 hashes, license, conversion source, quantization method, runtime/loader versions, VAE/text encoder revisions, hardware, resolution, peak VRAM/RAM, latency and task-specific quality metrics. Text-heavy design evaluations must include exact-string OCR accuracy; paired image metrics alone do not measure typography fidelity.

Unknown compatibility is reported as unknown. This catalog does not claim real inference, quality parity, or a hardware fit that has not been tested.
