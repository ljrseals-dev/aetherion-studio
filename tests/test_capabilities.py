import pytest

from mingforge.capabilities import assess_hardware, list_capabilities, validate_selection


def test_catalog_includes_ming_gguf_as_separate_runtime():
    item = next(x for x in list_capabilities() if x["id"] == "ming-design-02-gguf")
    assert item["runtimes"] == ["ComfyUI-GGUF"]
    assert "GGUF-Q4_K_M" in item["quantizations"]
    assert "local VRAM benchmark" in item["evidence"]


def test_ming_gguf_rejects_stock_llama_cpp_assumption():
    result = validate_selection("ming-design-02-gguf", "txt2img", "llama.cpp", "GGUF-Q4_K_M")
    assert not result["valid_candidate"]
    assert any("runtime" in issue for issue in result["violations"])


def test_sdxl_inpainting_candidate_is_explicit():
    result = validate_selection("sdxl", "inpaint", "ComfyUI", "FP16")
    assert result["valid_candidate"]


def test_invalid_task_is_reported_not_silently_accepted():
    result = validate_selection("real-esrgan", "txt2img", "NCNN", "FP16")
    assert not result["valid_candidate"]
    assert "txt2img" in result["violations"][0]


def test_unknown_vram_never_claims_model_fit():
    report = assess_hardware(None)
    assert report["hardware_tier"] == "unknown"
    assert all(x["status"] == "unverified-requires-local-benchmark"
               for x in report["models"] if x["model_id"] != "real-esrgan")


def test_hardware_tier_boundaries():
    assert assess_hardware(8)["hardware_tier"] == "8gb"
    assert assess_hardware(24)["hardware_tier"] == "24gb"
    assert assess_hardware(48)["hardware_tier"] == "40gb-plus"


def test_unknown_model_rejected():
    with pytest.raises(ValueError, match="Unknown capability model"):
        validate_selection("not-real", "txt2img", "Diffusers", "BF16")


def test_flux_kontext_requires_license_acknowledgment():
    result = validate_selection("flux-kontext-dev", "img2img", "Diffusers", "FP8")
    assert result["license_acknowledgment_required"] is True
    assert any("license acknowledgment" in item for item in result["violations"])


def test_flux_fill_is_a_distinct_inpainting_model():
    result = validate_selection("flux-fill-dev", "inpaint", "ComfyUI", "BF16")
    assert result["valid_candidate"] is False
    assert result["license_acknowledgment_required"] is True


def test_flux_kontext_can_be_enabled_after_explicit_license_acknowledgment():
    result = validate_selection(
        "flux-kontext-dev", "img2img", "Diffusers", "FP8",
        license_acknowledged=True,
    )
    assert result["valid_candidate"] is True
    assert result["license_acknowledged"] is True
    assert not any("license acknowledgment" in item for item in result["violations"])


def test_direct3d_v3_is_registered_as_comfyui_mesh_refinement():
    result = validate_selection("direct3d-v3", "mesh-refinement", "ComfyUI", "INT8-convrot")
    assert result["valid_candidate"] is True
    assert "DINOv3" in result["license"]

def test_ideogram_is_a_separate_selectable_backend_with_license_gate():
    result = validate_selection(
        "ideogram-46-dev", "txt2img", "official-ideogram4.6", "FP8"
    )
    assert result["valid_candidate"] is False
    assert result["license_acknowledgment_required"] is True
    assert any("license acknowledgment" in item for item in result["violations"])
    accepted = validate_selection(
        "ideogram-46-dev", "img2img", "official-ideogram4.6", "NF4",
        license_acknowledged=True,
    )
    assert accepted["valid_candidate"] is True


