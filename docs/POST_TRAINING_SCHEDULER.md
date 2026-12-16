# Aetherion post-training scheduler (first slice)

This milestone adds a local-first scheduler core. It is an orchestration and
admission-control primitive, not a new trainer and not a claim that every
post-training algorithm is implemented.

## Current registered capability

- Task: `causal_lm`
- Algorithm: `lora_sft`
- Backend: `local-lora`, delegating to the existing MingForge distillation
  implementation.

DPO, ORPO, PPO, GRPO, full fine-tuning, Ming-Image transformer training, and
video-model training are **not registered** by this milestone. They must be
added as separately reviewed worker adapters with their own dependency,
resource, checkpoint, and evaluation contracts.

## Contract

`mingforge.post_training_scheduler` provides:

- Explicit backend registration; unsupported task/algorithm pairs fail closed.
- Resource admission against CPU, RAM, GPU-count, and VRAM capacity.
- Append-only JSONL state journaling.
- Queued/running/succeeded/failed/cancelled lifecycle validation.
- Restart recovery that requeues jobs whose worker liveness cannot be proven.

The scheduler does not spawn a shell, execute dataset code, download models,
or infer successful training from a process launch. A worker integration must
invoke the existing Python API directly, capture its real exit/result, and
call `finish` with evidence. Resource capacity is operator-supplied and is not
a hardware probe. Only one worker should be launched per claimed job by the
embedding application; cross-process locking and distributed scheduling are
not included yet.

## Minimal use

```python
from mingforge.post_training_scheduler import (
    Backend, JobSpec, ResourceCapacity, ResourceRequest, Scheduler,
)

scheduler = Scheduler(
    "artifacts/post-training/jobs.jsonl",
    ResourceCapacity(cpu_threads=8, ram_gib=32, gpu_count=1, vram_gib=24),
    [Backend("local-lora", "causal_lm", ("lora_sft",), "mingforge.distillation")],
)
job_id = scheduler.submit(JobSpec(
    task="causal_lm", algorithm="lora_sft", backend="local-lora",
    base_model="/models/student", dataset="/data/verified.jsonl",
    output_dir="artifacts/student-lora",
    resources=ResourceRequest(cpu_threads=4, ram_gib=8, gpu_count=1, vram_gib=12),
    config={"seed": 42, "epochs": 1},
))
claimed = scheduler.claim_next("causal_lm")
# The host application now invokes its registered worker and reports the
# actual result using scheduler.finish(job_id, JobState.SUCCEEDED or FAILED).
```

The scheduler is deliberately separate from Ming-Image inference. Existing
Ming-Image generation and Design-Layer decomposition remain inference
workflows; image-model fine-tuning requires a distinct trainer and is not
implied by this LLM scheduler.

## Validation

The focused tests cover lifecycle transitions, resource rejection, journal
replay, interrupted-worker recovery, and corrupt-journal rejection. They do
not run a model, train an adapter, or validate GPU resource detection.
