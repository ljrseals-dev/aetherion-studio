from PIL import Image
import pytest
from mingforge.image_ops import refine_mask, apply_mask
from mingforge.presets import PRESETS, get_preset

def test_all_visual_presets_are_available():
    assert {"commercial", "architecture", "fashion", "sports-action", "documentary"} <= set(PRESETS)
    assert "architectural" in get_preset("architecture").lower()
    with pytest.raises(ValueError):
        get_preset("not-a-preset")

def test_refine_mask_preserves_source_and_reports_metrics(tmp_path):
    source = tmp_path / "mask.png"
    Image.new("L", (12, 12), 255).save(source)
    target = tmp_path / "derived" / "mask.png"
    report = refine_mask(source, target, threshold=128, feather_radius=1.0)
    assert target.is_file() and source.is_file()
    assert report["operation"] == "derived-mask; source-preserved"
    assert report["width"] == 12

def test_apply_mask_requires_matching_dimensions(tmp_path):
    image = tmp_path / "image.png"; mask = tmp_path / "mask.png"
    Image.new("RGB", (8, 8), "red").save(image)
    Image.new("L", (4, 4), 255).save(mask)
    with pytest.raises(ValueError):
        apply_mask(image, mask, tmp_path / "out.png")
