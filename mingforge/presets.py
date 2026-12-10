"""Reusable visual direction presets; prompts are starting points, not guarantees."""
PRESETS = {
 "commercial": "Premium commercial campaign photography, precise product hierarchy, controlled reflections, clean negative space, polished art direction.",
 "architecture": "Architectural visualization with physically plausible materials, disciplined verticals, legible spatial hierarchy, believable daylight and context.",
 "fashion": "High-end fashion editorial, deliberate pose and silhouette, fabric texture fidelity, expressive but controlled lighting, magazine-grade composition.",
 "product": "Studio product hero image, accurate geometry and materials, crisp edge definition, intentional highlights, uncluttered background.",
 "cinematic": "Cinematic production design, motivated practical lighting, layered depth, atmospheric perspective, intentional lens character and filmic color separation.",
 "game-environment": "Game environment concept art, readable traversal routes, landmark hierarchy, modular asset logic, coherent scale cues and gameplay-safe composition.",
 "sports-action": "Sports action photography, decisive peak-action moment, readable athlete silhouette, realistic motion cues, venue context and editorial framing.",
 "documentary": "Observational documentary visual language, credible environments, natural light, restrained grading, factual visual storytelling and no fabricated evidence.",
 "editorial": "Editorial illustration and layout direction, strong visual hierarchy, deliberate typography zones, cohesive palette and print-aware composition.",
 "infographic": "Information-first visual design, exact labels, consistent icon grammar, accessible contrast, aligned grids and uncluttered data hierarchy.",
 "character": "Character concept sheet, consistent anatomy and costume construction, readable silhouette, separable parts and neutral reference views.",
 "automotive": "Automotive campaign photography, controlled specular highlights, accurate body proportions, premium location scouting and dynamic but plausible camera placement."
}

def get_preset(name: str) -> str:
    try:
        return PRESETS[name]
    except KeyError:
        raise ValueError(f"unknown preset {name!r}; choose from: {', '.join(sorted(PRESETS))}") from None
