"""Before/after CPU benchmarks for Aetherion's real local helper workloads."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import random
import statistics
import tempfile
import time
import tracemalloc
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from mingforge.layer_package import package_layer_outputs
from mingforge.offline_llm import SimulatedOfflineLLM
from mingforge.renderer import render
from mingforge.schemas import PipelineWeights


def _measure(callable_, repeats: int) -> dict:
    durations = []
    for _ in range(repeats):
        started = time.perf_counter()
        callable_()
        durations.append(time.perf_counter() - started)
    tracemalloc.start()
    callable_()
    _, peak_python_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {
        "median_seconds": statistics.median(durations),
        "min_seconds": min(durations),
        "max_seconds": max(durations),
        "peak_traced_python_bytes": peak_python_bytes,
        "repeats": repeats,
    }


def _legacy_render(spec, weights, size):
    """Frozen pre-optimization renderer for same-run baseline comparison."""
    width, height = size
    colors = [tuple(int(c.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
              for c in spec.palette]
    image = Image.new("RGB", size, colors[0])
    pixels = image.load()
    for y in range(height):
        t = y / max(1, height - 1)
        color = tuple(int(colors[0][i] * (1 - t) + colors[1][i] * t)
                      for i in range(3))
        for x in range(width):
            pixels[x, y] = color
    draw = ImageDraw.Draw(image, "RGBA")
    rng = random.Random(spec.seed)
    for layer in range(5):
        baseline = int(height * (0.40 + layer * 0.095))
        color = colors[(layer + 1) % len(colors)]
        points = [(0, height)]
        for x in range(0, width + 1, 32):
            y = baseline + int(math.sin(x / (75 + layer * 18) + layer) * 30) + rng.randint(-12, 12)
            points.append((x, y))
        points.append((width, height))
        draw.polygon(points, fill=(*color, int(75 + layer * 24 * weights.depth_separation)))
    cx, cy = int(width * 0.52), int(height * 0.47)
    radius = int(min(width, height) * (0.13 + 0.045 * weights.detail))
    draw.ellipse((cx-radius, cy-radius, cx+radius, cy+radius),
                 fill=(*colors[2], 245), outline=(*colors[3], 255),
                 width=max(2, int(5 * weights.edge_preservation)))
    for side in (0, 1):
        x0 = 0 if side == 0 else int(width * 0.78)
        x1 = int(width * 0.17) if side == 0 else width
        draw.polygon([(x0, height), (x0, int(height * 0.54)),
                      (x1, int(height * 0.69)), (x1, height)],
                     fill=(*colors[0], 235))
    overlay = Image.new("RGBA", size, (0, 0, 0, 0))
    overlay_draw = ImageDraw.Draw(overlay)
    for k in range(9):
        x = int(width * (0.25 + k * 0.055))
        overlay_draw.polygon([(cx, cy-radius), (x-18, 0), (x+18, 0)],
                             fill=(*colors[3], int(9 + 22 * weights.lighting)))
    image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")
    if weights.grain:
        pixels = image.load()
        amplitude = int(weights.grain * 30)
        for _ in range(int(width * height * weights.grain * 0.08)):
            x, y = rng.randrange(width), rng.randrange(height)
            delta = rng.randint(-amplitude, amplitude)
            old = pixels[x, y]
            pixels[x, y] = tuple(max(0, min(255, value + delta)) for value in old)
    if weights.detail < 0.25:
        image = image.filter(ImageFilter.GaussianBlur(1.2))
    return image


def _legacy_package(files: list[Path], output_dir: Path) -> dict:
    """Frozen pre-optimization package path used only for benchmark comparison."""
    output_dir.mkdir(parents=True, exist_ok=True)
    layers = []
    for index, source in enumerate(sorted(files), start=1):
        with Image.open(source) as opened:
            image = opened.convert("RGBA")
            target = output_dir / f"layer_{index:02d}.png"
            image.save(target)
            alpha = image.getchannel("A")
            layers.append({
                "index": index, "file": target.name, "source": str(source),
                "width": image.width, "height": image.height,
                "has_transparency": alpha.getextrema()[0] < 255,
                "alpha_coverage": round(int(np.count_nonzero(np.asarray(alpha) > 0))
                                        / (image.width * image.height), 6),
                "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            })
    thumb_w, thumb_h, columns = 320, 320, 3
    rows = (len(layers) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * thumb_w, rows * (thumb_h + 36)), (36, 39, 45))
    draw = ImageDraw.Draw(sheet)
    for index, item in enumerate(layers):
        with Image.open(output_dir / item["file"]) as opened:
            thumb = ImageOps.contain(opened.convert("RGBA"), (thumb_w - 16, thumb_h - 16))
            cell = Image.new("RGBA", (thumb_w, thumb_h), (74, 74, 74, 255))
            cell.alpha_composite(thumb, ((thumb_w-thumb.width)//2, (thumb_h-thumb.height)//2))
            x, y = (index % columns) * thumb_w, (index // columns) * (thumb_h + 36)
            sheet.paste(cell.convert("RGB"), (x, y))
            draw.text((x + 10, y + thumb_h + 8), f"Layer {item['index']:02d}",
                      fill=(245, 245, 245))
    sheet.save(output_dir / "contact_sheet.jpg", quality=92)
    manifest = {"source": "Ming-Image-0.2-Design-Layer inference outputs",
                "layer_count": len(layers), "layers": layers,
                "contact_sheet": "contact_sheet.jpg"}
    (output_dir / "layers.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def _comparison(before: dict, after: dict) -> dict:
    old, new = before["median_seconds"], after["median_seconds"]
    old_mem, new_mem = before["peak_traced_python_bytes"], after["peak_traced_python_bytes"]
    return {
        "speedup": old / new if new else None,
        "time_reduction_fraction": 1 - new / old if old else None,
        "traced_python_allocation_reduction_fraction": 1 - new_mem / old_mem if old_mem else None,
    }


def run(repeats: int = 3, sizes: tuple[int, ...] = (256, 512, 1024, 2048)) -> dict:
    if repeats < 1:
        raise ValueError("repeats must be positive")
    spec, _ = SimulatedOfflineLLM().generate_design("benchmark: layered skyline and focal orb")
    results = {
        "schema_version": 2,
        "baseline": "frozen pre-optimization implementation in this benchmark file",
        "environment": {"python": platform.python_version(), "platform": platform.platform(),
                        "processor": platform.processor(), "cpu_count": os.cpu_count()},
        "renderer": {}, "layer_packaging": {},
    }
    with tempfile.TemporaryDirectory(prefix="aetherion-bench-") as temporary:
        root = Path(temporary)
        for size in sizes:
            old_image = _legacy_render(spec, PipelineWeights(), (size, size))
            new_image = render(spec, PipelineWeights(), (size, size))
            before = _measure(lambda: _legacy_render(spec, PipelineWeights(), (size, size)), repeats)
            after = _measure(lambda: render(spec, PipelineWeights(), (size, size)), repeats)
            old_pixels = np.asarray(old_image, dtype=np.float32)
            new_pixels = np.asarray(new_image, dtype=np.float32)
            mse = float(np.mean((old_pixels - new_pixels) ** 2))
            results["renderer"][str(size)] = {
                "before": before, "after": after, "comparison": _comparison(before, after),
                "quality_delta": {"mse": mse, "psnr_db": 99.0 if mse == 0 else
                                  10.0 * math.log10((255.0 ** 2) / mse)},
            }
        for count in (4, 8):
            sources = []
            for index in range(count):
                path = root / f"source-{index:02d}.png"
                Image.new("RGBA", (1024, 1024),
                          (index * 20, 80, 140, 128 + index * 15)).save(path)
                sources.append(path)
            before_dir, after_dir = root / f"legacy-{count}", root / f"optimized-{count}"
            before = _measure(lambda: _legacy_package(sources, before_dir), repeats)
            after = _measure(lambda: package_layer_outputs(sources, after_dir), repeats)
            results["layer_packaging"][str(count)] = {
                "before": before, "after": after, "comparison": _comparison(before, after),
            }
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
