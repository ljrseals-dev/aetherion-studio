"""Bounded deterministic search over renderer parameters.

The optimizer searches pipeline controls, not Ming's neural-network weights.
"""
from __future__ import annotations
from dataclasses import asdict
import itertools, json, random
from .schemas import PipelineWeights
from .renderer import render
from .metrics import image_metrics

def objective(image):
    m=image_metrics(image)
    # Transparent synthetic objective for smoke testing; real evaluation should use
    # human preference and task-specific references, not maximize this blindly.
    return 0.42*m["contrast"] + 0.38*m["edge_activity"] + 0.20*m["mean_saturation"]

def search(spec, trials=24, seed=11):
    if trials < 1 or trials > 10000: raise ValueError("trials must be 1..10000")
    rng=random.Random(seed)
    best=None; history=[]
    for i in range(trials):
        w=PipelineWeights(
            parallax=rng.uniform(.2,.9), depth_separation=rng.uniform(.35,1),
            edge_preservation=rng.uniform(.35,1), lighting=rng.uniform(.15,.95),
            grain=rng.uniform(0,.18), detail=rng.uniform(.3,1))
        score=objective(render(spec,w,(384,384)))
        row={"trial":i,"score":score,"weights":asdict(w)}
        history.append(row)
        if best is None or score>best["score"]: best=row
    return {"best":best,"history":history,"objective":"synthetic contrast/edge/saturation proxy",
            "warning":"Not a benchmark, not a human preference model, and not Ming model-weight training."}
