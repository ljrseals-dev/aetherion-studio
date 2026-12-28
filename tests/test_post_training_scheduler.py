import json

import pytest

from mingforge.post_training_scheduler import (
    Backend, JobSpec, JobState, ResourceCapacity, ResourceRequest, Scheduler,
)


def make_scheduler(tmp_path):
    return Scheduler(
        tmp_path / "jobs.jsonl",
        ResourceCapacity(cpu_threads=8, ram_gib=32, gpu_count=1, vram_gib=24),
        [Backend("local-lora", "causal_lm", ("lora_sft",), "mingforge.distillation")],
    )


def make_spec(**overrides):
    values = dict(
        task="causal_lm", algorithm="lora_sft", backend="local-lora",
        base_model="/models/student", dataset="/data/verified.jsonl",
        output_dir="/artifacts/run-001",
        resources=ResourceRequest(cpu_threads=4, ram_gib=8, gpu_count=1, vram_gib=12),
        config={"seed": 42, "epochs": 1},
    )
    values.update(overrides)
    return JobSpec(**values)


def test_submit_claim_and_finish_are_journaled(tmp_path):
    scheduler = make_scheduler(tmp_path)
    job_id = scheduler.submit(make_spec())
    assert scheduler.get(job_id)["state"] == "queued"
    assert scheduler.claim_next("causal_lm")["state"] == "running"
    assert scheduler.finish(job_id, JobState.SUCCEEDED, "worker exit 0")["state"] == "succeeded"
    lines = (tmp_path / "jobs.jsonl").read_text().splitlines()
    assert len(lines) == 3
    assert json.loads(lines[-1])["detail"] == "worker exit 0"


def test_unknown_algorithm_and_oversized_resources_fail_closed(tmp_path):
    scheduler = make_scheduler(tmp_path)
    with pytest.raises(ValueError, match="no registered backend"):
        scheduler.submit(make_spec(algorithm="grpo"))
    with pytest.raises(ValueError, match="exceeds scheduler capacity"):
        scheduler.submit(make_spec(resources=ResourceRequest(ram_gib=64)))


def test_invalid_transitions_are_rejected(tmp_path):
    scheduler = make_scheduler(tmp_path)
    job_id = scheduler.submit(make_spec())
    with pytest.raises(ValueError, match="invalid job transition"):
        scheduler.finish(job_id, JobState.SUCCEEDED)


def test_restart_requeues_interrupted_worker(tmp_path):
    scheduler = make_scheduler(tmp_path)
    job_id = scheduler.submit(make_spec())
    scheduler.claim_next()
    recovered = make_scheduler(tmp_path).get(job_id)
    assert recovered["state"] == "queued"
    assert "recovery_note" in recovered


def test_corrupt_journal_fails_closed(tmp_path):
    journal = tmp_path / "jobs.jsonl"
    journal.write_text("{broken\n")
    with pytest.raises(ValueError, match="journal line 1"):
        Scheduler(journal, ResourceCapacity(2, 4), [
            Backend("local-lora", "causal_lm", ("lora_sft",), "worker")
        ])
