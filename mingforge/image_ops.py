"""Non-destructive mask utilities for RGBA image assets."""
from __future__ import annotations
from pathlib import Path
from PIL import Image, ImageFilter, ImageChops
import json

def refine_mask(mask_path: str | Path, output_path: str | Path, *,
                threshold: int | None = None, feather_radius: float = 0.0,
                invert: bool = False) -> dict:
    if threshold is not None and not 0 <= threshold <= 255:
        raise ValueError("threshold must be between 0 and 255")
    if feather_radius < 0 or feather_radius > 128:
        raise ValueError("feather_radius must be between 0 and 128")
    with Image.open(mask_path) as source:
        mask = source.convert("L")
    if invert:
        mask = ImageChops.invert(mask)
    if threshold is not None:
        mask = mask.point(lambda p: 255 if p >= threshold else 0)
    if feather_radius:
        mask = mask.filter(ImageFilter.GaussianBlur(feather_radius))
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    mask.save(target)
    hist = mask.histogram()
    total = mask.width * mask.height
    return {
        "file": str(target), "width": mask.width, "height": mask.height,
        "nonzero_coverage": round(sum(hist[1:]) / total, 6),
        "opaque_coverage": round(hist[255] / total, 6),
        "threshold": threshold, "feather_radius": feather_radius, "inverted": invert,
        "operation": "derived-mask; source-preserved"
    }

def apply_mask(image_path: str | Path, mask_path: str | Path,
               output_path: str | Path) -> Path:
    with Image.open(image_path) as source:
        image = source.convert("RGBA")
    with Image.open(mask_path) as source_mask:
        mask = source_mask.convert("L")
    if image.size != mask.size:
        raise ValueError("image and mask dimensions must match; resize explicitly first")
    image.putalpha(ImageChops.multiply(image.getchannel("A"), mask))
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target)
    return target
