"""Evidence-producing adapter for the pinned official Ming-Image infer.py CLI."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import json
import os
import platform
import re
import subprocess
import sys
import time

from PIL import Image

from .checkpoint_integrity import verify_checkpoint_manifest

TEXT_MODEL = "inclusionAI/Ming-Image-0.2-Design"
LAYER_MODEL = "inclusionAI/Ming-Image-0.2-Design-Layer"
PINNED_UPSTREAM_COMMIT = "041945f5c36d20cbf0fc6debc0a810a747e19644"


class MingExecutionError(RuntimeError):
    """Raised when upstream inference or output acceptance fails."""


@dataclass
class MingResult:
    task: str
    output_dir: Path
    files: list[Path]
    command: list[str]
    elapsed_seconds: float
    stdout: str
    stderr: str
    evidence_path: Path


def _file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _upstream_revision(repo: Path, expected: str | None) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            check=True, text=True, capture_output=True,
        )
        revision = result.stdout.strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        if expected is not None:
            raise MingExecutionError(
                "The Ming source checkout must be a Git repository at the pinned "
                f"upstream commit {expected}; source revision could not be verified."
            ) from exc
        return "unavailable-test-fixture"
    if expected is not None and revision != expected:
        raise MingExecutionError(
            f"Unapproved Ming source revision {revision}; expected pinned commit {expected}."
        )
    if expected is not None:
        dirty = subprocess.run(
            ["git", "-C", str(repo), "status", "--porcelain"],
            check=True, text=True, capture_output=True,
        ).stdout.strip()
        if dirty:
            raise MingExecutionError("Ming source checkout is modified; refusing unreviewed inference.")
    return revision


def _validate_png(path: Path, expected_size: tuple[int, int] | None = None) -> dict:
    try:
        with Image.open(path) as image:
            if image.format != "PNG":
                raise MingExecutionError(f"Inference output is not a PNG: {path}")
            image.verify()
        with Image.open(path) as image:
            width, height = image.size
            mode = image.mode
            if width < 1 or height < 1:
                raise MingExecutionError(f"Inference output has invalid dimensions: {path}")
            if expected_size is not None and image.size != expected_size:
                raise MingExecutionError(
                    f"Generated image dimensions {image.size} do not match requested {expected_size}: {path}"
                )
            has_alpha = "A" in image.getbands()
    except MingExecutionError:
        raise
    except Exception as exc:
        raise MingExecutionError(f"Inference produced an unreadable PNG: {path}: {exc}") from exc
    return {
        "file": str(path),
        "sha256": _file_sha256(path),
        "width": width,
        "height": height,
        "mode": mode,
        "has_alpha_channel": has_alpha,
        "bytes": path.stat().st_size,
    }


class MingCLI:
    """Run the pinned upstream repository without copying or modifying it.

    Production calls require a clean checkout at PINNED_UPSTREAM_COMMIT.
    The expected revision override exists only to support isolated adapter tests.
    """

    def __init__(
        self,
        repo: str | Path | None = None,
        python: str = sys.executable,
        *,
        expected_upstream_commit: str | None = PINNED_UPSTREAM_COMMIT,
    ):
        self.repo = Path(repo or os.environ.get("MING_IMAGE_REPO", "")).expanduser().resolve()
        self.python = python
        self.expected_upstream_commit = expected_upstream_commit
        if not (self.repo / "infer.py").is_file():
            raise FileNotFoundError(
                "Ming inference repository not found. Clone https://github.com/inclusionAI/Ming-Image "
                "and pass --ming-repo /path/to/Ming-Image or set MING_IMAGE_REPO."
            )

    def _run(
        self, task: str, model: str, output_dir: str | Path, *,
        prompt: str | Path | None = None, input_image: str | Path | None = None,
        width: int | None = None, height: int | None = None,
        resolution: int = 512, steps: int = 12, cfg: float | None = None,
        seed: int | None = None, attention: str = "eager",
        extra_args: list[str] | None = None, offline: bool = False,
        revision: str | None = None, device: str = "cuda:0",
        device_map: str = "balanced", num_gpus: int = 1,
        dtype: str = "bfloat16",
        checkpoint_manifest: str | Path | None = None,
        checkpoint_dir: str | Path | None = None,
        checkpoint_manifest_sha256: str | None = None,
        accepted_licenses: set[str] | frozenset[str] | None = None,
    ) -> MingResult:
        if self.expected_upstream_commit is not None:
            if not revision or not re.fullmatch(r"[0-9a-fA-F]{40}", revision):
                raise ValueError("production Ming inference requires an immutable 40-character model commit revision via --revision")
        source_revision = _upstream_revision(self.repo, self.expected_upstream_commit)
        supplied = (checkpoint_manifest is not None, checkpoint_dir is not None,
                    checkpoint_manifest_sha256 is not None, accepted_licenses is not None)
        checkpoint_verification = None
        if any(supplied) and not all(supplied):
            raise ValueError("checkpoint manifest, directory, pinned manifest SHA-256, and accepted license policy must be supplied together")
        if self.expected_upstream_commit is not None and not all(supplied):
            raise MingExecutionError("production Ming inference requires a verified local checkpoint manifest, directory, pinned manifest SHA-256, and explicit accepted license policy")
        if all(supplied):
            checkpoint_verification = verify_checkpoint_manifest(
                checkpoint_manifest, checkpoint_dir,
                expected_manifest_sha256=checkpoint_manifest_sha256,
                expected_model_id=model, expected_revision=revision,
                expected_task=task, accepted_licenses=accepted_licenses,
            )
        checkpoint_root = Path(checkpoint_dir).expanduser().resolve() if checkpoint_verification else None
        out = Path(output_dir).expanduser().resolve()
        out.mkdir(parents=True, exist_ok=True)
        previous = {
            path: (path.stat().st_mtime_ns, path.stat().st_size, path.stat().st_ino)
            for path in out.rglob("*.png") if path.is_file()
        }
        cmd = [self.python, str(self.repo / "infer.py"), "--model", str(checkpoint_root) if checkpoint_root else model, "--task", task]
        prompt_hash = None
        if prompt is not None:
            prompt_path = Path(prompt).expanduser()
            if prompt_path.is_file():
                prompt_value = prompt_path.read_bytes()
                prompt_arg = str(prompt_path.resolve())
            else:
                prompt_value = str(prompt).encode("utf-8")
                prompt_arg = str(prompt)
            prompt_hash = sha256(prompt_value).hexdigest()
            cmd += ["--prompt", prompt_arg]
        if revision:
            cmd += ["--revision", revision]
        if offline:
            cmd += ["--local-files-only"]
        input_hash = None
        if input_image is not None:
            img = Path(input_image).expanduser().resolve()
            if not img.is_file():
                raise FileNotFoundError(img)
            input_hash = _file_sha256(img)
            cmd += ["--input-image", str(img)]
        if task == "text-to-image":
            if width is None or height is None or width < 64 or height < 64:
                raise ValueError("text-to-image requires width and height >= 64")
            cmd += ["--width", str(width), "--height", str(height)]
            if cfg is not None:
                cmd += ["--cfg", str(cfg)]
        elif task == "layer-decompose":
            if input_image is None:
                raise ValueError("layer-decompose requires --input-image")
            if resolution not in (512, 1024):
                raise ValueError("layer resolution must be 512 or 1024")
            cmd += ["--resolution", str(resolution)]
            if cfg is not None:
                cmd += ["--cfg", str(cfg)]
        else:
            raise ValueError(f"unsupported Ming task: {task}")
        if steps < 1:
            raise ValueError("steps must be positive")
        if device not in ("cpu", "mps", "cuda") and not (
            device.startswith("cuda:") and device[5:].isdigit()
        ):
            raise ValueError("device must be cpu, cuda, cuda:N, or mps")
        if device_map not in ("balanced", "none", "auto"):
            raise ValueError("device_map must be balanced, none, or auto")
        if num_gpus < 1:
            raise ValueError("num_gpus must be positive")
        if dtype not in ("bfloat16", "float16", "float32"):
            raise ValueError("dtype must be bfloat16, float16, or float32")
        cmd += [
            "--steps", str(steps), "--attn-implementation", attention,
            "--output-dir", str(out), "--device", device,
            "--device-map", device_map, "--num-gpus", str(num_gpus), "--dtype", dtype,
        ]
        if seed is not None:
            cmd += ["--seed", str(seed)]
        if extra_args:
            cmd += list(extra_args)
        started = time.time()
        env = os.environ.copy()
        if offline:
            env["HF_HUB_OFFLINE"] = "1"
            env["TRANSFORMERS_OFFLINE"] = "1"
        proc = subprocess.run(cmd, cwd=self.repo, env=env, text=True, capture_output=True)
        elapsed = time.time() - started
        if proc.returncode:
            raise MingExecutionError(
                f"Ming inference failed (exit {proc.returncode}).\n"
                f"Command: {' '.join(cmd)}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )
        if checkpoint_verification is not None:
            post_run = verify_checkpoint_manifest(
                checkpoint_manifest, checkpoint_dir,
                expected_manifest_sha256=checkpoint_manifest_sha256,
                expected_model_id=model, expected_revision=revision,
                expected_task=task, accepted_licenses=accepted_licenses,
            )
            if post_run != checkpoint_verification:
                raise MingExecutionError("checkpoint contents changed during inference; refusing to record accepted outputs")
        candidates = sorted(path for path in out.rglob("*.png") if path.is_file())
        files = [
            path for path in candidates
            if path not in previous or
            (path.stat().st_mtime_ns, path.stat().st_size, path.stat().st_ino) != previous[path]
        ]
        if not files:
            raise MingExecutionError(
                f"Ming CLI returned success but produced no new PNG files in {out}. "
                f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )
        expected_size = (width, height) if task == "text-to-image" else None
        outputs = [_validate_png(path, expected_size) for path in files]
        try:
            torch_version = version("torch")
        except PackageNotFoundError:
            torch_version = None
        evidence = {
            "schema_version": 1,
            "status": "inference_process_succeeded_outputs_validated",
            "task": task,
            "model": model,
            "model_revision": revision,
            "checkpoint_verification": checkpoint_verification,
            "upstream_repository": "https://github.com/inclusionAI/Ming-Image",
            "upstream_commit": source_revision,
            "pinned_upstream_commit": self.expected_upstream_commit,
            "prompt_sha256": prompt_hash,
            "input_image_sha256": input_hash,
            "parameters": {
                "steps": steps, "cfg": cfg, "seed": seed, "attention": attention,
                "device": device, "device_map": device_map, "num_gpus": num_gpus,
                "dtype": dtype, "offline": offline, "width": width, "height": height,
                "resolution": resolution,
            },
            "runtime": {
                "python": platform.python_version(),
                "platform": platform.platform(),
                "torch": torch_version,
            },
            "elapsed_seconds": round(elapsed, 6),
            "exit_code": proc.returncode,
            "command": cmd,
            "outputs": outputs,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "note": "Validated files and process status do not independently prove model quality or GPU compatibility.",
        }
        evidence_path = out / "inference-evidence.json"
        evidence_path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        return MingResult(task, out, files, cmd, elapsed, proc.stdout, proc.stderr, evidence_path)

    def generate(
        self, prompt: str, output_dir: str | Path, *, model: str = TEXT_MODEL,
        width: int = 1024, height: int = 1024, steps: int = 12,
        cfg: float = 1.0, seed: int = 42, attention: str = "eager",
        offline: bool = False, revision: str | None = None, device: str = "cuda:0",
        device_map: str = "balanced", num_gpus: int = 1, dtype: str = "bfloat16",
        checkpoint_manifest: str | Path | None = None,
        checkpoint_dir: str | Path | None = None,
        checkpoint_manifest_sha256: str | None = None,
        accepted_licenses: set[str] | frozenset[str] | None = None,
    ) -> MingResult:
        return self._run(
            "text-to-image", model, output_dir, prompt=prompt, width=width, height=height,
            steps=steps, cfg=cfg, seed=seed, attention=attention, offline=offline,
            revision=revision, device=device, device_map=device_map, num_gpus=num_gpus, dtype=dtype,
            checkpoint_manifest=checkpoint_manifest, checkpoint_dir=checkpoint_dir,
            checkpoint_manifest_sha256=checkpoint_manifest_sha256, accepted_licenses=accepted_licenses,
        )

    def decompose(
        self, input_image: str | Path, output_dir: str | Path, *,
        prompt: str | Path | None = None, num_layers: int | None = None,
        model: str = LAYER_MODEL, resolution: int = 512, steps: int = 12,
        cfg: float = 2.0, attention: str = "eager", offline: bool = False,
        revision: str | None = None, device: str = "cuda:0",
        device_map: str = "balanced", num_gpus: int = 1, dtype: str = "bfloat16",
        checkpoint_manifest: str | Path | None = None,
        checkpoint_dir: str | Path | None = None,
        checkpoint_manifest_sha256: str | None = None,
        accepted_licenses: set[str] | frozenset[str] | None = None,
    ) -> MingResult:
        if prompt is None and (num_layers is None or num_layers < 1):
            raise ValueError("provide a layer prompt or num_layers >= 1")
        if prompt is None:
            prompt = f"Decompose this image into {num_layers} layers."
        return self._run(
            "layer-decompose", model, output_dir, prompt=prompt, input_image=input_image,
            resolution=resolution, steps=steps, cfg=cfg, attention=attention, offline=offline,
            revision=revision, device=device, device_map=device_map, num_gpus=num_gpus, dtype=dtype,
            checkpoint_manifest=checkpoint_manifest, checkpoint_dir=checkpoint_dir,
            checkpoint_manifest_sha256=checkpoint_manifest_sha256, accepted_licenses=accepted_licenses,
        )
