import json

import pytest

from mingforge.model_catalog import load_registry, fetch_model


def test_registry_has_stable_ids_and_preserves_ming_models():
    models = load_registry()
    assert "ming-design" in models
    assert "ming-layer" in models
    assert models["ming-design"]["repo_id"] == "inclusionAI/Ming-Image-0.2-Design"
    assert models["ming-layer"]["repo_id"] == "inclusionAI/Ming-Image-0.2-Design-Layer"


def test_unknown_model_is_rejected_before_network_or_download():
    with pytest.raises(ValueError, match="Unknown model id"):
        fetch_model("not-registered")


def test_registry_rejects_duplicate_ids(tmp_path):
    path = tmp_path / "registry.json"
    path.write_text(json.dumps({"schema_version": 1, "models": [
        {"id": "same", "repo_id": "org/one"},
        {"id": "same", "repo_id": "org/two"},
    ]}))
    with pytest.raises(ValueError, match="Duplicate"):
        load_registry(path)
