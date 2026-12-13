"""Memory-conscious packaging for actual Ming Design-Layer RGBA PNG outputs."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image, ImageOps, ImageDraw


def _sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def package_layer_outputs(files: list[Path], output_dir: str | Path) -> dict:
    """Package layers without loading encoded PNG files wholesale into RAM."""
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    layers = []
    sources = sorted(Path(file) for file in files)
    if not sources:
        raise ValueError("Ming did not produce any standalone layer PNGs")

    for index, source in enumerate(sources, start=1):
        target = output / f"layer_{index:02d}.png"
        with Image.open(source) as opened:
            image = opened.convert("RGBA")
            image.save(target, optimize=False)
            alpha_histogram = image.getchannel("A").histogram()
            opaque_or_transparent = alpha_histogram[0] + alpha_histogram[255]
            has_transparency = alpha_histogram[255] != image.width * image.height
            nonzero_alpha = image.width * image.height - alpha_histogram[0]
            layers.append({
                "index": index,
                "file": target.name,
                "source": str(source),
                "width": image.width,
                "height": image.height,
                "has_transparency": has_transparency,
                "alpha_coverage": round(nonzero_alpha / (image.width * image.height), 6),
                "sha256": _sha256_file(target),
            })

    # The contact sheet is bounded: each source is decoded, thumbnailed and released.
    thumb_width = 320
    thumb_height = 320
    columns = 3
    rows = (len(layers) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * thumb_width, rows * (thumb_height + 36)), (36, 39, 45))
    draw = ImageDraw.Draw(sheet)
    for index, item in enumerate(layers):
        with Image.open(output / item["file"]) as opened:
            thumb = ImageOps.contain(opened.convert("RGBA"), (thumb_width - 16, thumb_height - 16))
            cell = Image.new("RGBA", (thumb_width, thumb_height), (74, 74, 74, 255))
            cell.alpha_composite(thumb, ((thumb_width - thumb.width) // 2,
                                         (thumb_height - thumb.height) // 2))
            x = (index % columns) * thumb_width
            y = (index // columns) * (thumb_height + 36)
            sheet.paste(cell.convert("RGB"), (x, y))
            draw.text((x + 10, y + thumb_height + 8),
                      f"Layer {item['index']:02d}", fill=(245, 245, 245))
    sheet.save(output / "contact_sheet.jpg", quality=92)
    manifest = {
        "source": "Ming-Image-0.2-Design-Layer inference outputs",
        "layer_count": len(layers),
        "layers": layers,
        "contact_sheet": "contact_sheet.jpg",
    }
    (output / "layers.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest
