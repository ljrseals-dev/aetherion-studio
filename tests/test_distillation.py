import json

from mingforge.distillation import filter_trajectories, split_records, verify_trajectory


def test_verifiers_require_explicit_pass():
    assert verify_trajectory({
        "prompt": "2+2?", "completion": "4", "reference": "4",
        "verifier": "exact_match",
    }) == (True, "verified")
    assert verify_trajectory({
        "prompt": "return JSON", "completion": "{bad", "verifier": "json_valid",
    }) == (False, "verification_failed")
    assert verify_trajectory({
        "prompt": "do something", "completion": "done", "verifier": "python",
    }) == (False, "unsupported_verifier")


def test_filter_writes_only_verified_records_and_hash_report(tmp_path):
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
    report = filter_trajectories(source, output, tmp_path / "report.json")
    assert report["total_records"] == 3
    assert report["accepted_records"] == 1
    assert report["rejected_records"] == 2
    assert len(output.read_text(encoding="utf-8").splitlines()) == 1
    assert report["source_sha256"]
    assert report["accepted_sha256"]


def test_split_is_deterministic_and_keeps_both_sets():
    records = [{"prompt": str(i), "completion": str(i)} for i in range(10)]
    train_a, eval_a = split_records(records, 0.2, 7)
    train_b, eval_b = split_records(records, 0.2, 7)
    assert train_a == train_b
    assert eval_a == eval_b
    assert len(train_a) == 8
    assert len(eval_a) == 2
