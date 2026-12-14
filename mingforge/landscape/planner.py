"""Seeded composition planner; does not invoke neural inference or Unreal Engine."""
from __future__ import annotations

import random
from typing import Any

from .models import LandscapeBrief, ScenePlan


SPECIES = {
    "alpine_lake": ["Scots_Pine", "Norway_Spruce", "Blue_Spruce", "Silver_Birch"],
    "woodland_stream": ["English_Oak", "European_Beech", "Silver_Birch", "Scots_Pine"],
    "meadow_hills": ["English_Oak", "Quaking_Aspen", "Cherry_Bloom"],
    "waterfall_valley": ["Douglas_Fir", "Coast_Redwood", "Norway_Spruce", "Silver_Birch"],
    "wilderness_cabin": ["Scots_Pine", "English_Oak", "European_Beech", "Blue_Spruce"],
}

LIGHTING = {
    "sunrise": {"sun_elevation_degrees": 8, "temperature": "warm-pink"},
    "golden_hour": {"sun_elevation_degrees": 18, "temperature": "warm-amber"},
    "overcast": {"sun_elevation_degrees": 55, "temperature": "cool-neutral", "contrast": "low"},
    "twilight": {"sun_elevation_degrees": -4, "temperature": "violet-blue"},
}


def _asset_lookup(validation: dict[str, Any] | None) -> dict[str, str]:
    found: dict[str, str] = {}
    if validation:
        for item in validation.get("assets", []):
            if item.get("valid"):
                found[item["asset"].casefold()] = item["asset"]
    return found


def plan_landscape(brief: LandscapeBrief, asset_validation: dict[str, Any] | None = None) -> ScenePlan:
    brief.validate()
    rng = random.Random(brief.seed)
    candidates = SPECIES[brief.environment]
    lookup = _asset_lookup(asset_validation)
    placements = []
    # Framing trees anchor the foreground; an open central corridor protects focal-point visibility.
    for index in range(brief.tree_count):
        side = "left" if index % 2 == 0 else "right"
        if index < max(2, brief.tree_count // 5):
            x = rng.uniform(0.03, 0.20) if side == "left" else rng.uniform(0.80, 0.97)
            y = rng.uniform(0.72, 0.98)
            zone = "foreground_frame"
        else:
            x = rng.choice([rng.uniform(0.08, 0.34), rng.uniform(0.66, 0.92)])
            y = rng.uniform(0.34, 0.78)
            zone = "midground_woodland"
        species = rng.choice(candidates)
        placements.append({
            "id": f"tree-{index:04d}",
            "species": species,
            "asset": lookup.get(species.casefold()),
            "zone": zone,
            "position_normalized": {"x": round(x, 6), "y": round(y, 6)},
            "yaw_degrees": round(rng.uniform(0, 360), 3),
            "scale": round(rng.uniform(0.88, 1.14), 3),
        })
    missing = sorted({p["species"] for p in placements if p["asset"] is None})
    warnings = []
    if missing:
        warnings.append("No validated TreeGen asset match for: " + ", ".join(missing))
    if asset_validation is None:
        warnings.append("TreeGen asset validation was not supplied; vegetation placements are species requests, not verified imports.")
    camera = {
        "projection": "perspective",
        "position_normalized": {"x": 0.5, "y": 1.12, "z": 0.34},
        "look_at_normalized": {"x": 0.5, "y": 0.48, "z": 0.10},
        "focal_length_mm": 35,
    }
    composition = {
        "foreground": ["framing trees", "rocks", "wildflowers"],
        "midground": ["open water or meadow", "selective tree clusters"],
        "background": ["layered mountain silhouettes", "atmospheric haze"],
        "focal_corridor": {"x_min": 0.35, "x_max": 0.65},
        "negative_space": "preserve central sky and water visibility",
    }
    return ScenePlan(
        schema_version="aetherion-landscape-1",
        concept=brief.concept,
        environment=brief.environment,
        season=brief.season,
        time_of_day=brief.time_of_day,
        seed=brief.seed,
        bounds_m={"width": brief.width_m, "depth": brief.depth_m},
        camera=camera,
        composition=composition,
        vegetation=placements,
        lighting=LIGHTING[brief.time_of_day],
        art_direction={
            "medium": "expressive oil painting",
            "influence": "traditional wet-on-wet landscape painting",
            "sky": "softly blended",
            "mountains": "textured palette-knife ridges",
            "water": "naturalistic reflections",
            "foliage": "layered, varied silhouettes",
            "color_harmony": "rich but restrained",
            "mood": "peaceful and inviting",
        },
        asset_validation=asset_validation or {"status": "not_run"},
        warnings=warnings,
    )
