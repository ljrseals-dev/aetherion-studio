import hashlib
import json
from PIL import Image
from mingforge.layer_package import package_layer_outputs
from mingforge.offline_llm import SimulatedOfflineLLM
from mingforge.renderer import render
from mingforge.schemas import PipelineWeights

def test_vectorized_renderer_is_repeatable_and_valid():
    spec, _ = SimulatedOfflineLLM().generate_design("repeatable skyline")
    first = render(spec, PipelineWeights(), (192, 128))
    second = render(spec, PipelineWeights(), (192, 128))
    assert first.mode == "RGB" and first.size == (192, 128)
    assert list(first.getdata()) == list(second.getdata())

def test_renderer_rejects_invalid_dimensions():
    spec, _ = SimulatedOfflineLLM().generate_design("test")
    try:
        render(spec, PipelineWeights(), (0, 10))
    except ValueError as exc:
        assert "dimensions" in str(exc)
    else:
        raise AssertionError("zero-sized render must be rejected")

def test_layer_package_streaming_hash_matches_file(tmp_path):
    source = tmp_path / "layer.png"
    Image.new("RGBA", (32, 24), (20, 30, 40, 128)).save(source)
    output = tmp_path / "out"
    manifest = package_layer_outputs([source], output)
    item = manifest["layers"][0]
    digest = hashlib.sha256((output / item["file"]).read_bytes()).hexdigest()
    assert item["sha256"] == digest
    assert item["has_transparency"] is True
    assert item["alpha_coverage"] == 1.0
    assert json.loads((output / "layers.json").read_text())["layer_count"] == 1
