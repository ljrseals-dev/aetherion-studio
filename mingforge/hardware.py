"""Portable hardware inventory and conservative Ming inference guidance."""
from __future__ import annotations

import os
import platform
from pathlib import Path


def _system_memory_bytes() -> int | None:
    try:
        if hasattr(os, "sysconf"):
            pages = os.sysconf("SC_PHYS_PAGES")
            page_size = os.sysconf("SC_PAGE_SIZE")
            if isinstance(pages, int) and isinstance(page_size, int) and pages > 0 and page_size > 0:
                return pages * page_size
    except (OSError, ValueError, TypeError):
        pass
    try:
        for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    return None


def _torch_devices() -> dict:
    result = {"torch_available": False, "cuda_available": False, "cuda_devices": [], "mps_available": False}
    try:
        import torch
    except Exception as exc:
        result["torch_error"] = type(exc).__name__ + ": " + str(exc)
        return result
    result["torch_available"] = True
    try:
        result["cuda_available"] = bool(torch.cuda.is_available())
        if result["cuda_available"]:
            for index in range(torch.cuda.device_count()):
                props = torch.cuda.get_device_properties(index)
                result["cuda_devices"].append({
                    "index": index,
                    "name": props.name,
                    "total_vram_bytes": int(props.total_memory),
                    "compute_capability": [int(props.major), int(props.minor)],
                })
    except Exception as exc:
        result["cuda_error"] = type(exc).__name__ + ": " + str(exc)
    try:
        result["mps_available"] = bool(
            hasattr(torch.backends, "mps") and torch.backends.mps.is_available()
        )
    except Exception:
        result["mps_available"] = False
    return result


def hardware_report() -> dict:
    memory = _system_memory_bytes()
    devices = _torch_devices()
    gpus = devices["cuda_devices"]
    max_vram = max((item["total_vram_bytes"] for item in gpus), default=0)
    if max_vram >= 80 * 1024**3:
        profile = "ming-bf16-validated-hardware-class"
        guidance = (
            "This machine has a CUDA device in the upstream 80 GiB validated class. "
            "Use the default BF16 balanced placement, then benchmark actual peak memory."
        )
    elif gpus:
        profile = "cuda-below-upstream-validated-class"
        guidance = (
            "CUDA is available, but this GPU is below the upstream validated 80 GiB class. "
            "The upstream --device-map auto option applies to the language model; the image-generation "
            "modules remain on --device, so it is not a guarantee that Ming will fit. "
            "Try only as an explicitly experimental run and record peak VRAM/OOM outcomes."
        )
    else:
        profile = "cpu-only-or-non-cuda"
        guidance = (
            "The official Ming inference path is documented and validated for CUDA, not CPU-only. "
            "A CPU experiment can be attempted with --device cpu --device-map none --dtype float32, "
            "but it is unvalidated, may be extremely slow, and may fail on CUDA-specific operations. "
            "Do not describe it as supported until a real end-to-end test passes."
        )
    return {
        "platform": platform.platform(),
        "processor": platform.processor() or None,
        "logical_cpu_count": os.cpu_count(),
        "system_ram_bytes": memory,
        **devices,
        "recommended_profile": profile,
        "guidance": guidance,
        "cpu_experimental_command": (
            "mingforge generate --device cpu --device-map none --dtype float32 "
            "--width 1024 --height 1024 --prompt "describe your image""
        ),
        "official_reference": "https://github.com/inclusionAI/Ming-Image",
    }
