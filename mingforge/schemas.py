"""Typed, serializable contracts for the image-design pipeline."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Any

@dataclass(frozen=True)
class DesignSpec:
    title: str
    subject: str
    environment: str
    palette: list[str]
    composition: str
    depth_layers: int = 6
    camera: str = "35mm editorial"
    lighting: str = "soft directional"
    style: str = "cinematic concept art"
    seed: int = 7

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "DesignSpec":
        allowed = {k: value[k] for k in cls.__dataclass_fields__ if k in value}
        spec = cls(**allowed)
        if not spec.subject.strip() or not 1 <= spec.depth_layers <= 12:
            raise ValueError("subject must be non-empty and depth_layers must be 1..12")
        return spec

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

@dataclass(frozen=True)
class PipelineWeights:
    parallax: float = 0.62
    depth_separation: float = 0.78
    edge_preservation: float = 0.84
    lighting: float = 0.55
    grain: float = 0.08
    detail: float = 0.72

    def validate(self) -> None:
        for name, value in asdict(self).items():
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be within [0, 1]")

    def to_dict(self) -> dict[str, float]:
        return asdict(self)
