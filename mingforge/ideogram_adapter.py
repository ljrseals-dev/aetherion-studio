"""Adapter for the official Ideogram 4.6 Dev inference repository.

The upstream implementation is invoked as a subprocess; Aetherion does not
vendor model code or silently execute code from downloaded weight repositories.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os
import subprocess
import sys
import time

from .model_catalog import DEFAULT_CACHE


WEIGHT_REPOS = {
    "bf16": "ideogram-ai/Ideogram-4.6-dev",
    "fp8": "ideogram-ai/Ideogram-4.6-dev-fp8",
    "nf4": "ideogram-ai/Ideogram-4.6-dev-nf4",
}


class IdeogramExecutionError(RuntimeError):
    pass


@dataclass
class IdeogramResult:
    output: Path
    command: list[str]
    elapsed_seconds: float
    stdout: str
    stderr: str


class IdeogramCLI:
    """Invoke ideogram-oss/ideogram4.6/run_inference.py from a trusted checkout."""

    def __init__(self, repo: str | Path, python: str = sys.executable):
        self.repo = Path(repo).expanduser().resolve()
        self.python = python
        if not (self.repo / "run_inference.py").is_file():
            raise FileNotFoundError(
                "Ideogram inference checkout not found: expected run_inference.py in "
                "the path supplied by --ideogram-repo."
            )

    def generate(
        self,
        prompt: str,
        output: str | Path,
        *,
        width: int = 1024,
        height: int = 1024,
        seed: int = 0,
        precision: str = "bf16",
        reference_images: list[str | Path] | None = None,
        device: str | None = None,
        magic_prompt: bool = False,
        offline: bool = False,
        accept_license: bool = False,
    ) -> IdeogramResult:
        if not accept_license:
            raise PermissionError(
                "Ideogram 4.6 Dev weights require explicit license acknowledgment. "
                "Review the model agreement and pass --accept-license."
            )
        if precision not in WEIGHT_REPOS:
            raise ValueError(f"Unsupported Ideogram precision: {precision}")
        if not prompt.strip():
            raise ValueError("prompt must not be empty")
        refs = [Path(item).expanduser().resolve() for item in (reference_images or [])]
        for image in refs:
            if not image.is_file():
                raise FileNotFoundError(f"Reference image does not exist: {image}")
        if not refs:
            if width < 256 or height < 256 or width % 16 or height % 16:
                raise ValueError("Ideogram text-to-image dimensions must be >=256 and multiples of 16")
            if width * height > 4096 * 4096 or max(width / height, height / width) > 6:
                raise ValueError("Requested dimensions exceed Ideogram's documented pixel/aspect limits")

        destination = Path(output).expanduser().resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            raise FileExistsError(f"Refusing to overwrite existing output: {destination}")

        command = [
            self.python, str(self.repo / "run_inference.py"),
            "--prompt", prompt,
            "--output", str(destination),
            "--seed", str(seed),
            "--weights-repo", WEIGHT_REPOS[precision],
        ]
        if refs:
            for image in refs:
                command.extend(["--reference-image", str(image)])
        else:
            command.extend(["--width", str(width), "--height", str(height)])
        if device:
            command.extend(["--device", device])
        if not magic_prompt:
            command.append("--no-magic-prompt")

        env = os.environ.copy()
        # Share the exact cache root used by `mingforge models fetch`.
        env["HF_HUB_CACHE"] = str(DEFAULT_CACHE)
        if offline:
            env["HF_HUB_OFFLINE"] = "1"
            env["TRANSFORMERS_OFFLINE"] = "1"
        started = time.monotonic()
        proc = subprocess.run(
            command, cwd=self.repo, env=env, text=True, capture_output=True, check=False
        )
        elapsed = time.monotonic() - started
        if proc.returncode:
            raise IdeogramExecutionError(
                f"Ideogram inference failed (exit {proc.returncode}).\\n"
                f"STDOUT:\\n{proc.stdout}\\nSTDERR:\\n{proc.stderr}"
            )
        if not destination.is_file() or destination.stat().st_size == 0:
            raise IdeogramExecutionError(
                "Ideogram CLI returned success but did not create the requested output file."
            )
        return IdeogramResult(destination, command, elapsed, proc.stdout, proc.stderr)
