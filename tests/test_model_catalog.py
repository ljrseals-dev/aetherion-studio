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


def test_cancel_removes_only_job_cache_after_worker_exit(tmp_path, monkeypatch):
    job_id = "b" * 32
    root, metadata = download_jobs._job_paths(job_id, tmp_path)
    cache = root / "hub-cache"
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
    assert not cache.exists()
