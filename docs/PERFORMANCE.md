# Performance and resource efficiency

## Workload contract

Supported performance workloads are separated:

1. Offline procedural rendering at 256², 512², 1024² and 2048².
2. Layer packaging with 4 and 8 1024² RGBA PNG layers, including alpha statistics, hashing and contact-sheet creation.
3. Teacher trajectory filtering and LoRA training (dataset/token-length dependent; report separately).
4. Actual Ming inference (GPU/model/runtime dependent; never infer its speed from CPU microbenchmarks).

Run the reproducible CPU workload suite:

```bash
python -m pip install -e ".[test]"
python benchmarks/benchmark_workloads.py --repeats 5 --output artifacts/benchmarks/workloads.json
```

The report runs frozen pre-optimization implementations and current implementations in the same CI process, with matching input sizes. It reports before/after median/min/max wall time, speedup, traced-Python-allocation deltas, and renderer image MSE/PSNR. Timing and allocation tracing are separate passes to avoid contaminating timing measurements. tracemalloc does not account for all NumPy/Pillow native allocations, GPU VRAM, model-cache storage, or network traffic. Use an OS process monitor and GPU telemetry for those dimensions.

## Implemented optimizations

- The procedural renderer computes its atmospheric gradient with NumPy broadcasting rather than nested Python loops over every pixel. Sparse grain coordinates and deltas are generated in batches. Output remains deterministic for a given spec and weights; the grain sequence is version-changed relative to earlier releases.
- Layer packaging uses Pillow's alpha histogram instead of converting the full alpha plane to a NumPy array, and hashes encoded PNGs in bounded chunks rather than reading each complete file into RAM.
- Background model downloads now share the same Hugging Face cache as foreground model fetches. The old per-job cache duplicated model blobs across jobs; cancelling a job no longer deletes shared cache content that other jobs may be using.
- LoRA SFT stores variable-length token sequences and pads only to the longest sequence in each batch, instead of padding every record to the global maximum length. This reduces token tensor and attention work when examples are shorter than the configured maximum length.

## Benchmark integrity and target limits

Do not report a 100x speedup or 99.9% CPU/RAM/storage/bandwidth reduction without controlled before/after measurements on the same hardware, exact model revisions, inputs, precision, output-quality gates, and repeated runs. These percentages are not credible universal targets for actual Ming inference: its 6B model weights, GPU kernels, sampling steps and output files impose hard lower bounds. The benchmark suite measures CPU helper workloads only, not GPU inference or network transfers. Its frozen reference functions are retained only as reproducible microbenchmark baselines; they are not production code.

Record baseline and candidate commit SHAs, machine/OS/CPU/GPU, model revision and cache state. Compare median latency, throughput, peak RSS, peak VRAM, disk bytes written, cache bytes added, network bytes received, and image/layer quality. Reject any speedup that changes the output contract or worsens quality beyond an explicitly accepted tolerance. Use at least five repetitions and report distributions, not only the best run.
