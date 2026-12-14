"""Command-line entry point for deterministic Aetherion landscape plans."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .models import LandscapeBrief
from .planner import plan_landscape
from .treegen import discover_treegen_assets


def main() -> None:
    parser = argparse.ArgumentParser(prog="aetherion-landscape")
    sub = parser.add_subparsers(dest="command", required=True)
    plan = sub.add_parser("plan", help="Create a deterministic landscape scene plan")
    plan.add_argument("--concept", required=True)
    plan.add_argument("--environment", default="alpine_lake")
    plan.add_argument("--season", default="summer")
    plan.add_argument("--time-of-day", default="golden_hour")
    plan.add_argument("--seed", type=int, default=42)
    plan.add_argument("--width-m", type=float, default=1200)
    plan.add_argument("--depth-m", type=float, default=900)
    plan.add_argument("--tree-count", type=int, default=72)
    plan.add_argument("--treegen-assets")
    plan.add_argument("--out", required=True)
    audit = sub.add_parser("validate-treegen", help="Read-only validation of extracted TreeGen asset folders")
    audit.add_argument("--assets", required=True)
    audit.add_argument("--out")
    args = parser.parse_args()

    if args.command == "validate-treegen":
        result = discover_treegen_assets(args.assets)
    else:
        validation = discover_treegen_assets(args.treegen_assets) if args.treegen_assets else None
        brief = LandscapeBrief(
            concept=args.concept, environment=args.environment, season=args.season,
            time_of_day=args.time_of_day, seed=args.seed, width_m=args.width_m,
            depth_m=args.depth_m, tree_count=args.tree_count,
        )
        result = plan_landscape(brief, validation).to_dict()
    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "status": "planned" if args.command == "plan" else "validated",
                      "tree_count": len(result.get("vegetation", [])),
                      "asset_count": result.get("discovered")}, indent=2))


if __name__ == "__main__":
    main()
