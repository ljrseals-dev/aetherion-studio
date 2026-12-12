import json
import pytest
from mingforge.comfyui_adapter import ComfyUIAPI, ComfyUIError


class FakeTransport:
    def __init__(self):
        self.calls = []
        self.history_calls = 0

    def __call__(self, method, url, body, headers, timeout):
        self.calls.append((method, url, body, headers, timeout))
        if method == "POST" and url.endswith("/prompt"):
            return 200, b'{"prompt_id":"prompt-123"}'
        if method == "GET" and "/history/" in url:
            self.history_calls += 1
            return 200, json.dumps({"prompt-123": {
                "status": {"status_str": "success"},
                "outputs": {"9": {"images": [{
                    "filename": "generated.png", "subfolder": "test", "type": "output"
                }]}}
            }}).encode()
        if method == "GET" and "/view?" in url:
            return 200, b"png-bytes"
        return 404, b"not found"


def test_submit_posts_api_workflow_and_returns_prompt_id():
    transport = FakeTransport()
    api = ComfyUIAPI(transport=transport)
    prompt_id = api.submit({"1": {"class_type": "SaveImage", "inputs": {}}})
    assert prompt_id == "prompt-123"
    method, url, body, headers, _ = transport.calls[0]
    assert method == "POST" and url.endswith("/prompt")
    assert json.loads(body)["prompt"]["1"]["class_type"] == "SaveImage"
    assert headers["Content-Type"] == "application/json"


def test_run_waits_and_downloads_output(tmp_path):
    transport = FakeTransport()
    api = ComfyUIAPI(transport=transport, poll_interval=0.001)
    result = api.run({"1": {"class_type": "SaveImage", "inputs": {}}}, tmp_path)
    assert result.prompt_id == "prompt-123"
    assert len(result.output_files) == 1
    assert result.output_files[0].name == "9_generated.png"
    assert result.output_files[0].read_bytes() == b"png-bytes"
    assert transport.history_calls == 1


def test_http_error_is_reported():
    api = ComfyUIAPI(transport=lambda *_: (503, b"maintenance"))
    with pytest.raises(ComfyUIError, match="HTTP 503"):
        api.submit({"1": {"class_type": "SaveImage", "inputs": {}}})


def test_missing_prompt_id_is_rejected():
    api = ComfyUIAPI(transport=lambda *_: (200, b'{"queued":true}'))
    with pytest.raises(ComfyUIError, match="prompt_id"):
        api.submit({"1": {"class_type": "SaveImage", "inputs": {}}})


def test_empty_workflow_is_rejected():
    api = ComfyUIAPI(transport=FakeTransport())
    with pytest.raises(ValueError, match="non-empty"):
        api.submit({})


def test_invalid_base_url_is_rejected():
    with pytest.raises(ValueError, match="http or https"):
        ComfyUIAPI("file:///tmp/comfyui")


def test_completed_workflow_without_images_is_rejected(tmp_path):
    class NoImages(FakeTransport):
        def __call__(self, method, url, body, headers, timeout):
            if method == "GET" and "/history/" in url:
                return 200, b'{"prompt-123":{"status":{"status_str":"success"},"outputs":{}}}'
            return super().__call__(method, url, body, headers, timeout)
    api = ComfyUIAPI(transport=NoImages(), poll_interval=0.001)
    with pytest.raises(ComfyUIError, match="without returning"):
        api.run({"1": {"class_type": "SaveImage", "inputs": {}}}, tmp_path)
