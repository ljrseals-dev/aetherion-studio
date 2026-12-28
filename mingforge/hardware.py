"""Portable hardware inventory. Detection is advisory, never proof of inference support."""
from __future__ import annotations

import os
import platform
from pathlib import Path
import sys


def _memory_info() -> dict:
    total = available = None
    try:
        if hasattr(os, "sysconf"):
            page_size = int(os.sysconf("SC_PAGE_SIZE"))
            total_pages = int(os.sysconf("SC_PHYS_PAGES"))
            free_pages = int(os.sysconf("SC_AVPHYS_PAGES"))
            if page_size > 0 and total_pages > 0:
                total = page_size * total_pages
                available = page_size * max(0, free_pages)
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    if total is None:
        try:
            values = {}
            for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
                key, _, rest = line.partition(":")
                if key in {"MemTotal", "MemAvailable"}:
                    values[key] = int(rest.split()[0]) * 1024
            total, available = values.get("MemTotal"), values.get("MemAvailable")
        except (OSError, ValueError, IndexError):
            pass
    try:
        import psutil  # optional; never make hardware reporting depend on it
        vm = psutil.virtual_memory()
        total, available = int(vm.total), int(vm.available)
    except Exception:
        pass
    return {"physical_ram_bytes": total, "available_ram_bytes": available,
            "memory_source": "psutil" if _psutil_available() else ("sysconf-or-proc-meminfo" if total else "unavailable")}


def _psutil_available() -> bool:
    try:
        import psutil  # noqa: F401
        return True
    except Exception:
        return False


def _cpu_features() -> list[str]:
    features = set()
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="ascii", errors="ignore").splitlines():
            key, sep, value = line.partition(":")
            if sep and key.strip().lower() in {"flags", "features"}:
                features.update(value.lower().split())
                break
    except OSError:
        pass
    return sorted(features)


def _torch_report() -> dict:
    result = {"torch_available": False, "torch_version": None, "cuda_available": False,
              "cuda_runtime_version": None, "cuda_devices": [], "mps_available": False,
              "mps_built": False, "torch_error": None}
    try:
        import torch
    except Exception as exc:
        result["torch_error"] = f"{type(exc).__name__}: {exc}"
        return result
    result["torch_available"] = True
    result["torch_version"] = str(torch.__version__)
    result["cuda_runtime_version"] = getattr(torch.version, "cuda", None)
    try:
        result["cuda_available"] = bool(torch.cuda.is_available())
        if result["cuda_available"]:
            for index in range(torch.cuda.device_count()):
                props = torch.cuda.get_device_properties(index)
                result["cuda_devices"].append({
                    "index": index, "name": props.name,
                    "total_vram_bytes": int(props.total_memory),
                    "compute_capability": [int(props.major), int(props.minor)],
                })
    except Exception as exc:
        result["cuda_error"] = f"{type(exc).__name__}: {exc}"
    try:
        mps = getattr(torch.backends, "mps", None)
        result["mps_built"] = bool(mps and mps.is_built())
        result["mps_available"] = bool(mps and mps.is_available())
    except Exception as exc:
        result["mps_error"] = f"{type(exc).__name__}: {exc}"
    return result


def hardware_report() -> dict:
    memory = _memory_info()
    torch_info = _torch_report()
    devices = torch_info["cuda_devices"]
    max_vram = max((d["total_vram_bytes"] for d in devices), default=0)
    apple_silicon = platform.system() == "Darwin" and platform.machine().lower() in {"arm64", "aarch64"}
    if max_vram >= 80 * 1024**3:
        profile = "ming-upstream-cuda-hardware-class-detected"
        guidance = "CUDA device meets the documented 80 GiB class; actual inference still requires a model run."
    elif devices:
        profile = "cuda-below-upstream-validated-class"
        guidance = "CUDA detected below the documented 80 GiB class. Ming fit is unverified; device-map auto does not offload all image modules."
    elif torch_info["mps_available"]:
        profile = "apple-mps-detected"
        guidance = "MPS detected. Ming MPS compatibility and actual inference are NOT VERIFIED."
    else:
        profile = "cpu-only-or-no-accelerator-detected"
        guidance = "No usable CUDA/MPS accelerator detected. Ming CPU inference is experimental and NOT VERIFIED."
    return {
        "platform": platform.platform(), "system": platform.system(),
        "machine": platform.machine(), "processor": platform.processor() or None,
        "logical_cpu_count": os.cpu_count(), "cpu_instruction_sets": _cpu_features(),
        "apple_silicon": apple_silicon, **memory, **torch_info,
        "recommended_profile": profile, "guidance": guidance,
        "inference_verified": False,
        "warning": "Hardware detection is not an inference test, benchmark, or model-compatibility guarantee.",
    }
