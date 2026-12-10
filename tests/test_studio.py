import json
import pytest
from mingforge.llama_wrapper import LlamaConfig, build_user_prompt, PLAN_SCHEMA
from mingforge.studio import init_project, save_brief, save_plan

def test_loopback_default_and_remote_block():
    LlamaConfig().validate()
    with pytest.raises(ValueError):
        LlamaConfig(base_url="https://example.com/v1").validate()

def test_prompt_includes_brief_and_structured_fields():
    prompt = build_user_prompt("A red bicycle in a rain-soaked Tokyo alley")
    assert "red bicycle" in prompt
    assert "layers" in prompt
    assert "untrusted creative content" in prompt

def test_schema_required_fields_are_complete():
    assert "camera" in PLAN_SCHEMA["required"]
    assert "quality_checks" in PLAN_SCHEMA["required"]

def test_project_manifest_and_hash_provenance(tmp_path):
    root = tmp_path / "project"
    init_project(root, "Skyline Campaign")
    brief = save_brief(root, "Architectural pavilion at blue hour")
    plan = {
        "project_title": "Skyline Campaign", "intent": "campaign", "style": "cinematic",
        "aspect_ratio": "16:9", "scenes": [], "assets": [], "layers": [],
        "camera": {}, "lighting": {}, "palette": [], "typography": {},
        "negative_prompt": "", "quality_checks": [], "assumptions": []
    }
    target = save_plan(root, plan, brief)
    manifest = json.loads((root / "project.json").read_text())
    assert target.is_file()
    assert manifest["runs"][0]["status"] == "planned-not-rendered"
    assert len(manifest["runs"][0]["brief_sha256"]) == 64
    assert len(manifest["runs"][0]["plan_sha256"]) == 64

def test_duplicate_project_init_refuses_overwrite(tmp_path):
    init_project(tmp_path, "one")
    with pytest.raises(FileExistsError):
        init_project(tmp_path, "two")

def test_checked_in_llama_config_loads():
    from pathlib import Path
    config = LlamaConfig.from_file(Path("configs/llama32-1b-local.json"))
    assert config.base_url == "http://127.0.0.1:8080/v1"
    assert config.require_loopback is True
