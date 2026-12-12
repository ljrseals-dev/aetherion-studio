import json
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from mingforge import weights_ui


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setattr(weights_ui, "list_models", lambda: [
        {"id": "ming-design", "repo_id": "inclusionAI/Ming-Image-0.2-Design"}
    ])
    monkeypatch.setattr(weights_ui, "list_download_jobs", lambda: [])
    httpd = weights_ui.ThreadingHTTPServer(("127.0.0.1", 0), weights_ui.WeightsHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield "http://127.0.0.1:" + str(httpd.server_address[1])
    httpd.shutdown()
    httpd.server_close()
    thread.join(timeout=2)


def request(base, path, *, method="GET", body=None, headers=None):
    data = None if body is None else json.dumps(body).encode()
    req = Request(base + path, data=data, method=method, headers=headers or {})
    return urlopen(req, timeout=3)


def test_root_serves_weights_manager(server):
    with request(server, "/") as response:
        assert response.status == 200
        assert "Aetherion Weights Manager" in response.read().decode()


def test_catalog_api_returns_curated_entries(server):
    with request(server, "/api/models") as response:
        assert json.loads(response.read())["models"][0]["id"] == "ming-design"


def test_fetch_api_starts_registered_id(server, monkeypatch):
    captured = {}
    def fake_start(model_id, **kwargs):
        captured.update(model_id=model_id, **kwargs)
        return {"job_id": "a" * 32, "state": "running"}
    monkeypatch.setattr(weights_ui, "start_download", fake_start)
    with request(server, "/api/fetch", method="POST",
                 body={"model_id": "ming-design", "include": ["*.safetensors"]},
                 headers={"Content-Type": "application/json"}) as response:
        payload = json.loads(response.read())
        assert response.status == 202
        assert payload["job"]["state"] == "running"
    assert captured["model_id"] == "ming-design"
    assert captured["allow_patterns"] == ["*.safetensors"]


def test_fetch_api_rejects_unknown_id(server, monkeypatch):
    monkeypatch.setattr(weights_ui, "start_download", lambda *a, **k: pytest.fail("must not start"))
    with pytest.raises(HTTPError) as exc:
        request(server, "/api/fetch", method="POST", body={"model_id": "attacker/arbitrary"},
                headers={"Content-Type": "application/json"})
    assert exc.value.code == 400


def test_post_rejects_cross_origin_request(server):
    with pytest.raises(HTTPError) as exc:
        request(server, "/api/fetch", method="POST", body={"model_id": "ming-design"},
                headers={"Content-Type": "application/json", "Origin": "http://evil.example"})
    assert exc.value.code == 403


def test_job_action_route_is_restricted(server, monkeypatch):
    monkeypatch.setattr(weights_ui, "control_download", lambda job_id, action: {
        "job_id": job_id, "state": action
    })
    with request(server, "/api/jobs/" + ("b" * 32) + "/pause", method="POST", body={},
                 headers={"Content-Type": "application/json"}) as response:
        assert json.loads(response.read())["job"]["state"] == "pause"
    with pytest.raises(HTTPError) as exc:
        request(server, "/api/jobs/../../etc/passwd/pause", method="POST", body={},
                headers={"Content-Type": "application/json"})
    assert exc.value.code == 404


def test_server_refuses_non_loopback_binding():
    with pytest.raises(ValueError, match="loopback only"):
        weights_ui.serve("0.0.0.0", 8765)
