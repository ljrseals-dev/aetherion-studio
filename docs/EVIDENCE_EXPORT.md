# Benchmark evidence export

Aetherion emits canonical schema-v1 records through `mingforge.evidence.build_evidence_record`.

This helper does not execute inference and does not invent measurements. An estimated or simulated record remains `catalog_verified`. Only a completed real run with `measurement_kind="measured"`, a non-empty `benchmark_run_id`, and `metrics.samples >= 1` becomes `benchmarked`.

Artifact SHA-256 hashes, model revision, Aetherion source commit, runtime version, hardware identity, and prompt-set hash are explicit inputs. Keep raw output files in a versioned artifact bundle and pass relative paths or immutable artifact URLs in `outputs`.

The canonical schema is maintained in [Text-to-Image](https://github.com/ljrseals-dev/Text-to-Image/blob/main/schemas/benchmark-evidence.schema.json). Aetherion's capability registry remains a candidate compatibility matrix, not measured evidence.
