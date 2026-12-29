# PR #7 reconciliation — AETHERION-MASTER-001

**Repository:** `ljrseals-dev/aetherion-studio`  
**Ground truth:** `main`  
**Baseline:** `e37b80531d1b1282da2590fead3b19b02eb739e9`  
**Reconciliation branch:** `aetherion/pr7-reconciliation`

## Historical PR #7 state

PR #7 remains open, targets `main`, and is currently reported by GitHub as non-mergeable. Its head is `4c65aca5d97960ac99193a8ce66b3a0606ba3658`; its base is `a43c14981195d2cf8a75c4d6a9af66ef81ac83f3`. The head is 16 commits ahead and 172 commits behind current main. The branches have diverged. Do not merge the historical branch directly.

The historical Actions run `49007049570` completed successfully. Its PR description reports 27 passing tests, but explicitly states those tests cover hardware reporting and command forwarding only. No real Ming checkpoint inference was run; CPU and smaller-GPU inference remain unvalidated.

## PR #16 status

PR #16 is merged. Its actual changes are present in current main, including the performance benchmark workflow, vectorized procedural renderer, model-cache behavior, and performance documentation. The current main test and MAZAT workflows both have successful push runs at the baseline inspected for this report.

## Main-versus-PR #7 reconciliation

The GitHub compare endpoint reports PR #7's branch as 16 commits ahead and 172 behind current main. Its non-merged file delta is limited to:

- `docs/HOME_COMPUTER_INFERENCE.md`
- `mingforge/cli.py`
- `mingforge/hardware.py`
- `mingforge/ming_adapter.py`
- `tests/test_home_hardware.py`
- `tests/test_pipeline.py`

Current main has since gained a larger model capability registry, Ideogram integration, managed model downloads, ComfyUI/GGUF adapters, evidence export, distillation workflows, and other work. These current-main changes must remain authoritative. The PR #7 patch is therefore a selective feature source, not a branch to rebase wholesale or merge.

## Porting decisions

1. Preserve the current CLI, model capability registry, Ideogram adapter, ComfyUI adapters, weight manager, distillation code, and existing tests.
2. Port hardware reporting as an independent module and expose it as `aetherion hardware` / `mingforge hardware`.
3. Add explicit Ming device, device-map, GPU-count, and dtype forwarding to the current Ming adapter for both generation and decomposition.
4. Keep device detection separate from model loading and actual inference. The report must never set inference verification to true.
5. Keep dtype choices limited to the upstream adapter's declared BF16/FP16/FP32 arguments. Do not claim INT8/INT4 support.
6. Keep CPU and MPS Ming inference unverified until an actual supported runtime and checkpoint complete a real inference test.
7. Do not treat `device-map auto` as full-pipeline CPU offload; the image-generation modules remain on the selected device.

## Acceptance and remaining gaps

The reconciliation tests exercise hardware-report behavior and exact CLI argument forwarding using a fake upstream command. They are not evidence of neural inference. Actual CPU-only, CUDA, RTX 3060 12 GB, Apple MPS, and M4 Mac mini inference remain **NOT RUN** in this environment. The 80 GiB upstream CUDA class is documentation context, not a locally reproduced benchmark.

No model weights are downloaded. No external repository is modified. PR #7 remains open and is not merged.
