"""Executable adapter for the official inclusionAI/Ming-Image infer.py CLI."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import os, subprocess, sys, time

TEXT_MODEL = "inclusionAI/Ming-Image-0.2-Design"
LAYER_MODEL = "inclusionAI/Ming-Image-0.2-Design-Layer"

class MingExecutionError(RuntimeError):
    pass

@dataclass
class MingResult:
    task: str
    output_dir: Path
    files: list[Path]
    command: list[str]
    elapsed_seconds: float
    stdout: str
    stderr: str

class MingCLI:
    """Runs the upstream Ming-Image repository without copying or modifying it.

    `repo` must point to a clone of https://github.com/inclusionAI/Ming-Image.
    Model weights may be local directories or Hugging Face repository IDs.
    """
    def __init__(self, repo: str | Path | None = None, python: str = sys.executable):
        self.repo = Path(repo or os.environ.get("MING_IMAGE_REPO", "")).expanduser().resolve()
        self.python = python
        if not str(self.repo) or not (self.repo / "infer.py").is_file():
            raise FileNotFoundError(
                "Ming inference repository not found. Clone https://github.com/inclusionAI/Ming-Image "
                "and pass --ming-repo /path/to/Ming-Image or set MING_IMAGE_REPO."
            )

    def _run(self, task: str, model: str, output_dir: str | Path, *,
             prompt: str | Path | None = None, input_image: str | Path | None = None,
             width: int | None = None, height: int | None = None,
             resolution: int = 512, steps: int = 12, cfg: float | None = None,
             seed: int | None = None, attention: str = "eager",
             extra_args: list[str] | None = None, offline: bool = False,
             revision: str | None = None, device: str = "cuda:0",\n             device_map: str = "balanced", num_gpus: int = 1,\n             dtype: str = "bfloat16") -> MingResult:
        out = Path(output_dir).expanduser().resolve()
        out.mkdir(parents=True, exist_ok=True)
        cmd = [self.python, str(self.repo / "infer.py"), "--model", model, "--task", task]
        if prompt is not None:
            prompt_path = Path(prompt).expanduser()
            cmd += ["--prompt", str(prompt_path.resolve() if prompt_path.is_file() else prompt)]
        if revision:
            cmd += ["--revision", revision]
        if offline:
            cmd += ["--local-files-only"]
        if input_image is not None:
            img = Path(input_image).expanduser().resolve()
            if not img.is_file(): raise FileNotFoundError(img)
            cmd += ["--input-image", str(img)]
        if task == "text-to-image":
            if width is None or height is None or width < 64 or height < 64:
                raise ValueError("text-to-image requires width and height >= 64")
            cmd += ["--width", str(width), "--height", str(height)]
            if cfg is not None: cmd += ["--cfg", str(cfg)]
        elif task == "layer-decompose":
            if input_image is None: raise ValueError("layer-decompose requires --input-image")
            if resolution not in (512, 1024): raise ValueError("layer resolution must be 512 or 1024")
            cmd += ["--resolution", str(resolution)]
            if cfg is not None: cmd += ["--cfg", str(cfg)]
        else:
            raise ValueError(f"unsupported Ming task: {task}")
        if steps < 1: raise ValueError("steps must be positive")
        if device != "cpu" and device != "mps" and device != "cuda" and not (device.startswith("cuda:") and device[5:].isdigit()):
            raise ValueError("device must be cpu, cuda, cuda:N, or mps")
        if device_map not in ("balanced", "none", "auto"):
            raise ValueError("device_map must be balanced, none, or auto")
        if num_gpus < 1:
            raise ValueError("num_gpus must be positive")
        if dtype not in ("bfloat16", "float16", "float32"):
            raise ValueError("dtype must be bfloat16, float16, or float32")
        cmd += ["--steps", str(steps), "--attn-implementation", attention, "--output-dir", str(out),\n                "--device", device, "--device-map", device_map, "--num-gpus", str(num_gpus), "--dtype", dtype]
        if seed is not None: cmd += ["--seed", str(seed)]
        if extra_args: cmd += list(extra_args)
        before = time.time()
        env = os.environ.copy()
        if offline:
            env["HF_HUB_OFFLINE"] = "1"
            env["TRANSFORMERS_OFFLINE"] = "1"
        proc = subprocess.run(cmd, cwd=self.repo, env=env, text=True, capture_output=True)
        elapsed = time.time() - before
        if proc.returncode:
            raise MingExecutionError(
                f"Ming inference failed (exit {proc.returncode}).\n"
                f"Command: {' '.join(cmd)}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )
        files = sorted(p for p in out.rglob("*.png") if p.is_file() and p.stat().st_mtime >= before - 1)
        if not files:
            raise MingExecutionError(
                f"Ming CLI returned success but produced no PNG files in {out}. "
                f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )
        return MingResult(task, out, files, cmd, elapsed, proc.stdout, proc.stderr)

    def generate(self, prompt: str, output_dir: str | Path, *, model: str = TEXT_MODEL,
                 width: int = 1024, height: int = 1024, steps: int = 12,
                 cfg: float = 1.0, seed: int = 42,
                 attention: str = "eager", offline: bool = False,
                 revision: str | None = None, device: str = "cuda:0",\n                 device_map: str = "balanced", num_gpus: int = 1,\n                 dtype: str = "bfloat16") -> MingResult:
        return self._run("text-to-image", model, output_dir, prompt=prompt, width=width,
                         height=height, steps=steps, cfg=cfg, seed=seed, attention=attention,
                         offline=offline, revision=revision, device=device,\n                         device_map=device_map, num_gpus=num_gpus, dtype=dtype)

    def decompose(self, input_image: str | Path, output_dir: str | Path, *,
                  prompt: str | Path | None = None, num_layers: int | None = None,
                  model: str = LAYER_MODEL, resolution: int = 512, steps: int = 12,
                  cfg: float = 2.0, attention: str = "eager",
                  offline: bool = False, revision: str | None = None,\n                  device: str = "cuda:0", device_map: str = "balanced",\n                  num_gpus: int = 1, dtype: str = "bfloat16") -> MingResult:
        if prompt is None and (num_layers is None or num_layers < 1):
            raise ValueError("provide a layer prompt or num_layers >= 1")
        if prompt is None: prompt = f"Decompose this image into {num_layers} layers."
        return self._run("layer-decompose", model, output_dir, prompt=prompt,
                         input_image=input_image, resolution=resolution, steps=steps,
                         cfg=cfg, attention=attention, offline=offline, revision=revision,\n                         device=device, device_map=device_map, num_gpus=num_gpus, dtype=dtype)
