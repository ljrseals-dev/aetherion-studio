"""Vectorized procedural Pillow renderer for offline smoke tests and README samples.

This is a deterministic procedural renderer, not neural image generation.
"""
from __future__ import annotations

import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .schemas import DesignSpec, PipelineWeights


def _rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    if len(value) != 6:
        raise ValueError("palette colors must be six-digit RGB hex values")
    try:
        return tuple(int(value[index:index + 2], 16) for index in (0, 2, 4))
    except ValueError as exc:
        raise ValueError(f"invalid RGB palette color: {value}") from exc


def render(spec: DesignSpec, weights: PipelineWeights,
           size: tuple[int, int] = (1024, 1024)) -> Image.Image:
    """Render a deterministic procedural image using vectorized pixel operations."""
    weights.validate()
    width, height = size
    if width < 1 or height < 1:
        raise ValueError("render dimensions must be positive")
    colors = [_rgb(color) for color in spec.palette]
    if len(colors) < 4:
        raise ValueError("the procedural renderer requires at least four palette colors")

    # NumPy broadcasting replaces the former width*height Python pixel loop.
    vertical = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    top = np.asarray(colors[0], dtype=np.float32)[None, None, :]
    bottom = np.asarray(colors[1], dtype=np.float32)[None, None, :]
    gradient = np.broadcast_to(
        np.floor(top * (1.0 - vertical) + bottom * vertical).astype(np.uint8),
        (height, width, 3),
    ).copy()
    image = Image.fromarray(gradient, mode="RGB")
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
        alpha = int(75 + layer * 24 * weights.depth_separation)
        draw.polygon(points, fill=(*color, alpha))

    center_x, center_y = int(width * 0.52), int(height * 0.47)
    radius = int(min(width, height) * (0.13 + 0.045 * weights.detail))
    draw.ellipse(
        (center_x - radius, center_y - radius, center_x + radius, center_y + radius),
        fill=(*colors[2], 245),
        outline=(*colors[3], 255),
        width=max(2, int(5 * weights.edge_preservation)),
    )
    for side in (0, 1):
        x0 = 0 if side == 0 else int(width * 0.78)
        x1 = int(width * 0.17) if side == 0 else width
        draw.polygon(
            [(x0, height), (x0, int(height * 0.54)),
             (x1, int(height * 0.69)), (x1, height)],
            fill=(*colors[0], 235),
        )

    overlay = Image.new("RGBA", size, (0, 0, 0, 0))
    overlay_draw = ImageDraw.Draw(overlay)
    for index in range(9):
        x = int(width * (0.25 + index * 0.055))
        overlay_draw.polygon(
            [(center_x, center_y - radius), (x - 18, 0), (x + 18, 0)],
            fill=(*colors[3], int(9 + 22 * weights.lighting)),
        )
    image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")

    if weights.grain:
        # Sparse noise is generated in one vectorized batch. A separate RNG keeps
        # skyline geometry stable when grain settings change.
        count = int(width * height * weights.grain * 0.08)
        noise_rng = np.random.default_rng(spec.seed ^ 0x5EED5EED)
        xs = noise_rng.integers(0, width, size=count)
        ys = noise_rng.integers(0, height, size=count)
        deltas = noise_rng.integers(-int(weights.grain * 30),
                                    int(weights.grain * 30) + 1, size=count)
        pixels = np.asarray(image).copy()
        pixels[ys, xs] = np.clip(
            pixels[ys, xs].astype(np.int16) + deltas[:, None], 0, 255
        ).astype(np.uint8)
        image = Image.fromarray(pixels, mode="RGB")

    if weights.detail < 0.25:
        image = image.filter(ImageFilter.GaussianBlur(1.2))
    return image
