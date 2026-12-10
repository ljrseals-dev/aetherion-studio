"""Layered OpenRaster (.ora) export for editable RGBA layer stacks."""
from __future__ import annotations
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, tostring
from zipfile import ZIP_STORED, ZIP_DEFLATED, ZipFile
from PIL import Image
import io

def export_openraster(layers: list[dict], output_path: str | Path) -> Path:
    """Export layers ordered bottom-to-top as an OpenRaster archive.

    Each layer mapping requires path and name; opacity (0..1) and visible are optional.
    Original source files are read only. The archive contains copied PNG layers.
    """
    if not layers:
        raise ValueError("at least one layer is required")
    loaded = []
    canvas_size = None
    for item in layers:
        source_path = Path(item["path"])
        if not source_path.is_file():
            raise FileNotFoundError(source_path)
        opacity = float(item.get("opacity", 1.0))
        if not 0.0 <= opacity <= 1.0:
            raise ValueError("layer opacity must be between 0 and 1")
        with Image.open(source_path) as opened:
            image = opened.convert("RGBA")
        if canvas_size is None:
            canvas_size = image.size
        if image.size != canvas_size:
            raise ValueError("all layers must have identical dimensions; resize explicitly first")
        loaded.append({
            "name": str(item.get("name") or source_path.stem),
            "opacity": opacity,
            "visible": bool(item.get("visible", True)),
            "image": image
        })
    width, height = canvas_size
    merged = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
    for item in loaded:
        if not item["visible"] or item["opacity"] == 0:
            continue
        layer = item["image"]
        if item["opacity"] < 1:
            alpha = layer.getchannel("A").point(lambda value: round(value * item["opacity"]))
            layer = layer.copy()
            layer.putalpha(alpha)
        merged = Image.alpha_composite(merged, layer)
    stack = Element("image", {"version": "0.0.1", "w": str(width), "h": str(height), "name": "MingForge export"})
    stack_node = SubElement(stack, "stack")
    for index, item in reversed(list(enumerate(loaded, start=1))):
        SubElement(stack_node, "layer", {
            "name": item["name"],
            "src": f"data/layer_{index:03d}.png",
            "x": "0", "y": "0",
            "opacity": str(item["opacity"]),
            "visibility": "visible" if item["visible"] else "hidden",
            "composite-op": "svg:src-over"
        })
    stack_xml = tostring(stack, encoding="utf-8", xml_declaration=True)
    thumb = merged.copy()
    thumb.thumbnail((256, 256))
    thumb_buffer = io.BytesIO()
    thumb.save(thumb_buffer, format="PNG")
    merged_buffer = io.BytesIO()
    merged.save(merged_buffer, format="PNG")
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(target, "w") as archive:
        archive.writestr("mimetype", "image/openraster", compress_type=ZIP_STORED)
        archive.writestr("stack.xml", stack_xml, compress_type=ZIP_DEFLATED)
        archive.writestr("mergedimage.png", merged_buffer.getvalue(), compress_type=ZIP_DEFLATED)
        archive.writestr("Thumbnails/thumbnail.png", thumb_buffer.getvalue(), compress_type=ZIP_DEFLATED)
        for index, item in enumerate(loaded, start=1):
            buffer = io.BytesIO()
            item["image"].save(buffer, format="PNG")
            archive.writestr(f"data/layer_{index:03d}.png", buffer.getvalue(), compress_type=ZIP_DEFLATED)
    return target
