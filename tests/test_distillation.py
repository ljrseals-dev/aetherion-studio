import json

import pytest

from mingforge.distillation import (
    filter_trajectories,
    load_verified_records,
    split_records,
    verify_trajectory,
)


def test_verifiers_require_explicit_pass():
    assert verify_trajectory({
        "prompt": "2+2?", "completion": "4", "reference": "4",
        "verifier": "exact_match",
    }) == (True, "verified")
    assert verify_trajectory({
        "prompt": "return JSON", "completion": "{bad", "verifier": "json_valid",
    }) == (False, "verification_failed")
    assert verify_trajectory({
        "prompt": "do something", "completion": "done", "verifier": "regex_match",
    }) == (False, "unsupported_verifier")


def test_filter_preserves_verification_provenance_and_hashes(tmp_path):
    source = tmp_path / "teacher.jsonl"
    source.write_text(
        json.dumps({"id": "a", "prompt": "2+2?", "completion": "4",
                    "reference": "4", "verifier": "exact_match"}) + "\n"
        + json.dumps({"id": "b", "prompt": "bad", "completion": "5",
                      "reference": "4", "verifier": "exact_match"}) + "\n"
        + "{broken\n",
        encoding="utf-8",
    )
    output = tmp_path / "accepted.jsonl"
    report_path = tmp_path / "report.json"
    report = filter_trajectories(source, output, report_path)
    assert report["total_records"] == 3
    assert report["accepted_records"] == 1
    assert report["rejected_records"] == 2
    accepted = json.loads(output.read_text(encoding="utf-8"))
    assert accepted["verification"]["status"] == "passed"
    assert accepted["verification"]["verifier"] == "exact_match"
    assert accepted["verifier"] == "exact_match"
    assert accepted["reference"] == "4"
    assert len(accepted["verification"]["reference_sha256"]) == 64
    assert report["source_sha256"]
    assert report["accepted_sha256"]
    assert len(load_verified_records(output)) == 1


def test_filter_rejects_path_collisions_before_writing(tmp_path):
    source = tmp_path / "teacher.jsonl"
    source.write_text("{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="paths must be different"):
        filter_trajectories(source, tmp_path / "accepted.jsonl", source)


def test_training_loader_rejects_unverified_records(tmp_path):
    dataset = tmp_path / "unverified.jsonl"
    dataset.write_text(
        json.dumps({"prompt": "question", "completion": "answer"}) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="verification provenance"):
        load_verified_records(dataset)


def test_split_is_deterministic_and_keeps_both_sets():
    records = [{"prompt": str(i), "completion": str(i)} for i in range(10)]
    train_a, eval_a = split_records(records, 0.2, 7)
    train_b, eval_b = split_records(records, 0.2, 7)
    assert train_a == train_b
    assert eval_a == eval_b
    assert len(train_a) == 8
    assert len(eval_a) == 2



def test_training_loader_rejects_tampered_reference(tmp_path):
    dataset = tmp_path / "tampered.jsonl"
    dataset.write_text(json.dumps({
        "prompt": "2+2?", "completion": "4", "reference": "5",
        "verifier": "exact_match",
        "verification": {
            "status": "passed", "verifier": "exact_match",
            "reference_sha256": "0" * 64,
        },
    }) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="verification provenance"):
        load_verified_records(dataset)


def test_filter_retains_ground_truth_for_held_out_scoring(tmp_path):
    source = tmp_path / "teacher.jsonl"
    source.write_text(json.dumps({
        "prompt": "2+2?", "completion": "4", "reference": "4",
        "verifier": "exact_match",
    }) + "\n", encoding="utf-8")
    output = tmp_path / "verified.jsonl"
    filter_trajectories(source, output)
    item = json.loads(output.read_text(encoding="utf-8"))
    assert item["reference"] == "4"
    assert item["verifier"] == "exact_match"



def test_verified_loader_rejects_tampered_reference(tmp_path):
    dataset = tmp_path / "tampered.jsonl"
    dataset.write_text(json.dumps({
        "prompt": "2+2?", "completion": "4", "reference": "5",
        "verifier": "exact_match",
        "verification": {
            "status": "passed", "verifier": "exact_match",
            "reference_sha256": "0" * 64,
        },
    }) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="verification provenance"):
        load_verified_records(dataset)
