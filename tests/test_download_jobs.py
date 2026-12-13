import signal
from pathlib import Path
from types import SimpleNamespace

import pytest

from mingforge import download_jobs as jobs


def _record(tmp_path: Path, state="running", pid=1234):
    job_id = "a" * 32
    root, metadata = jobs._job_paths(job_id, tmp_path)
    cache = tmp_path / "shared-model-cache"
    cache.mkdir(parents=True)
    record = {
        "job_id": job_id, "model_id": "ming-design", "revision": None,
        "state": state, "pid": pid, "cache_dir": str(cache),
        "log_path": str(root / "download.log"), "created_at": 1.0,
        "resolved_revision": None, "snapshot_path": None, "error": None,
    }
    jobs._write_job(metadata, record)
    return job_id, root, record


def test_job_ids_cannot_escape_jobs_directory(tmp_path):
    with pytest.raises(ValueError, match="Invalid"):
        jobs._job_paths("../outside", tmp_path)


def test_start_download_accepts_only_registered_models(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "load_registry", lambda: {"ming-design": {}})
    with pytest.raises(ValueError, match="Unknown model"):
        jobs.start_download("not-registered", jobs_dir=tmp_path)


def test_start_download_records_job_and_uses_worker_module(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "load_registry", lambda: {"ming-design": {}})
    captured = {}

    def fake_popen(command, **kwargs):
        captured["command"] = command
        return SimpleNamespace(pid=4321)

    monkeypatch.setattr(jobs.subprocess, "Popen", fake_popen)
    record = jobs.start_download(
        "ming-design", revision="abc123",
        allow_patterns=["*.safetensors"], ignore_patterns=["*.bin"],
        jobs_dir=tmp_path,
    )
    assert record["state"] == "running"
    assert record["pid"] == 4321
    assert record["revision"] == "abc123"
    assert "mingforge.download_worker" in captured["command"]
    assert "--revision" in captured["command"]
    assert captured["command"][captured["command"].index("--include") + 1] == "*.safetensors"
    assert captured["command"][captured["command"].index("--exclude") + 1] == "*.bin"
    assert record["allow_patterns"] == ["*.safetensors"]
    assert record["ignore_patterns"] == ["*.bin"]
    assert record["cache_dir"].endswith("models")
    assert Path(record["log_path"]).is_file()


@pytest.mark.parametrize(
    ("action", "initial", "expected", "sig"),
    [
        ("pause", "running", "paused", signal.SIGSTOP),
        ("resume", "paused", "running", signal.SIGCONT),
        ("stop", "running", "stopped", signal.SIGTERM),
    ],
)
def test_control_download_sends_expected_signal_and_persists_state(
    tmp_path, monkeypatch, action, initial, expected, sig
):
    job_id, _, _ = _record(tmp_path, state=initial)
    calls = []
    def fake_kill(pid, sent):
        calls.append((pid, sent))
        if sent == 0 and action == "stop":
            raise ProcessLookupError
    monkeypatch.setattr(jobs.os, "kill", fake_kill)
    result = jobs.control_download(job_id, action, jobs_dir=tmp_path)
    assert calls[0] == (1234, sig)
    if action == "stop":
        assert calls[1] == (1234, 0)
    assert result["state"] == expected
    assert jobs.get_download_job(job_id, jobs_dir=tmp_path)["state"] == expected


def test_resume_restarts_a_stopped_job_using_shared_cache(tmp_path, monkeypatch):
    job_id, _, _ = _record(tmp_path, state="stopped")
    monkeypatch.setattr(jobs.os, "kill", lambda pid, sent: (_ for _ in ()).throw(ProcessLookupError()))
    monkeypatch.setattr(
        jobs.subprocess, "Popen",
        lambda command, **kwargs: SimpleNamespace(pid=5678),
    )
    result = jobs.control_download(job_id, "resume", jobs_dir=tmp_path)
    assert result["pid"] == 5678
    assert result["state"] == "running"
    assert result["cache_dir"].endswith("models")


def test_cancel_preserves_shared_cache_after_process_exit(tmp_path, monkeypatch):
    job_id, root, record = _record(tmp_path)
    calls = []

    def fake_kill(pid, sent):
        calls.append(sent)
        if sent == 0:
            raise ProcessLookupError

    monkeypatch.setattr(jobs.os, "kill", fake_kill)
    result = jobs.control_download(job_id, "cancel", jobs_dir=tmp_path)
    assert result["state"] == "cancelled"
    assert signal.SIGTERM in calls
    assert Path(record["cache_dir"]).exists()
    assert (root / "job.json").exists()


def test_unknown_job_is_reported(tmp_path):
    with pytest.raises(FileNotFoundError, match="Unknown"):
        jobs.get_download_job("b" * 32, jobs_dir=tmp_path)
