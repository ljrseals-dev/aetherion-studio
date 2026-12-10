"""Project workspace helpers for the MingForge visual production studio."""
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import re
from typing import Any

STUDIO_DIRS = ("briefs", "plans", "renders", "layers", "masks", "exports", "references", "reports")

def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:64] or "mingforge-project"

def init_project(root: str | Path, title: str) -> dict[str, Any]:
    base = Path(root).expanduser().resolve()
    base.mkdir(parents=True, exist_ok=True)
    for name in STUDIO_DIRS:
        (base / name).mkdir(exist_ok=True)
    manifest_path = base / "project.json"
    if manifest_path.exists():
        raise FileExistsError(f"project manifest already exists: {manifest_path}")
    manifest = {
        "format": "mingforge-project-v1",
        "title": title.strip() or "Untitled MingForge Project",
        "slug": slugify(title),
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "planning",
        "assets": [],
        "runs": [],
        "notes": ["Generated project scaffold; no model inference has run."]
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest

def save_brief(root: str | Path, brief: str, name: str = "design-brief.txt") -> Path:
    if not brief.strip():
        raise ValueError("brief cannot be empty")
    base = Path(root).expanduser().resolve()
    if not (base / "project.json").is_file():
        raise FileNotFoundError("not a MingForge project; run studio-init first")
    safe_name = Path(name).name
    target = base / "briefs" / safe_name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(brief.strip() + "\n", encoding="utf-8")
    return target

def save_plan(root: str | Path, plan: dict[str, Any], brief_path: Path) -> Path:
    base = Path(root).expanduser().resolve()
    manifest_path = base / "project.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    target = base / "plans" / "design-plan.json"
    target.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    brief_hash = hashlib.sha256(brief_path.read_bytes()).hexdigest()
    plan_hash = hashlib.sha256(target.read_bytes()).hexdigest()
    manifest["runs"].append({
        "kind": "llama-design-plan",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "brief": str(brief_path.relative_to(base)),
        "brief_sha256": brief_hash,
        "plan": str(target.relative_to(base)),
        "plan_sha256": plan_hash,
        "status": "planned-not-rendered"
    })
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return target
