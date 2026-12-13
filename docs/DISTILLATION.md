# Teacher-to-student distillation and LoRA SFT

This workflow is for **small causal language-model students**. It does not train Ming-Image, its diffusion transformer, KDA/Gated DSA layers, or the image-generation checkpoints. Ming's official inference and layer-decomposition paths are unchanged.

## 1. Prepare teacher trajectories

Create UTF-8 JSONL records. Each source record must include a prompt, completion, verifier, and (except for `json_valid`) a reference:

```json
{"id":"math-001","prompt":"What is 19 + 23?","completion":"42","verifier":"exact_match","reference":"42"}
{"id":"json-001","prompt":"Return a JSON object with ok=true.","completion":"{\"ok\":true}","verifier":"json_valid"}
```

The repository does not silently call a paid teacher API. Generate examples with a teacher/provider of your choice, retain the raw source, and account for provider cost separately.

## 2. Filter by verifiable outcome

```bash
mingforge distill filter \
  --input data/teacher-trajectories.jsonl \
  --output data/verified-trajectories.jsonl \
  --report artifacts/distillation/filter-report.json
```

Supported deterministic verifiers:

- `exact_match`: whitespace-normalized completion equals the reference.
- `contains`: completion contains the reference string.
- `json_valid`: completion parses as JSON.

Unsupported verifier names fail closed. Regular-expression verification is deliberately excluded from this built-in set so untrusted patterns cannot trigger pathological backtracking. No dataset-supplied code is executed.

Each accepted record carries a `verification` marker with the passing verifier and SHA-256 digest of its reference. The report records source and accepted-file SHA-256 hashes, counts, and rejection reasons. The trainer requires these markers and rejects raw, unfiltered JSONL. These generic checks are starting points; high-stakes or domain-specific tasks should use independently reviewed ground-truth labels and stronger task-specific verification before training.

The input, accepted-output, and report paths must be distinct; the filter refuses path collisions rather than overwriting its source.

## 3. Train a local student with LoRA

Install the optional dependencies in an isolated environment:

```bash
python -m pip install -e ".[distill]"
```

Download/prepare a small causal-LM checkpoint separately, review its license, and point the trainer at its local directory. Model loading is local-files-only and disables remote model code execution.

```bash
mingforge distill train-lora \
  --base-model /models/student-instruct \
  --dataset data/verified-trajectories.jsonl \
  --output artifacts/student-lora \
  --rank 8 --alpha 16 --target-modules q_proj,v_proj \
  --epochs 1 --eval-fraction 0.1
```

The base model weights are frozen; only LoRA adapter parameters are trainable. The output contains `adapter/` and `training-manifest.json`. The manifest records the base-model identifier, available base config hash, dataset hash, adapter settings, split counts and held-out loss metrics. The model checkpoint itself is not copied into the repository.

The trainer uses a deterministic held-out split and reports evaluation loss. Loss is not proof of task competence: run the task's verifier on held-out prompts and compare the student against the teacher and ground truth before promoting an adapter. Use the separate `evaluate-lora` command below to score generated answers.


## 4. Generated-output held-out evaluation

After training, run the student on the held-out portion of the same deterministic split. The filter output retains the reference answer and verifier identity, and the loader checks the reference digest before training or evaluation.

```bash
mingforge distill evaluate-lora \\
  --base-model /models/student-instruct \\
  --adapter artifacts/student-lora/adapter \\
  --dataset data/verified-trajectories.jsonl \\
  --eval-fraction 0.1 --seed 42 \\
  --out artifacts/distillation/held-out-evaluation.json
```

Generation is deterministic (greedy decoding). The report includes each generated answer, verifier result, aggregate pass rate, per-verifier counts, and the dataset hash. The evaluation uses the same `eval_fraction` and `seed` as training so it selects the same held-out records. Do not change either between training and evaluation. The evaluator does not train on or update the adapter.

For a valid comparison, keep a separate untouched test set for final reporting; repeatedly tuning against the held-out split can overfit decisions to it. These built-in verifiers measure only their defined criterion and are not a substitute for expert review or broader task benchmarks.

## 5. Resource and provenance limits

- This path is for a student that fits the available local hardware. It does not make a multi-terabyte teacher checkpoint fit in memory.
- LoRA reduces trainable parameters; the student base checkpoint still has to be loaded.
- No automatic full fine-tuning, RL, DPO, image-model training, model-code execution, or teacher API billing is enabled.
- Record the exact student checkpoint revision and license alongside the training manifest for release-grade reproducibility. The config hash alone is not a complete hash of all model weights.
- Do not mix adapter weights with base-model weights. Load an adapter only with its compatible base checkpoint.
