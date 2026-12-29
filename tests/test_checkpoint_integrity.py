import json
from hashlib import sha256
from pathlib import Path

import pytest

from PIL import Image

from mingforge.ming_adapter import MingCLI
from mingforge.checkpoint_integrity import (
    CheckpointVerificationError,
    build_checkpoint_manifest,
    verify_checkpoint_manifest,
)

REVISION = "a" * 40
NOW = "2026-12-28T12:00:00Z"


def make_fixture(tmp_path, *, license_id="MIT", revision=REVISION, approval_status="approved"):
    checkpoint = tmp_path / "snapshot"
    checkpoint.mkdir()
    (checkpoint / "config.json").write_text('{"model_type":"fixture"}', encoding="utf-8")
    (checkpoint / "weights.bin").write_bytes(b"small synthetic weights")
    manifest = build_checkpoint_manifest(
        checkpoint,
        model_id="inclusionAI/Ming-Image-0.2-Design",
        revision=revision,
        variant="design",
        task="text-to-image",
        license_id=license_id,
        license_source_url="https://huggingface.co/inclusionAI/Ming-Image-0.2-Design",
        approved_by="test-operator",
        approved_at=NOW,
        created_at=NOW,
    )
    manifest["approval"]["status"] = approval_status
    manifest_path = tmp_path / "checkpoint-manifest.json"
    manifest_path.write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return checkpoint, manifest_path


def verify(checkpoint, manifest_path, *, expected_digest=None, accepted=("MIT",), revision=REVISION):
    digest = expected_digest or (sha256(manifest_path.read_bytes()).hexdigest() if manifest_path.exists() else "0" * 64)
    return verify_checkpoint_manifest(
        manifest_path,
        checkpoint,
        expected_manifest_sha256=digest,
        expected_model_id="inclusionAI/Ming-Image-0.2-Design",
        expected_revision=revision,
        expected_task="text-to-image",
        accepted_licenses=set(accepted),
    )


def test_valid_manifest_verifies_exact_checkpoint_inventory(tmp_path):
    checkpoint, manifest = make_fixture(tmp_path)
    result = verify(checkpoint, manifest)
    assert result["status"] == "verified"
    assert result["checkpoint_file_count"] == 2
    assert len(result["manifest_sha256"]) == 64
    assert {item["path"] for item in result["checkpoint_files"]} == {"config.json", "weights.bin"}


def test_missing_manifest_fails_closed(tmp_path):
    checkpoint, _ = make_fixture(tmp_path)
    with pytest.raises(CheckpointVerificationError, match="cannot read checkpoint manifest"):
        verify(checkpoint, tmp_path / "missing.json")


def test_mutable_revision_rejected_when_building_manifest(tmp_path):
    checkpoint = tmp_path / "snapshot"
    checkpoint.mkdir()
    (checkpoint / "weights.bin").write_bytes(b"fixture")
    with pytest.raises(CheckpointVerificationError, match="40-character"):
        build_checkpoint_manifest(
            checkpoint,
            model_id="inclusionAI/Ming-Image-0.2-Design",
            revision="main",
            variant="design",
            task="text-to-image",
            license_id="MIT",
            license_source_url="https://example.org/license",
            approved_by="operator",
            approved_at=NOW,
            created_at=NOW,
        )


def test_missing_approval_rejected(tmp_path):
    checkpoint, manifest = make_fixture(tmp_path)
    data = json.loads(manifest.read_text())
    del data["approval"]["approved_by"]
    manifest.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(CheckpointVerificationError, match="approval record is incomplete"):
        verify(checkpoint, manifest)


def test_unapproved_checkpoint_rejected(tmp_path):
    checkpoint, manifest = make_fixture(tmp_path, approval_status="pending")
    with pytest.raises(CheckpointVerificationError, match="not approved"):
        verify(checkpoint, manifest)


def test_missing_checkpoint_file_rejected(tmp_path):
    checkpoint, manifest = make_fixture(tmp_path)
    (checkpoint / "weights.bin").unlink()
    with pytest.raises(CheckpointVerificationError, match="inventory mismatch"):
        verify(checkpoint, manifest)


def test_modified_checkpoint_file_rejected(tmp_path):
    checkpoint, manifest = make_fixture(tmp_path)
    (checkpoint / "weights.bin").write_bytes(b"modified")
    with pytest.raises(CheckpointVerificationError, match="size mismatch|SHA-256 mismatch"):
        verify(checkpoint, manifest)


def test_unexpected_checkpoint_file_rejected(tmp_path):
    checkpoint, manifest = make_fixture(tmp_path)
    (checkpoint / "unexpected.bin").write_bytes(b"extra")
    with pytest.raises(CheckpointVerificationError, match="inventory mismatch"):
        verify(checkpoint, manifest)


def test_invalid_sha256_rejected(tmp_path):
    checkpoint, manifest = make_fixture(tmp_path)
    data = json.loads(manifest.read_text())
    data["checkpoint_files"][0]["sha256"] = "not-a-hash"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    altered_digest = sha256(manifest.read_bytes()).hexdigest()
    with pytest.raises(CheckpointVerificationError, match="invalid SHA-256"):
        verify(checkpoint, manifest, expected_digest=altered_digest)


def test_license_not_in_explicit_policy_rejected(tmp_path):
    checkpoint, manifest = make_fixture(tmp_path, license_id="Unreviewed-License")
    with pytest.raises(CheckpointVerificationError, match="not in the explicitly accepted"):
        verify(checkpoint, manifest, accepted=("MIT",))


def test_manifest_tampering_detected_by_out_of_band_digest(tmp_path):
    checkpoint, manifest = make_fixture(tmp_path)
    pinned = sha256(manifest.read_bytes()).hexdigest()
    manifest.write_text(manifest.read_text().replace('"approved"', '"pending"'), encoding="utf-8")
    with pytest.raises(CheckpointVerificationError, match="trust anchor"):
        verify(checkpoint, manifest, expected_digest=pinned)


def test_manifest_model_revision_and_task_are_bound_to_request(tmp_path):
    checkpoint, manifest = make_fixture(tmp_path)
    with pytest.raises(CheckpointVerificationError, match="revision does not match"):
        verify(checkpoint, manifest, revision="b" * 40)


def test_checkpoint_symlink_rejected(tmp_path):
    checkpoint, manifest = make_fixture(tmp_path)
    outside = tmp_path / "outside.bin"
    outside.write_bytes(b"outside")
    (checkpoint / "linked.bin").symlink_to(outside)
    with pytest.raises(CheckpointVerificationError, match="symlinks"):
        verify(checkpoint, manifest)



def test_ming_adapter_verifies_and_loads_the_exact_local_snapshot(tmp_path):
    checkpoint, manifest = make_fixture(tmp_path)
    manifest_digest = sha256(manifest.read_bytes()).hexdigest()
    upstream = tmp_path / "Ming-Image"
    upstream.mkdir()
    (upstream / "infer.py").write_text(
        "import argparse\nfrom pathlib import Path\n"
        "p=argparse.ArgumentParser()\n"
        "p.add_argument('--model',required=True); p.add_argument('--task',required=True)\n"
        "p.add_argument('--prompt'); p.add_argument('--output-dir',required=True)\n"
        "p.add_argument('--width',type=int); p.add_argument('--height',type=int)\n"
        "p.add_argument('--steps',type=int); p.add_argument('--cfg',type=float); p.add_argument('--seed',type=int)\n"
        "p.add_argument('--attn-implementation'); p.add_argument('--revision')\n"
        "p.add_argument('--device'); p.add_argument('--device-map'); p.add_argument('--num-gpus',type=int); p.add_argument('--dtype')\n"
        "a=p.parse_args(); assert Path(a.model).resolve().is_dir()\n"
        "from PIL import Image\n"
        "out=Path(a.output_dir); out.mkdir(parents=True,exist_ok=True)\n"
        "Image.new('RGB',(a.width,a.height),'white').save(out/'generated.png')\n",
        encoding="utf-8",
    )
    result = MingCLI(upstream, expected_upstream_commit=None).generate(
        "fixture prompt",
        tmp_path / "output",
        model="inclusionAI/Ming-Image-0.2-Design",
        revision=REVISION,
        width=64,
        height=64,
        checkpoint_manifest=manifest,
        checkpoint_dir=checkpoint,
        checkpoint_manifest_sha256=manifest_digest,
        accepted_licenses={"MIT"},
    )
    evidence = json.loads(result.evidence_path.read_text(encoding="utf-8"))
    model_arg = result.command[result.command.index("--model") + 1]
    assert Path(model_arg).resolve() == checkpoint.resolve()
    assert evidence["checkpoint_verification"]["status"] == "verified"
    assert evidence["checkpoint_verification"]["manifest_sha256"] == manifest_digest
