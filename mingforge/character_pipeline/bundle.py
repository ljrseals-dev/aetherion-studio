"""Write a CIF bundle with an immutable byte-for-byte copy of the source VRM."""
from __future__ import annotations
import json
import shutil
from pathlib import Path
from .schema import canonical_bytes, validate_character
from .vrm import inspect_vrm

def write_vrm_bundle(source: str | Path, destination: str | Path) -> dict:
    src = Path(source).resolve()
    dst = Path(destination).resolve()
    if not src.is_file():
        raise FileNotFoundError(src)
    if dst == src or dst in src.parents:
        raise ValueError("bundle destination cannot be the source file or its ancestor")
    if dst.exists() and (not dst.is_dir() or any(dst.iterdir())):
        raise FileExistsError("refusing to overwrite a non-empty bundle destination")
    dst.mkdir(parents=True, exist_ok=True)
    character = inspect_vrm(src)
    character["resources"][0]["uri"] = "source.vrm"
    character["provenance"]["source_uri"] = "source.vrm"
    validate_character(character)
    shutil.copyfile(src, dst / "source.vrm")
    (dst / "character.cif.json").write_bytes(canonical_bytes(character))
    report = {
        "status": "PARTIAL",
        "source_sha256": character["provenance"]["source_sha256"],
        "source_copy": "source.vrm",
        "character_manifest": "character.cif.json",
        "unsupported_extensions": character["metadata"]["extras"]["unsupported_extensions"],
        "note": "Source VRM is preserved byte-for-byte. Accessor decoding, image extraction and target-specific conversion remain separate stages."
    }
    (dst / "conversion-report.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", "utf-8")
    return report
