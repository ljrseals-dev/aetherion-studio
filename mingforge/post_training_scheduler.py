"""Resource-aware, journaled orchestration primitives for Aetherion training jobs.

This module schedules registered local worker adapters; it does not implement
training algorithms or execute model-supplied code.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
import json
from pathlib import Path
import threading
import uuid
from typing import Iterable


class JobState(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


_TERMINAL = {JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED}
_ALLOWED = {
    JobState.QUEUED: {JobState.RUNNING, JobState.CANCELLED},
    JobState.RUNNING: {JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED},
}


@dataclass(frozen=True)
class ResourceRequest:
    cpu_threads: int = 1
    ram_gib: float = 1.0
    gpu_count: int = 0
    vram_gib: float = 0.0

    def validate(self) -> None:
        if self.cpu_threads < 1 or self.ram_gib <= 0:
            raise ValueError("CPU threads and RAM request must be positive")
        if self.gpu_count < 0 or self.vram_gib < 0:
            raise ValueError("GPU resource requests cannot be negative")
        if self.gpu_count == 0 and self.vram_gib != 0:
            raise ValueError("VRAM cannot be requested without a GPU")


@dataclass(frozen=True)
class ResourceCapacity:
    cpu_threads: int
    ram_gib: float
    gpu_count: int = 0
    vram_gib: float = 0.0

    def validate(self) -> None:
        ResourceRequest(self.cpu_threads, self.ram_gib, self.gpu_count,
                        self.vram_gib).validate()


@dataclass(frozen=True)
class Backend:
    name: str
    task: str
    algorithms: tuple[str, ...]
    worker: str

    def supports(self, task: str, algorithm: str) -> bool:
        return self.task == task and algorithm in self.algorithms


@dataclass(frozen=True)
class JobSpec:
    task: str
    algorithm: str
    backend: str
    base_model: str
    dataset: str
    output_dir: str
    resources: ResourceRequest
    config: dict

    def validate(self) -> None:
        for name, value in (("task", self.task), ("algorithm", self.algorithm),
                            ("backend", self.backend), ("base_model", self.base_model),
                            ("dataset", self.dataset), ("output_dir", self.output_dir)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if not isinstance(self.config, dict):
            raise ValueError("config must be a JSON object")
        json.dumps(self.config, allow_nan=False)
        self.resources.validate()


class Scheduler:
    """Append-only JSONL event journal and deterministic resource admission."""

    def __init__(self, journal: str | Path, capacity: ResourceCapacity,
                 backends: Iterable[Backend]):
        capacity.validate()
        self.journal = Path(journal)
        self.capacity = capacity
        self.backends = {item.name: item for item in backends}
        if len(self.backends) == 0:
            raise ValueError("at least one explicitly registered backend is required")
        self._lock = threading.Lock()
        self._jobs: dict[str, dict] = {}
        self._replay()

    def _append(self, record: dict) -> None:
        self.journal.parent.mkdir(parents=True, exist_ok=True)
        with self.journal.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")
            stream.flush()

    def _replay(self) -> None:
        if not self.journal.exists():
            return
        with self.journal.open(encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, 1):
                try:
                    event = json.loads(line)
                    job_id = event["job_id"]
                    state = JobState(event["state"])
                    if not isinstance(job_id, str) or not job_id:
                        raise ValueError("invalid job ID")
                    self._jobs[job_id] = event
                except (ValueError, KeyError, TypeError) as exc:
                    raise ValueError(f"invalid scheduler journal line {line_number}") from exc
        # A process restart cannot prove that an old worker is still alive.
        # Requeue interrupted jobs rather than falsely marking them complete.
        for job_id, event in list(self._jobs.items()):
            if event["state"] == JobState.RUNNING.value:
                event = dict(event, state=JobState.QUEUED.value,
                             recovery_note="worker liveness not established after restart")
                self._append(event)
                self._jobs[job_id] = event

    def submit(self, spec: JobSpec) -> str:
        spec.validate()
        backend = self.backends.get(spec.backend)
        if backend is None or not backend.supports(spec.task, spec.algorithm):
            raise ValueError("no registered backend supports this task/algorithm")
        r = spec.resources
        c = self.capacity
        if (r.cpu_threads > c.cpu_threads or r.ram_gib > c.ram_gib
                or r.gpu_count > c.gpu_count or r.vram_gib > c.vram_gib):
            raise ValueError("job resource request exceeds scheduler capacity")
        with self._lock:
            job_id = str(uuid.uuid4())
            event = {
                "job_id": job_id, "state": JobState.QUEUED.value,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "spec": {
                    "task": spec.task, "algorithm": spec.algorithm,
                    "backend": spec.backend, "base_model": spec.base_model,
                    "dataset": spec.dataset, "output_dir": spec.output_dir,
                    "resources": asdict(spec.resources), "config": spec.config,
                },
            }
            self._append(event)
            self._jobs[job_id] = event
            return job_id

    def claim_next(self, task: str | None = None) -> dict | None:
        """Claim the first compatible queued job; caller starts its worker."""
        with self._lock:
            for job_id, event in self._jobs.items():
                if event["state"] != JobState.QUEUED.value:
                    continue
                spec = event["spec"]
                if task is not None and spec["task"] != task:
                    continue
                updated = dict(event, state=JobState.RUNNING.value,
                               started_at=datetime.now(timezone.utc).isoformat())
                self._append(updated)
                self._jobs[job_id] = updated
                return dict(updated)
        return None

    def finish(self, job_id: str, state: JobState, detail: str = "") -> dict:
        if state not in _TERMINAL:
            raise ValueError("finish state must be terminal")
        with self._lock:
            current = self._jobs.get(job_id)
            if current is None:
                raise KeyError(job_id)
            old = JobState(current["state"])
            if state not in _ALLOWED.get(old, set()):
                raise ValueError(f"invalid job transition: {old.value} -> {state.value}")
            updated = dict(current, state=state.value,
                           finished_at=datetime.now(timezone.utc).isoformat(),
                           detail=detail)
            self._append(updated)
            self._jobs[job_id] = updated
            return dict(updated)

    def get(self, job_id: str) -> dict:
        with self._lock:
            if job_id not in self._jobs:
                raise KeyError(job_id)
            return dict(self._jobs[job_id])

    def list_jobs(self) -> list[dict]:
        with self._lock:
            return [dict(item) for item in self._jobs.values()]
