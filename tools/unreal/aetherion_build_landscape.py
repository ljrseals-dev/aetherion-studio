"""Unreal Editor Python adapter for Aetherion landscape plans.

Run inside Unreal Editor after TreeGen assets have been imported:
    py "path/to/aetherion_build_landscape.py" "path/to/scene_plan.json"

This first adapter places validated TreeGen static meshes only. It never deletes
actors or assets, never imports/replaces source meshes, and logs missing assets.
"""
import json
import os

import unreal


DEST_ROOT = "/Game/TreeGen"
ACTOR_TAG_PREFIX = "AetherionLandscape:"


def log(message):
    unreal.log("[Aetherion] " + str(message))


def load_plan(path):
    with open(path, "r", encoding="utf-8") as handle:
        plan = json.load(handle)
    if plan.get("schema_version") != "aetherion-landscape-1":
        raise ValueError("Unsupported or missing Aetherion landscape schema_version")
    if not isinstance(plan.get("vegetation"), list):
        raise ValueError("Plan vegetation must be a list")
    return plan


def main():
    args = unreal.SystemLibrary.get_command_line().split()
    plan_path = None
    for arg in args:
        candidate = arg.strip('"')
        if candidate.endswith(".json") and os.path.isfile(candidate):
            plan_path = candidate
            break
    if plan_path is None:
        raise RuntimeError("Pass the scene_plan.json path in the Unreal Python command line")
    plan = load_plan(plan_path)
    bounds = plan["bounds_m"]
    width_cm = float(bounds["width"]) * 100.0
    depth_cm = float(bounds["depth"]) * 100.0
    subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    spawned = 0
    skipped = 0
    for item in plan["vegetation"]:
        asset_name = item.get("asset")
        if not asset_name:
            skipped += 1
            continue
        asset_path = "%s/%s/SM_%s" % (DEST_ROOT, asset_name, asset_name)
        mesh = unreal.EditorAssetLibrary.load_asset(asset_path)
        if mesh is None:
            log("missing imported mesh: " + asset_path)
            skipped += 1
            continue
        normalized = item["position_normalized"]
        location = unreal.Vector(
            (float(normalized["x"]) - 0.5) * width_cm,
            (float(normalized["y"]) - 0.5) * depth_cm,
            0.0,
        )
        rotation = unreal.Rotator(0.0, float(item.get("yaw_degrees", 0.0)), 0.0)
        actor = subsystem.spawn_actor_from_object(mesh, location, rotation)
        if actor is None:
            skipped += 1
            continue
        actor.set_actor_label("Aetherion_" + item["id"])
        scale = float(item.get("scale", 1.0))
        actor.set_actor_scale3d(unreal.Vector(scale, scale, scale))
        actor_tags = list(actor.tags)
        actor_tags.append(unreal.Name(ACTOR_TAG_PREFIX + str(plan["seed"])))
        actor.set_editor_property("tags", actor_tags)
        spawned += 1
    log("seed=%s spawned=%d skipped=%d" % (plan["seed"], spawned, skipped))
    log("Terrain, water, rocks, sky and final lighting remain separate build stages.")


if __name__ == "__main__":
    main()
