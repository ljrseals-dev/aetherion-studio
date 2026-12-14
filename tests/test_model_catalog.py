import json

import pytest

from mingforge.model_catalog import load_registry, fetch_model


def test_registry_has_stable_ids_and_preserves_ming_models():
    models = load_registry()
    assert "ming-design" in models
    assert "ming-layer" in models
    assert models["ming-design"]["repo_id"] == "inclusionAI/Ming-Image-0.2-Design"
    assert models["ming-layer"]["repo_id"] == "inclusionAI/Ming-Image-0.2-Design-Layer"


def test_unknown_model_is_rejected_before_network_or_download():
    with pytest.raises(ValueError, match="Unknown model id"):
        fetch_model("not-registered")


def test_registry_rejects_duplicate_ids(tmp_path):
    path = tmp_path / "registry.json"
    path.write_text(json.dumps({"schema_version": 1, "models": [
        {"id": "same", "repo_id": "org/one"},
        {"id": "same", "repo_id": "org/two"},
    ]}))
    with pytest.raises(ValueError, match="Duplicate"):
        load_registry(path)


from mingforge import download_jobs


def test_job_id_path_rejects_path_traversal(tmp_path):
    with pytest.raises(ValueError, match="Invalid download job ID"):
        download_jobs._job_paths("../outside", tmp_path)


def test_job_status_reads_record(tmp_path):
    job_id = "a" * 32
    root, metadata = download_jobs._job_paths(job_id, tmp_path)
    root.mkdir(parents=True)
    metadata.write_text(json.dumps({"job_id": job_id, "state": "completed", "pid": None}))
    result = download_jobs.get_download_job(job_id, jobs_dir=tmp_path)
    assert result["state"] == "completed"


def test_cancel_preserves_shared_model_cache_after_worker_exit(tmp_path, monkeypatch):
    job_id = "b" * 32
    root, metadata = download_jobs._job_paths(job_id, tmp_path)
    root.mkdir(parents=True, exist_ok=True)
    cache = tmp_path / "shared-model-cache"
    cache.mkdir(parents=True)
    (cache / "partial").write_text("partial")
    metadata.write_text(json.dumps({
        "job_id": job_id, "state": "running", "pid": 12345,
        "cache_dir": str(cache),
    }))
    def fake_kill(pid, sig):
        if sig == 0:
            raise ProcessLookupError
    monkeypatch.setattr(download_jobs.os, "kill", fake_kill)
    result = download_jobs.control_download(job_id, "cancel", jobs_dir=tmp_path)
    assert result["state"] == "cancelled"
    assert cache.exists()
    assert (cache / "partial").read_text() == "partial"



def test_fetch_resolves_mutable_tag_to_immutable_commit(monkeypatch):
    import sys
    import types

    seen = {}
    class FakeApi:
        def model_info(self, repo_id, revision=None, files_metadata=False, token=None):
            seen["requested_revision"] = revision
            return types.SimpleNamespace(sha="0123456789abcdef")
    def fake_snapshot_download(**kwargs):
        seen["download_revision"] = kwargs["revision"]
        return "/tmp/model-snapshot"
    fake = types.SimpleNamespace(HfApi=FakeApi, snapshot_download=fake_snapshot_download)
    monkeypatch.setitem(sys.modules, "huggingface_hub", fake)
    result = fetch_model("ming-design", revision="release-tag")
    assert seen["requested_revision"] == "release-tag"
    assert seen["download_revision"] == "0123456789abcdef"
    assert result["resolved_revision"] == "0123456789abcdef"
    assert result["revision_is_immutable"] is True


def test_local_cache_only_does_not_claim_immutable_revision(monkeypatch):
    import sys
    import types

    fake = types.SimpleNamespace(HfApi=object, snapshot_download=lambda **kwargs: "/tmp/local-snapshot")
    monkeypatch.setitem(sys.modules, "huggingface_hub", fake)
    result = fetch_model("ming-design", local_files_only=True)
    assert result["resolved_revision"] is None
    assert result["revision_is_immutable"] is False


def test_restricted_model_fetch_requires_license_acknowledgment():
    with pytest.raises(PermissionError, match="license acknowledgment"):
        fetch_model("flux-kontext-dev")


def test_restricted_model_fetch_accepts_explicit_acknowledgment(monkeypatch):
    import sys
    import types

    fake = types.SimpleNamespace(
        HfApi=type("Api", (), {"model_info": lambda self, *args, **kwargs: types.SimpleNamespace(sha="a" * 40)}),
        snapshot_download=lambda **kwargs: "/tmp/flux-snapshot",
    )
    monkeypatch.setitem(sys.modules, "huggingface_hub", fake)
    result = fetch_model("flux-kontext-dev", license_acknowledged=True)
    assert result["id"] == "flux-kontext-dev"


def test_restricted_managed_download_requires_license_acknowledgment(tmp_path):
    with pytest.raises(PermissionError, match="license acknowledgment"):
        download_jobs.start_download("flux-kontext-dev", jobs_dir=tmp_path)


def test_registry_includes_direct3d_v3_without_replacing_ming():
    models = load_registry()
    assert models["direct3d-v3"]["repo_id"] == "Comfy-Org/Direct3D-v3"
    assert models["direct3d-v3"]["task"] == "image-to-3d,mesh-refinement"
    assert "ming-design" in models and "ming-layer" in models


def test_direct3d_v3_profiles_include_encoder_and_expected_stages():
    from mingforge.model_install import DIRECT3D_V3_PROFILES

    assert DIRECT3D_V3_PROFILES["int8-1536"] == (
        "diffusion_models/direct3d_v3_1.1_1536_int8_convrot.safetensors",
        "clip_vision/dino_v3_vit_h_bf16.safetensors",
    )
    assert len(DIRECT3D_V3_PROFILES["bf16-all"]) == 4


def test_direct3d_v3_install_requires_separate_encoder_license_ack(tmp_path, monkeypatch):
    from mingforge import model_install

    def unexpected_fetch(*args, **kwargs):
        raise AssertionError("fetch must not start before license acknowledgment")

    monkeypatch.setattr(model_install, "fetch_model", unexpected_fetch)
    with pytest.raises(PermissionError, match="DINOv3"):
        model_install.install_direct3d_v3(tmp_path, accept_dinov3_license=False)


def test_direct3d_v3_install_copies_and_hashes_profile_files(tmp_path, monkeypatch):
    from mingforge import model_install

    snapshot = tmp_path / "snapshot"
    for relative in model_install.DIRECT3D_V3_PROFILES["int8-1536"]:
        source = snapshot / relative
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_bytes(("weights:" + relative).encode())

    monkeypatch.setattr(model_install, "fetch_model", lambda *args, **kwargs: {
        "repo_id": "Comfy-Org/Direct3D-v3",
        "resolved_revision": "a" * 40,
        "revision_is_immutable": True,
        "snapshot_path": str(snapshot),
        "source_url": "https://huggingface.co/Comfy-Org/Direct3D-v3",
    })
    result = model_install.install_direct3d_v3(
        tmp_path / "ComfyUI", profile="int8-1536", accept_dinov3_license=True
    )
    assert result["revision"] == "a" * 40
    assert len(result["installed_files"]) == 2
    assert all(item["status"] == "installed" for item in result["installed_files"])
    assert (tmp_path / "ComfyUI/models/diffusion_models/direct3d_v3_1.1_1536_int8_convrot.safetensors").is_file()
    assert (tmp_path / "ComfyUI/models/clip_vision/dino_v3_vit_h_bf16.safetensors").is_file()


def test_direct3d_v3_install_refuses_to_overwrite_different_weights(tmp_path, monkeypatch):
    from mingforge import model_install

    snapshot = tmp_path / "snapshot"
    relative = model_install.DIRECT3D_V3_PROFILES["int8-1536"][0]
    source = snapshot / relative
    source.parent.mkdir(parents=True)
    source.write_bytes(b"new-weights")
    destination = tmp_path / "ComfyUI/models" / relative
    destination.parent.mkdir(parents=True)
    destination.write_bytes(b"existing-different-weights")
    monkeypatch.setattr(model_install, "fetch_model", lambda *args, **kwargs: {
        "repo_id": "Comfy-Org/Direct3D-v3", "resolved_revision": "b" * 40,
        "revision_is_immutable": True, "snapshot_path": str(snapshot),
        "source_url": "https://huggingface.co/Comfy-Org/Direct3D-v3",
    })
    with pytest.raises(FileExistsError, match="Refusing to replace"):
        model_install.install_direct3d_v3(
            tmp_path / "ComfyUI", profile="int8-1536", accept_dinov3_license=True
        )

def test_ideogram_precision_variants_are_curated_and_license_gated():
    models = load_registry()
    assert models["ideogram-46-dev"]["repo_id"] == "ideogram-ai/Ideogram-4.6-dev"
    assert models["ideogram-46-dev-fp8"]["repo_id"] == "ideogram-ai/Ideogram-4.6-dev-fp8"
    assert models["ideogram-46-dev-nf4"]["repo_id"] == "ideogram-ai/Ideogram-4.6-dev-nf4"
    assert all(models[key]["license_acknowledgment_required"] for key in (
        "ideogram-46-dev", "ideogram-46-dev-fp8", "ideogram-46-dev-nf4"
    ))


def test_ideogram_fetch_requires_explicit_license_acknowledgment():
    with pytest.raises(PermissionError, match="license acknowledgment"):
        fetch_model("ideogram-46-dev-fp8")
