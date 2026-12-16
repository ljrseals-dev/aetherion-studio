"""Create provenance manifests for verified Aetherion image artifacts."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_image_manifest(
    image_path: str | Path,
    manifest_path: str | Path,
    *,
    project_id: str,
    producer_version: str,
    model_id: str = "",
    model_revision: str = "",
    prompt: str = "",
    seed: int | str | None = None,
    color_space: str = "sRGB",
    transfer_function: str = "sRGB",
) -> dict[str, Any]:
    """Hash an existing image and write a schema-v1 sidecar without overwriting."""
    image = Path(image_path).resolve(strict=True)
    target = Path(manifest_path).resolve()
    if not image.is_file():
        raise ValueError("image artifact must be a regular file")
    if target.exists():
        raise FileExistsError(target)
    if not all(isinstance(value, str) and value.strip() for value in
               (project_id, producer_version, color_space, transfer_function)):
        raise ValueError("project, producer version, and color metadata are required")
    if model_id and not model_revision:
        raise ValueError("model_revision is required when model_id is supplied")

    try:
        from PIL import Image
        with Image.open(image) as decoded:
            decoded.verify()
        with Image.open(image) as decoded:
            width, height = decoded.size
    except Exception as exc:
        raise ValueError("artifact is not a decodable image") from exc
    if width <= 0 or height <= 0:
        raise ValueError("image dimensions must be positive")

    try:
        relative = image.relative_to(target.parent)
    except ValueError as exc:
        raise ValueError("image must be inside the manifest directory") from exc

    manifest = {
        "schema_version": 1,
        "project_id": project_id,
        "producer": "aetherion-studio",
        "producer_version": producer_version,
        "model_id": model_id,
        "model_revision": model_revision,
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest() if prompt else "",
        "seed": "" if seed is None else str(seed),
        "artifact": {
            "artifact_id": image.stem,
            "media_type": "image",
            "relative_path": relative.as_posix(),
            "sha256": _sha256(image),
            "width": int(width),
            "height": int(height),
            "frame_rate": {"numerator": 0, "denominator": 1},
            "color_space": color_space,
            "transfer_function": transfer_function,
        },
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation avoids clobbering an existing provenance record.
    with target.open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    return manifest
