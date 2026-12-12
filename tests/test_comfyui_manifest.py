import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from mingforge.comfyui_manifest import (
    build_comfyui_run_manifest,
    serialize_run_manifest,
    sha256_file,
)


def _fixture(tmp_path):
    workflow = tmp_path / "workflow.json"
    workflow.write_text('{"1":{"class_type":"SaveImage","inputs":{}}}', encoding="utf-8")
    dit = tmp_path / "ming.gguf"
    dit.write_bytes(b"model weights")
    output = tmp_path / "image.png"
    output.write_bytes(b"generated image")
    result = SimpleNamespace(
        prompt_id="prompt-123",
        elapsed_seconds=12.5,
        output_files=(output,),
    )
    manifest = build_comfyui_run_manifest(
        result=result,
        workflow_path=workflow,
        model_components=[{"role": "dit", "path": str(dit)}],
        comfyui_version="0.3.26",
        custom_node_versions={"ComfyUI-GGUF": "1.1.0"},
        hardware={"cpu": "test-cpu", "ram_gb": 32, "gpu": "test-gpu", "vram_gb": 16},
        source_commit="abcdef1234567",
        run_id="local-run-0001",
    )
    return workflow, dit, output, manifest


def test_manifest_hashes_workflow_components_and_outputs(tmp_path):
    workflow, dit, output, manifest = _fixture(tmp_path)
    assert manifest["workflow"]["sha256"] == sha256_file(workflow)
    assert manifest["model_components"][0]["sha256"] == sha256_file(dit)
    assert manifest["outputs"][0]["sha256"] == sha256_file(output)
    assert manifest["execution"]["prompt_id"] == "prompt-123"
    assert manifest["execution"]["elapsed_wall_time_seconds"] == 12.5
    assert manifest["execution"]["timing_scope"] == "submit_poll_and_output_download"


def test_manifest_serializes_deterministically(tmp_path):
    _, _, _, manifest = _fixture(tmp_path)
    encoded = serialize_run_manifest(manifest)
    assert encoded.endswith("\n")
    assert json.loads(encoded)["manifest_version"] == 1
    assert serialize_run_manifest(manifest) == encoded


def test_missing_model_file_is_rejected(tmp_path):
    workflow = tmp_path / "workflow.json"
    workflow.write_text("{}", encoding="utf-8")
    result = SimpleNamespace(prompt_id="p", elapsed_seconds=1, output_files=())
    with pytest.raises(FileNotFoundError):
        build_comfyui_run_manifest(
            result=result, workflow_path=workflow,
            model_components=[{"role": "dit", "path": str(tmp_path / "missing.gguf")}],
            comfyui_version="0.3", custom_node_versions={},
            hardware={"cpu": "cpu"}, source_commit="abcdef1", run_id="run-00001",
        )


def test_rejects_unverified_digest_input_shape(tmp_path):
    workflow, dit, output, _ = _fixture(tmp_path)
    result = SimpleNamespace(prompt_id="p", elapsed_seconds=1, output_files=(output,))
    with pytest.raises(ValueError, match="exactly role and path"):
        build_comfyui_run_manifest(
            result=result, workflow_path=workflow,
            model_components=[{"role": "dit", "path": str(dit), "sha256": "0" * 64}],
            comfyui_version="0.3", custom_node_versions={},
            hardware={"cpu": "cpu"}, source_commit="abcdef1", run_id="run-00001",
        )


def test_rejects_invalid_commit_identity(tmp_path):
    workflow, dit, output, _ = _fixture(tmp_path)
    result = SimpleNamespace(prompt_id="p", elapsed_seconds=1, output_files=(output,))
    with pytest.raises(ValueError, match="Git commit"):
        build_comfyui_run_manifest(
            result=result, workflow_path=workflow,
            model_components=[{"role": "dit", "path": str(dit)}],
            comfyui_version="0.3", custom_node_versions={},
            hardware={"cpu": "cpu"}, source_commit="not-a-sha", run_id="run-00001",
        )
