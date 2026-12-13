"""Reproducible CPU pipeline microbenchmarks; never invokes neural inference."""
from __future__ import annotations
import argparse, json, os, platform, statistics, tempfile, time, tracemalloc
from pathlib import Path
from PIL import Image
from mingforge.layer_package import package_layer_outputs
from mingforge.offline_llm import SimulatedOfflineLLM
from mingforge.renderer import render
from mingforge.schemas import PipelineWeights

def _measure(callable_, repeats: int) -> dict:
    durations, peak_python_bytes = [], 0
    for _ in range(repeats):
        tracemalloc.start()
        started = time.perf_counter()
        callable_()
        durations.append(time.perf_counter() - started)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        peak_python_bytes = max(peak_python_bytes, peak)
    return {"median_seconds": statistics.median(durations),
            "min_seconds": min(durations), "max_seconds": max(durations),
            "peak_traced_python_bytes": peak_python_bytes, "repeats": repeats}

def run(repeats: int = 3, sizes: tuple[int, ...] = (256, 512, 1024, 2048)) -> dict:
    if repeats < 1:
        raise ValueError("repeats must be positive")
    spec, _ = SimulatedOfflineLLM().generate_design("benchmark: layered skyline and focal orb")
    results = {"schema_version": 1, "environment": {
        "python": platform.python_version(), "platform": platform.platform(),
        "processor": platform.processor(), "cpu_count": os.cpu_count()},
        "renderer": {}, "layer_packaging": {}}
    with tempfile.TemporaryDirectory(prefix="aetherion-bench-") as temporary:
        root = Path(temporary)
        for size in sizes:
            results["renderer"][str(size)] = _measure(
                lambda size=size: render(spec, PipelineWeights(), (size, size)), repeats)
        for count in (4, 8):
            sources = []
            for index in range(count):
                path = root / f"source-{index:02d}.png"
                Image.new("RGBA", (1024, 1024),
                          (index * 20, 80, 140, 128 + index * 15)).save(path)
                sources.append(path)
            target = root / f"package-{count}"
            results["layer_packaging"][str(count)] = _measure(
                lambda sources=sources, target=target:
                    package_layer_outputs(sources, target), repeats)
    return results

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--output", default="artifacts/benchmarks/workloads.json")
    args = parser.parse_args()
    report = run(args.repeats)
    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    main()
