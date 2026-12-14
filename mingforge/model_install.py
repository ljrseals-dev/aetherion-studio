from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any

from .model_catalog import DEFAULT_CACHE, fetch_model

DIRECT3D_V3_PROFILES: dict[str, tuple[str, ...]] = {
    "int8-1536": (
        "diffusion_models/direct3d_v3_1.1_1536_int8_convrot.safetensors",
        "clip_vision/dino_v3_vit_h_bf16.safetensors",
    ),
    "int8-all": (
        "diffusion_models/direct3d_v3_1.1_512_int8_convrot.safetensors",
        "diffusion_models/direct3d_v3_1.1_1024_int8_convrot.safetensors",
        "diffusion_models/direct3d_v3_1.1_1536_int8_convrot.safetensors",
        "clip_vision/dino_v3_vit_h_bf16.safetensors",
    ),
    "bf16-1536": (
        "diffusion_models/direct3d_v3_1.1_1536_bf16.safetensors",
        "clip_vision/dino_v3_vit_h_bf16.safetensors",
    ),
    "bf16-all": (
        "diffusion_models/direct3d_v3_1.1_512_bf16.safetensors",
        "diffusion_models/direct3d_v3_1.1_1024_bf16.safetensors",
        "diffusion_models/direct3d_v3_1.1_1536_bf16.safetensors",
        "clip_vision/dino_v3_vit_h_bf16.safetensors",
    ),
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def install_direct3d_v3(
    comfyui_dir: str | Path,
    *,
    profile: str = "int8-1536",
    revision: str | None = None,
    cache_dir: str | Path = DEFAULT_CACHE,
    accept_dinov3_license: bool = False,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Fetch a curated Direct3D-V3 profile and install it into ComfyUI model folders."""
    if profile not in DIRECT3D_V3_PROFILES:
        raise ValueError(f"Unknown Direct3D-V3 profile {profile!r}; choose from {', '.join(DIRECT3D_V3_PROFILES)}")
    if not accept_dinov3_license:
        raise PermissionError(
            "The profile includes Meta's DINOv3 vision encoder. Review its separate license "
            "and pass accept_dinov3_license=True to continue."
        )

    patterns = list(DIRECT3D_V3_PROFILES[profile])
    fetched = fetch_model(
        "direct3d-v3",
        revision=revision,
        cache_dir=cache_dir,
        allow_patterns=patterns,
    )
    snapshot = Path(fetched["snapshot_path"])
    target_root = Path(comfyui_dir).expanduser().resolve()
    installed: list[dict[str, Any]] = []

    for relative in patterns:
        source = snapshot / relative
        if not source.is_file():
            raise FileNotFoundError(f"Downloaded snapshot is missing expected weight: {relative}")
        # Registry paths are deliberately restricted to the two official ComfyUI model folders.
        folder, filename = relative.split("/", 1)
        if folder not in {"diffusion_models", "clip_vision"} or "/" in filename or "\\" in filename:
            raise ValueError(f"Unsafe model path in profile: {relative}")
        destination = target_root / "models" / folder / filename
        destination.parent.mkdir(parents=True, exist_ok=True)
        digest = _sha256(source)
        if destination.exists():
            if destination.is_file() and _sha256(destination) == digest:
                installed.append({"path": str(destination), "sha256": digest, "status": "already-present"})
                continue
            if not overwrite:
                raise FileExistsError(
                    f"Refusing to replace existing different file: {destination}; pass overwrite=True to replace it"
                )
        temporary = destination.with_name(destination.name + ".aetherion-tmp")
        shutil.copyfile(source, temporary)
        if _sha256(temporary) != digest:
            temporary.unlink(missing_ok=True)
            raise IOError(f"SHA-256 verification failed while installing {relative}")
        temporary.replace(destination)
        installed.append({
            "path": str(destination),
            "sha256": digest,
            "size_bytes": destination.stat().st_size,
            "status": "installed",
        })

    return {
        "model_id": "direct3d-v3",
        "repo_id": fetched["repo_id"],
        "revision": fetched["resolved_revision"],
        "revision_is_immutable": fetched["revision_is_immutable"],
        "profile": profile,
        "comfyui_dir": str(target_root),
        "installed_files": installed,
        "encoder_license_acknowledged": True,
        "source_url": fetched["source_url"],
    }
