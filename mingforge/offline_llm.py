"""Deterministic offline *simulation* of an LLM design-planning response.

This module does not load model weights or claim to be a real language model.
It is a reproducible stand-in for testing the prompt -> JSON IR -> renderer path.
"""
from __future__ import annotations
import json, re
from .schemas import DesignSpec

class SimulatedOfflineLLM:
    def __init__(self, model_label: str = "ParallaxForge-Sim-3B (SIMULATED)"):
        self.model_label = model_label

    def generate_design(self, prompt: str, seed: int = 7) -> tuple[DesignSpec, dict]:
        p = prompt.strip()
        if not p:
            raise ValueError("prompt cannot be empty")
        low = p.lower()
        subject = " ".join(p.split()[:8]).strip(" .,!?:;")
        if "robot" in low: palette = ["#182A3A", "#41C7C2", "#F0A45B", "#D8E6E8"]
        elif "forest" in low: palette = ["#102C25", "#47765A", "#B5A06B", "#DCE0C8"]
        elif "city" in low: palette = ["#17243D", "#557A9D", "#F2A65A", "#DDE5EA"]
        else: palette = ["#18263A", "#527B8D", "#E1A66A", "#E7E1D2"]
        data = {
            "title": "Offline Concept Study",
            "subject": subject,
            "environment": "layered atmospheric environment",
            "palette": palette,
            "composition": "single focal subject, strong silhouette, foreground framing",
            "depth_layers": 6,
            "camera": "35mm editorial",
            "lighting": "soft directional rim light",
            "style": "cinematic concept art",
            "seed": int(seed),
        }
        raw = json.dumps(data, indent=2)
        return DesignSpec.from_dict(data), {
            "provider": "simulated-offline-llm",
            "model_label": self.model_label,
            "prompt": p,
            "structured_output": raw,
            "warning": "SIMULATION ONLY: no neural model inference or downloaded weights were used."
        }
