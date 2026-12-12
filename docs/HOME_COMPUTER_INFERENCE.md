# Home-computer inference: honest hardware tiers

Aetherion can inspect the current machine and expose the upstream Ming device-placement controls. This is an access path, not a claim that every computer can run the full 6B model at useful speed.

## Inspect this computer

\`\`\`bash
mingforge hardware
\`\`\`

The report lists logical CPU count, detected system RAM, PyTorch availability, CUDA devices and VRAM when visible. Detection is advisory; it does not benchmark inference or guarantee that the model fits.

## CUDA workstation

The upstream validated class is one CUDA GPU with at least 80 GiB VRAM, BF16. Start with the defaults and record peak memory and latency.

## Smaller CUDA GPU

The official upstream CLI supports \`--device-map auto\` for the language-model component. The image-generation modules are still loaded on \`--device\` (normally \`cuda:0\`). Therefore automatic language-model placement is not full-pipeline CPU offload and does not guarantee a smaller GPU can fit the diffusion modules.

Example experimental attempt:

\`\`\`bash
mingforge generate --device cuda:0 --device-map auto --dtype float16 \\
  --width 1024 --height 1024 --prompt "A product design study" --out artifacts/low-vram
\`\`\`

This can still run out of VRAM. Float16 is a dtype choice, not a validated Ming quantization implementation. The repository does not currently convert Ming weights to INT8/INT4.

## CPU-only home computer

The upstream inference entry point exposes \`--device\` and \`--device-map none\`; Aetherion forwards these options. A CPU-only attempt is:

\`\`\`bash
mingforge generate --device cpu --device-map none --dtype float32 \\
  --width 1024 --height 1024 --prompt "A product design study" --out artifacts/cpu-experiment
\`\`\`

**Experimental / unvalidated.** Upstream documents CUDA-capable PyTorch and validates the 80 GiB CUDA class. Its model code contains CUDA autocast contexts. Although the explicit CPU device avoids the default CUDA-device selection path, successful end-to-end CPU inference is not established. It may be extremely slow, consume substantial RAM, or fail. Do not rely on it for production until tested on actual CPU-only hardware.

## What makes a regular PC practical

1. Keep the offline planner, Pillow renderer, mask operations, layer packaging, contact sheets and OpenRaster editing local; these already work without Ming weights.
2. Use a smaller image model that has a documented low-VRAM or CPU runtime when neural generation is required on limited hardware. Treat it as an alternate backend, not as Ming output.
3. Preserve Ming as the high-fidelity backend for an appropriately provisioned CUDA host.
4. Benchmark each backend with identical prompts, seeds where supported, image dimensions, output checks and measured wall-clock time, peak RAM and peak VRAM.
5. Do not claim quantized Ming, CPU Ming, or equivalent visual quality until the exact checkpoint/runtime combination passes end-to-end tests.

## Scope of this increment

This increment adds hardware reporting and forwards upstream device, device-map, GPU-count and dtype options. It does not patch upstream Ming, add unsupported quantization, download model weights, or claim that CPU inference passed.
