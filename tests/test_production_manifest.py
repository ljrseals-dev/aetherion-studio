import hashlib
import json

import pytest
from PIL import Image

from mingforge.production_manifest import create_image_manifest


def test_create_manifest_hashes_real_image_and_records_dimensions(tmp_path):
    image = tmp_path / "hero.png"
    Image.new("RGBA", (32, 16), (10, 20, 30, 255)).save(image)
    output = tmp_path / "hero.manifest.json"
    result = create_image_manifest(
        image, output, project_id="campaign", producer_version="0.3.0",
        model_id="inclusionAI/Ming-Image-0.2-Design",
        model_revision="immutable-revision", prompt="blue hour city", seed=42,
    )
    assert result["artifact"]["width"] == 32
    assert result["artifact"]["height"] == 16
    assert result["artifact"]["sha256"] == hashlib.sha256(image.read_bytes()).hexdigest()
    assert result["prompt_sha256"] == hashlib.sha256(b"blue hour city").hexdigest()
    assert json.loads(output.read_text()) == result


def test_manifest_refuses_overwrite_and_external_artifacts(tmp_path):
    image = tmp_path / "hero.png"
    Image.new("RGB", (2, 2)).save(image)
    output = tmp_path / "hero.json"
    create_image_manifest(image, output, project_id="p", producer_version="1")
    with pytest.raises(FileExistsError):
        create_image_manifest(image, output, project_id="p", producer_version="1")
    outside = tmp_path.parent / "outside.png"
    Image.new("RGB", (2, 2)).save(outside)
    with pytest.raises(ValueError, match="inside the manifest directory"):
        create_image_manifest(outside, tmp_path / "outside.json",
                              project_id="p", producer_version="1")


def test_model_manifest_requires_revision(tmp_path):
    image = tmp_path / "hero.png"
    Image.new("RGB", (2, 2)).save(image)
    with pytest.raises(ValueError, match="model_revision"):
        create_image_manifest(image, tmp_path / "hero.json", project_id="p",
                              producer_version="1", model_id="ming-design")
