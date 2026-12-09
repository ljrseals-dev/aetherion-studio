"""Validation and packaging for actual Ming Design-Layer RGBA PNG outputs."""
from __future__ import annotations
from pathlib import Path
from PIL import Image, ImageOps, ImageDraw
import numpy as np
import json, hashlib

def package_layer_outputs(files: list[Path], output_dir: str | Path) -> dict:
    out=Path(output_dir)
    out.mkdir(parents=True,exist_ok=True)
    layers=[]
    for index, source in enumerate(sorted(Path(f) for f in files), start=1):
        with Image.open(source) as opened:
            im=opened.convert("RGBA")
            target=out/f"layer_{index:02d}.png"
            im.save(target)
            alpha=im.getchannel("A")
            layers.append({
                "index": index, "file": target.name, "source": str(source),
                "width": im.width, "height": im.height,
                "has_transparency": alpha.getextrema()[0] < 255,
                "alpha_coverage": round(int(np.count_nonzero(np.asarray(alpha) > 0))/(im.width*im.height), 6),
                "sha256": hashlib.sha256(target.read_bytes()).hexdigest()
            })
    if not layers:
        raise ValueError("Ming did not produce any standalone layer PNGs")
    # Contact sheet is a review artifact, not an inferred or synthetic layer.
    thumb_w=320; thumb_h=320; cols=3; rows=(len(layers)+cols-1)//cols
    sheet=Image.new("RGB",(cols*thumb_w,rows*(thumb_h+36)),(36,39,45))
    draw=ImageDraw.Draw(sheet)
    for i,item in enumerate(layers):
        with Image.open(out/item["file"]) as opened:
            thumb=ImageOps.contain(opened.convert("RGBA"),(thumb_w-16,thumb_h-16))
            cell=Image.new("RGBA",(thumb_w,thumb_h),(74,74,74,255))
            cell.alpha_composite(thumb,((thumb_w-thumb.width)//2,(thumb_h-thumb.height)//2))
            x=(i%cols)*thumb_w; y=(i//cols)*(thumb_h+36)
            sheet.paste(cell.convert("RGB"),(x,y))
            draw.text((x+10,y+thumb_h+8),f"Layer {item['index']:02d}",fill=(245,245,245))
    sheet.save(out/"contact_sheet.jpg",quality=92)
    manifest={"source":"Ming-Image-0.2-Design-Layer inference outputs",
              "layer_count":len(layers),"layers":layers,
              "contact_sheet":"contact_sheet.jpg"}
    (out/"layers.json").write_text(json.dumps(manifest,indent=2))
    return manifest
