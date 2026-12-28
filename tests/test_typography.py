import json
from pathlib import Path
from zipfile import ZipFile
from PIL import Image, ImageDraw
from mingforge.typography import typeset

def test_three_levels_and_behind_subject(tmp_path):
    Image.new("RGB", (1200, 800), "#283c5a").save(tmp_path / "p.jpg")
    mask = Image.new("L", (1200, 800))
    ImageDraw.Draw(mask).ellipse((250, 150, 550, 700), fill=255)
    mask.save(tmp_path / "m.png")
    spec = json.loads((Path(__file__).parents[1] / "examples/typeset.json").read_text())
    out = typeset(tmp_path / "p.jpg", spec, tmp_path / "out", subject_mask=tmp_path / "m.png")
    assert {"mimetype", "stack.xml"} <= set(ZipFile(out / "project.ora").namelist())
    for name in ("headline", "subhead", "body", "subject"):
        assert (out / f"{name}.png").exists()
    assert "LayerKind.TEXT" in (out / "photoshop.jsx").read_text()
