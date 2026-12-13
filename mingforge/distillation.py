from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path
from typing import Any


VERIFIERS = {"exact_match", "contains", "json_valid"}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalise(value: str) -> str:
    return " ".join(value.strip().split())


def verify_trajectory(record: dict[str, Any]) -> tuple[bool, str]:
    """Apply a small, deterministic verifier; never execute dataset-supplied code."""
    prompt = record.get("prompt")
    completion = record.get("completion")
    verifier = record.get("verifier")
    reference = record.get("reference", "")
    if not isinstance(prompt, str) or not prompt.strip():
        return False, "missing_prompt"
    if not isinstance(completion, str) or not completion.strip():
        return False, "missing_completion"
    if verifier not in VERIFIERS:
        return False, "unsupported_verifier"
    if verifier == "exact_match":
        passed = _normalise(completion) == _normalise(str(reference))
    elif verifier == "contains":
        passed = bool(str(reference)) and str(reference) in completion
    else:
        try:
            json.loads(completion)
            passed = True
        except (TypeError, ValueError):
            passed = False
    return (True, "verified") if passed else (False, "verification_failed")


def filter_trajectories(input_path: str | Path, output_path: str | Path,
                        report_path: str | Path | None = None) -> dict[str, Any]:
    """Keep only records that pass an explicit built-in verifier."""
    source = Path(input_path)
    destination = Path(output_path)
    report_file = Path(report_path) if report_path is not None else None
    paths = [source.resolve(), destination.resolve()]
    if report_file is not None:
        paths.append(report_file.resolve())
    if len(set(paths)) != len(paths):
        raise ValueError("input, output, and report paths must be different")
    destination.parent.mkdir(parents=True, exist_ok=True)
    rejected: dict[str, int] = {}
    total = 0
    with source.open("r", encoding="utf-8") as stream, destination.open("w", encoding="utf-8") as output:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            total += 1
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                rejected["invalid_jsonl"] = rejected.get("invalid_jsonl", 0) + 1
                continue
            if not isinstance(record, dict):
                rejected["record_not_object"] = rejected.get("record_not_object", 0) + 1
                continue
            passed, reason = verify_trajectory(record)
            if passed:
                clean = {key: record[key] for key in ("id", "prompt", "completion", "reference") if key in record}
                clean["verifier"] = record["verifier"]
                clean["id"] = str(clean.get("id") or f"line-{line_number}")
                clean["verification"] = {
                    "status": "passed",
                    "verifier": record["verifier"],
                    "reference_sha256": hashlib.sha256(
                        str(record.get("reference", "")).encode("utf-8")
                    ).hexdigest(),
                }
                output.write(json.dumps(clean, ensure_ascii=False) + "\n")
            else:
                rejected[reason] = rejected.get(reason, 0) + 1
    report = {
        "schema_version": 1,
        "source": str(source),
        "source_sha256": _sha256(source),
        "accepted_file": str(destination),
        "accepted_sha256": _sha256(destination),
        "total_records": total,
        "accepted_records": total - sum(rejected.values()),
        "rejected_records": sum(rejected.values()),
        "rejection_reasons": rejected,
        "verifiers": sorted(VERIFIERS),
    }
    if report_file is not None:
        report_file.parent.mkdir(parents=True, exist_ok=True)
        report_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def _is_sha256(value: str) -> bool:
    try:
        return len(bytes.fromhex(value)) == 32
    except ValueError:
        return False


def load_verified_records(dataset_path: str | Path) -> list[dict[str, Any]]:
    """Load only JSONL records carrying a successful filter provenance marker."""
    records: list[dict[str, Any]] = []
    with Path(dataset_path).open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSONL at line {line_number}") from exc
            if not isinstance(record, dict):
                raise ValueError(f"record at line {line_number} must be an object")
            verification = record.get("verification")
            if (
                not isinstance(record.get("prompt"), str)
                or not record["prompt"].strip()
                or not isinstance(record.get("completion"), str)
                or not record["completion"].strip()
                or not isinstance(verification, dict)
                or verification.get("status") != "passed"
                or verification.get("verifier") not in VERIFIERS
                or not isinstance(verification.get("reference_sha256"), str)
                or len(verification["reference_sha256"]) != 64
                or not _is_sha256(verification["reference_sha256"])
                or verification["reference_sha256"] != hashlib.sha256(
                    str(record.get("reference", "")).encode("utf-8")
                ).hexdigest()
                or verification.get("verifier") != record.get("verifier")
            ):
                raise ValueError(f"record at line {line_number} lacks valid verification provenance")
            records.append(record)
    if not records:
        raise ValueError("at least one verified record is required")
    return records


def split_records(records: list[dict[str, str]], eval_fraction: float = 0.1,
                  seed: int = 42) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    if not 0.0 < eval_fraction < 1.0:
        raise ValueError("eval_fraction must be between 0 and 1")
    if len(records) < 2:
        raise ValueError("at least two verified records are required")
    indices = list(range(len(records)))
    random.Random(seed).shuffle(indices)
    eval_count = max(1, min(len(records) - 1, round(len(records) * eval_fraction)))
    eval_indices = set(indices[:eval_count])
    train = [record for index, record in enumerate(records) if index not in eval_indices]
    evaluation = [record for index, record in enumerate(records) if index in eval_indices]
    return train, evaluation


def train_lora(base_model: str, dataset_path: str | Path, output_dir: str | Path,
               *, rank: int = 8, alpha: int = 16, dropout: float = 0.05,
               epochs: float = 1.0, learning_rate: float = 2e-4,
               max_length: int = 1024, batch_size: int = 1,
               eval_fraction: float = 0.1, seed: int = 42,
               target_modules: tuple[str, ...] = ("q_proj", "v_proj")) -> dict[str, Any]:
    """Train an adapter on a local causal-LM checkpoint; base weights remain frozen."""
    if rank < 1 or alpha < 1 or max_length < 16 or batch_size < 1 or epochs <= 0:
        raise ValueError("rank, alpha, max_length, batch_size and epochs must be positive")
    if not 0.0 <= dropout < 1.0 or learning_rate <= 0:
        raise ValueError("dropout must be in [0, 1) and learning_rate must be positive")
    if not target_modules or any(not item.strip() for item in target_modules):
        raise ValueError("at least one non-empty LoRA target module is required")
    try:
        import torch
        from peft import LoraConfig, TaskType, get_peft_model
        from transformers import AutoModelForCausalLM, AutoTokenizer, Trainer, TrainingArguments, DataCollatorForSeq2Seq
    except ImportError as exc:
        raise RuntimeError('Install the optional training dependencies with: pip install -e ".[distill]"') from exc

    data_file = Path(dataset_path)
    records = load_verified_records(data_file)
    train_records, eval_records = split_records(records, eval_fraction, seed)
    tokenizer = AutoTokenizer.from_pretrained(base_model, local_files_only=True, trust_remote_code=False)
    if tokenizer.eos_token_id is None:
        raise ValueError("student tokenizer must define an EOS token")
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    def encode(record: dict[str, str]) -> dict[str, list[int]]:
        prompt_ids = tokenizer(record["prompt"], add_special_tokens=True,
                               truncation=True, max_length=max_length // 2)["input_ids"]
        completion_ids = tokenizer(record["completion"], add_special_tokens=False,
                                   truncation=True,
                                   max_length=max(1, max_length - len(prompt_ids) - 1))["input_ids"]
        completion_ids = completion_ids + [tokenizer.eos_token_id]
        input_ids = (prompt_ids + completion_ids)[:max_length]
        labels = ([-100] * min(len(prompt_ids), len(input_ids))
                  + completion_ids)[:len(input_ids)]
        attention_mask = [1] * len(input_ids)
        return {"input_ids": input_ids, "attention_mask": attention_mask, "labels": labels}

    class EncodedDataset(torch.utils.data.Dataset):
        def __init__(self, items: list[dict[str, str]]):
            self.items = [encode(item) for item in items]
        def __len__(self) -> int:
            return len(self.items)
        def __getitem__(self, index: int) -> dict[str, Any]:
            # Batch collation pads only to the longest sequence in this batch.
            return self.items[index]

    model = AutoModelForCausalLM.from_pretrained(
        base_model, local_files_only=True, trust_remote_code=False
    )
    model.config.use_cache = False
    config = LoraConfig(
        task_type=TaskType.CAUSAL_LM, r=rank, lora_alpha=alpha,
        lora_dropout=dropout, target_modules=list(target_modules),
        bias="none",
    )
    model = get_peft_model(model, config)
    model.print_trainable_parameters()
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    args = TrainingArguments(
        output_dir=str(destination / "trainer-state"),
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        learning_rate=learning_rate,
        logging_steps=10,
        save_strategy="no",
        report_to="none",
        seed=seed,
        remove_unused_columns=False,
    )
    collator = DataCollatorForSeq2Seq(
        tokenizer=tokenizer, model=model, padding=True,
        pad_to_multiple_of=8 if torch.cuda.is_available() else None,
        label_pad_token_id=-100, return_tensors="pt",
    )
    trainer = Trainer(
        model=model, args=args,
        train_dataset=EncodedDataset(train_records),
        eval_dataset=EncodedDataset(eval_records),
        data_collator=collator,
    )
    trainer.train()
    metrics = trainer.evaluate()
    adapter_dir = destination / "adapter"
    model.save_pretrained(adapter_dir)
    tokenizer.save_pretrained(adapter_dir)
    result = {
        "schema_version": 1,
        "training_mode": "lora_sft",
        "base_model": base_model,
        "base_config_sha256": (
            _sha256(Path(base_model) / "config.json")
            if (Path(base_model) / "config.json").is_file() else None
        ),
        "base_weights_frozen": True,
        "adapter_path": str(adapter_dir),
        "dataset_path": str(data_file),
        "dataset_sha256": _sha256(data_file),
        "records": {"train": len(train_records), "held_out": len(eval_records)},
        "lora": {"rank": rank, "alpha": alpha, "dropout": dropout,
                 "target_modules": list(target_modules)},
        "training": {"epochs": epochs, "learning_rate": learning_rate,
                     "max_length": max_length, "batch_size": batch_size, "seed": seed},
        "held_out_metrics": metrics,
        "evaluation_note": "Held-out loss only; run evaluate-lora for generated-output task verification.",
    }
    (destination / "training-manifest.json").write_text(
        json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8"
    )
    return result


def evaluate_lora(base_model: str, adapter_dir: str | Path,
                  dataset_path: str | Path, output_path: str | Path,
                  *, eval_fraction: float = 0.1, seed: int = 42,
                  max_new_tokens: int = 256, max_examples: int | None = None) -> dict[str, Any]:
    """Generate held-out student answers and score them with each record's verifier."""
    if max_new_tokens < 1:
        raise ValueError("max_new_tokens must be positive")
    if max_examples is not None and max_examples < 1:
        raise ValueError("max_examples must be positive")
    records = load_verified_records(dataset_path)
    _, held_out = split_records(records, eval_fraction, seed)
    if max_examples is not None:
        held_out = held_out[:max_examples]
    try:
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as exc:
        raise RuntimeError('Install the optional training dependencies with: pip install -e ".[distill]"') from exc

    tokenizer = AutoTokenizer.from_pretrained(
        base_model, local_files_only=True, trust_remote_code=False
    )
    model = AutoModelForCausalLM.from_pretrained(
        base_model, local_files_only=True, trust_remote_code=False
    )
    model = PeftModel.from_pretrained(
        model, str(adapter_dir), local_files_only=True
    )
    model.eval()
    device = next(model.parameters()).device
    results: list[dict[str, Any]] = []
    totals: dict[str, dict[str, int]] = {}
    for record in held_out:
        inputs = tokenizer(
            record["prompt"], return_tensors="pt",
            truncation=True, max_length=2048,
        )
        inputs = {key: value.to(device) for key, value in inputs.items()}
        with torch.inference_mode():
            generated = model.generate(
                **inputs, max_new_tokens=max_new_tokens,
                do_sample=False,
                pad_token_id=tokenizer.pad_token_id or tokenizer.eos_token_id,
                eos_token_id=tokenizer.eos_token_id,
            )
        completion = tokenizer.decode(
            generated[0, inputs["input_ids"].shape[1]:],
            skip_special_tokens=True,
        ).strip()
        candidate = {
            "prompt": record["prompt"],
            "completion": completion,
            "verifier": record["verifier"],
            "reference": record.get("reference", ""),
        }
        passed, reason = verify_trajectory(candidate)
        verifier = record["verifier"]
        bucket = totals.setdefault(verifier, {"passed": 0, "failed": 0})
        bucket["passed" if passed else "failed"] += 1
        results.append({
            "id": record.get("id"),
            "verifier": verifier,
            "passed": passed,
            "reason": reason,
            "completion": completion,
            "reference_sha256": record["verification"]["reference_sha256"],
        })
    total = len(results)
    passed_count = sum(1 for item in results if item["passed"])
    report = {
        "schema_version": 1,
        "evaluation": "held_out_generated_output",
        "base_model": base_model,
        "adapter_dir": str(adapter_dir),
        "dataset_sha256": _sha256(Path(dataset_path)),
        "seed": seed,
        "eval_fraction": eval_fraction,
        "max_new_tokens": max_new_tokens,
        "examples_evaluated": total,
        "passed": passed_count,
        "failed": total - passed_count,
        "pass_rate": passed_count / total if total else 0.0,
        "by_verifier": totals,
        "results": results,
        "warning": "A deterministic verifier measures only its encoded criterion; review held-out coverage and verifier quality before promotion.",
    }
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report
