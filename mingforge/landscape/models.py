"""Typed, serializable landscape planning models."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class LandscapeBrief:
    concept: str
    environment: str = "alpine_lake"
    season: str = "summer"
    time_of_day: str = "golden_hour"
    seed: int = 42
    width_m: float = 1200.0
    depth_m: float = 900.0
    tree_count: int = 72

    def validate(self) -> None:
        if not self.concept.strip():
            raise ValueError("concept must not be empty")
        if self.environment not in {"alpine_lake", "woodland_stream", "meadow_hills", "waterfall_valley", "wilderness_cabin"}:
            raise ValueError(f"unsupported environment: {self.environment}")
        if self.season not in {"spring", "summer", "autumn", "winter"}:
            raise ValueError(f"unsupported season: {self.season}")
        if self.time_of_day not in {"sunrise", "golden_hour", "overcast", "twilight"}:
            raise ValueError(f"unsupported time_of_day: {self.time_of_day}")
        if self.width_m <= 0 or self.depth_m <= 0 or self.tree_count < 0:
            raise ValueError("dimensions must be positive and tree_count non-negative")


@dataclass
class ScenePlan:
    schema_version: str
    concept: str
    environment: str
    season: str
    time_of_day: str
    seed: int
    bounds_m: dict[str, float]
    camera: dict[str, Any]
    composition: dict[str, Any]
    vegetation: list[dict[str, Any]] = field(default_factory=list)
    lighting: dict[str, Any] = field(default_factory=dict)
    art_direction: dict[str, Any] = field(default_factory=dict)
    asset_validation: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
