from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REGISTRY_PATH = Path(__file__).resolve().parent.parent / "models" / "registry.json"
DEFAULT_CACHE = Path.home() / ".cache" / "aetherion" / "models"


def load_registry(path: Path = REGISTRY_PATH) -> dict[str, dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema_version") != 1 or not isinstance(payload.get("models"), list):
        raise ValueError("Unsupported or invalid model registry")
    models: dict[str, dict[str, Any]] = {}
    for item in payload["models"]:
        model_id, repo_id = item.get("id"), item.get("repo_id")
        if not isinstance(model_id, str) or not model_id or not isinstance(repo_id, str) or "/" not in repo_id:
            raise ValueError("Every registry model needs a stable id and Hugging Face repo_id")
        if model_id in models:
            raise ValueError(f"Duplicate model id: {model_id}")
        models[model_id] = item
    return models


def list_models() -> list[dict[str, Any]]:
    return list(load_registry().values())


def fetch_model(
    model_id: str,
    *,
    revision: str | None = None,
    cache_dir: str | Path = DEFAULT_CACHE,
    allow_patterns: list[str] | None = None,
    ignore_patterns: list[str] | None = None,
    local_files_only: bool = False,
    force_download: bool = False,
    license_acknowledged: bool = False,
) -> dict[str, Any]:
    models = load_registry()
    if model_id not in models:
        raise ValueError(f"Unknown model id {model_id!r}; run 'mingforge models list'")
    if models[model_id].get("license_acknowledgment_required") and not license_acknowledged:
        raise PermissionError(
            f"Model {model_id!r} requires explicit license acknowledgment; "
            "review its model card and pass license_acknowledged=True."
        )
    try:
        from huggingface_hub import HfApi, snapshot_download
    except ImportError as exc:
        raise RuntimeError("Install the optional fetch dependency: pip install 'mingforge-design-lab[models]'") from exc

    entry = models[model_id]
    repo_id = entry["repo_id"]
    if local_files_only:
        # A local cache lookup cannot prove which immutable Hub commit is present.
        resolved_revision = None
    else:
        info = HfApi().model_info(repo_id, revision=revision, files_metadata=False, token=os.getenv("HF_TOKEN"))
        # Resolve branches and tags too; never record a mutable ref as the artifact identity.
        resolved_revision = info.sha
    snapshot = snapshot_download(
        repo_id=repo_id,
        revision=resolved_revision or revision,
        cache_dir=str(cache_dir),
        allow_patterns=allow_patterns,
        ignore_patterns=ignore_patterns,
        local_files_only=local_files_only,
        force_download=force_download,
        token=os.getenv("HF_TOKEN"),
    )
    return {
        "id": model_id,
        "repo_id": repo_id,
        "requested_revision": revision,
        "resolved_revision": resolved_revision,
        "revision_is_immutable": resolved_revision is not None,
        "snapshot_path": str(snapshot),
        "cache_dir": str(cache_dir),
        "source_url": entry["source_url"],
        "license": entry["license"],
    }


def search_updated_models(query: str | None = None, *, days: int = 30, limit: int = 30) -> list[dict[str, Any]]:
    if days < 1 or limit < 1 or limit > 100:
        raise ValueError("days must be >= 1 and limit must be between 1 and 100")
    try:
        from huggingface_hub import HfApi
    except ImportError as exc:
        raise RuntimeError("Install the optional fetch dependency: pip install 'mingforge-design-lab[models]'") from exc

    api = HfApi()
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    image_tags = {"text-to-image", "image-to-image", "image-editing", "image-segmentation",
                  "depth-estimation", "image-to-video", "image-to-3d"}
    results: list[dict[str, Any]] = []
    for model in api.list_models(search=query, sort="lastModified", direction=-1, limit=limit * 5):
        tags = set(getattr(model, "tags", []) or [])
        pipeline_tag = getattr(model, "pipeline_tag", None)
        if pipeline_tag:
            tags.add(pipeline_tag)
        if not tags.intersection(image_tags):
            continue
        modified = getattr(model, "last_modified", None)
        if modified is not None and modified < cutoff:
            continue
        results.append({
            "repo_id": model.id,
            "last_modified": modified.isoformat() if modified else None,
            "pipeline_tag": getattr(model, "pipeline_tag", None),
            "tags": sorted(tags.intersection(image_tags)),
            "url": f"https://huggingface.co/{model.id}",
            "already_registered": any(x["repo_id"] == model.id for x in load_registry().values()),
        })
        if len(results) >= limit:
            break
    return results
