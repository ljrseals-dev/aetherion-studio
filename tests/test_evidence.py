from mingforge.evidence import build_evidence_record, serialize_evidence_record

HASH = "a" * 64

def base(**overrides):
    values = dict(
        record_id="run-000001", model_id="ming-design-02-gguf",
        model_source_url="https://huggingface.co/example/model", model_revision="a" * 40,
        license_name="MIT", license_acknowledged=False, task="txt2img",
        quantization="GGUF-Q4_K_M", artifact_files=[{"role": "dit", "sha256": HASH}],
        runtime_name="ComfyUI-GGUF", runtime_version="0.3.0",
        hardware={"tier": "CPU-only", "cpu": "test CPU", "ram_gb": 32},
        source_commit="b" * 40, measurement_kind="estimated",
    )
    values.update(overrides)
    return values

def test_estimate_is_catalog_verified_not_benchmarked():
    record = build_evidence_record(**base())
    assert record["status"] == "catalog_verified"
    assert record["provenance"]["measurement_kind"] == "estimated"

def test_measured_run_promotes_to_benchmarked():
    record = build_evidence_record(**base(
        measurement_kind="measured", benchmark_run_id="gha-123",
        metrics={"samples": 3, "latency_ms_median": 1000.0},
        prompt_set_sha256=HASH, seed_set=[1, 2, 3],
    ))
    assert record["status"] == "benchmarked"
    assert record["provenance"]["benchmark_run_id"] == "gha-123"

def test_measured_without_run_id_is_rejected():
    try:
        build_evidence_record(**base(measurement_kind="measured", metrics={"samples": 3}))
    except ValueError as exc:
        assert "benchmark_run_id" in str(exc)
    else:
        raise AssertionError("expected missing benchmark run ID to be rejected")

def test_bad_hash_is_rejected():
    try:
        build_evidence_record(**base(artifact_files=[{"role": "dit", "sha256": "bad"}]))
    except ValueError as exc:
        assert "sha256" in str(exc)
    else:
        raise AssertionError("expected malformed hash to be rejected")

def test_serialization_is_stable():
    record = build_evidence_record(**base())
    assert serialize_evidence_record(record).endswith("\n")
    assert serialize_evidence_record(record) == serialize_evidence_record(record)
