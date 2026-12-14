"""Evidence-aware model/task/runtime capability registry.

This module reports candidates, not guaranteed compatibility or performance.
Only explicitly declared model/runtime pairs are returned as supported candidates.
"""
from __future__ import annotations

from typing import Any

CAPABILITY_CATALOG: dict[str, dict[str, Any]] = {
    "ming-design": {
        "name": "Ming-Image-0.2-Design", "tasks": ["txt2img"],
        "runtimes": ["official-ming"], "quantizations": ["BF16"],
        "license": "MIT", "minimum_vram_gb": 80, "evidence": "upstream validated BF16 class",
    },
    "ideogram-46-dev": {
        "name": "Ideogram 4.6 Dev", "tasks": ["txt2img", "img2img", "instruction-edit", "reference-edit"],
        "runtimes": ["official-ideogram4.6"], "quantizations": ["BF16", "FP8", "NF4"],
        "license": "Ideogram 4.6 Non-Commercial", "license_acknowledgment_required": True,
        "minimum_vram_gb": None,
        "evidence": "official upstream CLI supports generation and reference-image editing; hardware fit requires local benchmark",
    },
    "ming-design-02-gguf": {
        "name": "Ming-Image-Design-0.2 GGUF (community)", "tasks": ["txt2img"],
        "runtimes": ["ComfyUI-GGUF"], "quantizations": ["GGUF-Q8_0", "GGUF-Q6_K", "GGUF-Q5_K_M", "GGUF-Q4_K_M", "GGUF-Q2_K"],
        "license": "upstream/model-card terms; community conversion provenance requires review",
        "minimum_vram_gb": None, "evidence": "community artifact; local VRAM benchmark required",
    },
    "flux-kontext-dev": {
        "name": "FLUX.1 Kontext [dev]", "tasks": ["img2img", "instruction-edit", "reference-edit"],
        "runtimes": ["Diffusers", "ComfyUI", "TensorRT"], "quantizations": ["BF16", "FP8", "FP4"],
        "license": "FLUX.1-dev non-commercial terms", "license_acknowledgment_required": True,
        "minimum_vram_gb": None,
        "evidence": "runtime and hardware depend on exact checkpoint/build",
    },
    "flux-fill-dev": {
        "name": "FLUX.1 Fill [dev]", "tasks": ["inpaint"],
        "runtimes": ["Diffusers", "ComfyUI"], "quantizations": ["BF16", "FP8"],
        "license": "FLUX.1-dev non-commercial terms", "license_acknowledgment_required": True,
        "minimum_vram_gb": None, "evidence": "mask-driven fill; exact build requires local benchmark",
    },
    "qwen-edit-2511": {
        "name": "Qwen-Image-Edit-2511", "tasks": ["img2img", "instruction-edit", "text-edit"],
        "runtimes": ["Diffusers", "ComfyUI"], "quantizations": ["BF16", "FP8", "INT8", "GGUF-Q8_0", "GGUF-Q6_K", "GGUF-Q4_K_M"],
        "license": "Apache-2.0", "minimum_vram_gb": None,
        "evidence": "quantized artifacts and exact workflows require per-artifact validation",
    },
    "z-image-turbo": {
        "name": "Z-Image-Turbo", "tasks": ["txt2img", "controlnet"],
        "runtimes": ["Diffusers", "ComfyUI"], "quantizations": ["BF16", "FP8"],
        "license": "Apache-2.0", "minimum_vram_gb": None,
        "evidence": "ControlNet workflow and VRAM are variant-specific; benchmark locally",
    },
    "sdxl": {
        "name": "Stable Diffusion XL", "tasks": ["txt2img", "img2img", "inpaint", "controlnet", "reference"],
        "runtimes": ["Diffusers", "ComfyUI"], "quantizations": ["FP16", "BF16", "FP8"],
        "license": "OpenRAIL++", "minimum_vram_gb": None,
        "evidence": "mature extension ecosystem; quantization compatibility is implementation-specific",
    },
    "real-esrgan": {
        "name": "Real-ESRGAN", "tasks": ["upscale", "restore"],
        "runtimes": ["NCNN", "PyTorch", "OpenVINO"], "quantizations": ["FP16", "FP32", "INT8"],
        "license": "BSD-3-Clause", "minimum_vram_gb": 0,
        "evidence": "CPU/GPU backend and model variant determine resource use",
    },
    "wan-2.1-1.3b": {
        "name": "Wan 2.1 T2V 1.3B", "tasks": ["video"],
        "runtimes": ["Diffusers", "ComfyUI"], "quantizations": ["BF16", "FP8"],
        "license": "Apache-2.0", "minimum_vram_gb": None,
        "evidence": "offload and resolution materially affect memory; local benchmark required",
    },
    "direct3d-v3": {
        "name": "Direct3D-V3 1.1 (Comfy-Org repack)", "tasks": ["3d-image", "mesh-refinement"],
        "runtimes": ["ComfyUI"], "quantizations": ["BF16", "INT8-convrot"],
        "license": "MIT (Direct3D-V3); DINOv3 encoder has separate DINOv3 License",
        "minimum_vram_gb": None,
        "evidence": "Comfy-Org repack lists 512/1024/1536 stages; exact workflow, precision and hardware require local validation",
    },
    "shap-e": {
        "name": "Shap-E", "tasks": ["3d-text", "3d-image"],
        "runtimes": ["Diffusers", "PyTorch"], "quantizations": ["FP32", "FP16"],
        "license": "MIT", "minimum_vram_gb": None,
        "evidence": "3D output conversion/export is a separate pipeline stage",
    },
}

TASK_LABELS = {
    "txt2img": "Text to image", "img2img": "Image to image",
    "instruction-edit": "Instruction editing", "text-edit": "Text-preserving edit",
    "inpaint": "Inpainting/outpainting", "controlnet": "Structural control",
    "reference": "Reference conditioning", "reference-edit": "Reference-guided editing",
    "upscale": "Super-resolution", "restore": "Restoration", "video": "Video generation",
    "3d-text": "Text to 3D", "3d-image": "Image to 3D", "mesh-refinement": "3D mesh refinement",
}


def list_capabilities() -> list[dict[str, Any]]:
    return [{"id": key, **value} for key, value in CAPABILITY_CATALOG.items()]


def assess_hardware(vram_gb: float | None) -> dict[str, Any]:
    """Return conservative tier guidance; unknown VRAM is never treated as fit."""
    if vram_gb is None:
        tier = "unknown"
    elif vram_gb < 6:
        tier = "below-6gb"
    elif vram_gb < 8:
        tier = "6gb"
    elif vram_gb < 12:
        tier = "8gb"
    elif vram_gb < 16:
        tier = "12gb"
    elif vram_gb < 24:
        tier = "16gb"
    elif vram_gb < 40:
        tier = "24gb"
    else:
        tier = "40gb-plus"
    candidates = []
    for model_id, item in CAPABILITY_CATALOG.items():
        minimum = item["minimum_vram_gb"]
        if minimum is not None and vram_gb is not None and vram_gb >= minimum:
            status = "meets-declared-baseline"
        elif minimum == 0:
            status = "candidate-no-discrete-gpu-baseline"
        else:
            status = "unverified-requires-local-benchmark"
        candidates.append({"model_id": model_id, "status": status,
                           "tasks": item["tasks"], "runtimes": item["runtimes"],
                           "quantizations": item["quantizations"]})
    return {"vram_gb": vram_gb, "hardware_tier": tier,
            "policy": "candidate matrix only; no inference-fit guarantee",
            "models": candidates}


def validate_selection(model_id: str, task: str, runtime: str, quantization: str, *, license_acknowledged: bool = False) -> dict[str, Any]:
    if model_id not in CAPABILITY_CATALOG:
        raise ValueError(f"Unknown capability model: {model_id}")
    model = CAPABILITY_CATALOG[model_id]
    violations = []
    if task not in model["tasks"]:
        violations.append(f"task '{task}' is not declared for {model_id}")
    if runtime not in model["runtimes"]:
        violations.append(f"runtime '{runtime}' is not declared for {model_id}")
    if quantization not in model["quantizations"]:
        violations.append(f"quantization '{quantization}' is not declared for {model_id}")
    acknowledgment_required = bool(model.get("license_acknowledgment_required", False))
    if acknowledgment_required and not license_acknowledged:
        violations.append("license acknowledgment required before enabling this model")
    return {"valid_candidate": not violations, "violations": violations,
            "evidence": model["evidence"], "license": model["license"],
            "license_acknowledgment_required": acknowledgment_required,
            "license_acknowledged": bool(license_acknowledged)}
