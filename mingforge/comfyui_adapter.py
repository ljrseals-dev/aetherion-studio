"""ComfyUI HTTP API adapter for explicitly supplied API-format workflows.

Queues an existing workflow; it does not construct graphs, install custom nodes,
download weights, or claim compatibility for any particular GGUF artifact.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import json
import time
import uuid


class ComfyUIError(RuntimeError):
    pass


@dataclass(frozen=True)
class ComfyUIResult:
    prompt_id: str
    output_files: tuple[Path, ...]
    elapsed_seconds: float
    history: dict[str, Any]


Transport = Callable[[str, str, bytes | None, dict[str, str], float], tuple[int, bytes]]


def _urllib_transport(method: str, url: str, body: bytes | None,
                      headers: dict[str, str], timeout: float) -> tuple[int, bytes]:
    request = Request(url, data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.status, response.read()
    except HTTPError as exc:
        return exc.code, exc.read()
    except URLError as exc:
        raise ComfyUIError(f"ComfyUI connection failed: {exc.reason}") from exc


class ComfyUIAPI:
    """Queue and collect an existing ComfyUI API-format workflow.

    Inject transport for tests; a live ComfyUI server is not required by unit tests.
    """
    def __init__(self, base_url: str = "http://127.0.0.1:8188", *,
                 timeout: float = 30.0, poll_interval: float = 1.0,
                 transport: Transport = _urllib_transport):
        if timeout <= 0 or poll_interval <= 0:
            raise ValueError("timeout and poll_interval must be positive")
        self.base_url = base_url.rstrip("/")
        if not self.base_url.startswith(("http://", "https://")):
            raise ValueError("base_url must use http or https")
        self.timeout = timeout
        self.poll_interval = poll_interval
        self.transport = transport

    def _request(self, method: str, path: str, *,
                 query: dict[str, str] | None = None,
                 payload: dict[str, Any] | None = None) -> bytes:
        url = self.base_url + path
        if query:
            url += "?" + urlencode(query)
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        status, response = self.transport(method, url, body, headers, self.timeout)
        if not 200 <= status < 300:
            detail = response.decode("utf-8", errors="replace")[:2000]
            raise ComfyUIError(f"ComfyUI {method} {path} returned HTTP {status}: {detail}")
        return response

    @staticmethod
    def load_workflow(path: str | Path) -> dict[str, Any]:
        workflow_path = Path(path).expanduser()
        try:
            workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"cannot read API workflow JSON: {workflow_path}") from exc
        if not isinstance(workflow, dict) or not workflow:
            raise ValueError("workflow must be a non-empty API-format object")
        if not all(isinstance(key, str) and isinstance(node, dict)
                   for key, node in workflow.items()):
            raise ValueError("workflow must map node IDs to node objects")
        return workflow

    def submit(self, workflow: dict[str, Any], *, client_id: str | None = None) -> str:
        if not isinstance(workflow, dict) or not workflow:
            raise ValueError("workflow must be a non-empty API-format object")
        payload = {"prompt": workflow, "client_id": client_id or str(uuid.uuid4())}
        response = self._request("POST", "/prompt", payload=payload)
        try:
            data = json.loads(response)
        except json.JSONDecodeError as exc:
            raise ComfyUIError("ComfyUI returned invalid JSON for prompt submission") from exc
        prompt_id = data.get("prompt_id") if isinstance(data, dict) else None
        if not isinstance(prompt_id, str) or not prompt_id:
            raise ComfyUIError(f"ComfyUI response did not contain prompt_id: {data!r}")
        if data.get("node_errors"):
            raise ComfyUIError(f"ComfyUI rejected workflow nodes: {data['node_errors']!r}")
        return prompt_id

    def wait(self, prompt_id: str, *, deadline_seconds: float = 3600.0) -> dict[str, Any]:
        if not prompt_id:
            raise ValueError("prompt_id is required")
        if deadline_seconds <= 0:
            raise ValueError("deadline_seconds must be positive")
        deadline = time.monotonic() + deadline_seconds
        while time.monotonic() < deadline:
            response = self._request("GET", f"/history/{prompt_id}")
            try:
                data = json.loads(response)
            except json.JSONDecodeError as exc:
                raise ComfyUIError("ComfyUI returned invalid history JSON") from exc
            entry = data.get(prompt_id) if isinstance(data, dict) else None
            if isinstance(entry, dict):
                status = entry.get("status", {})
                status_str = status.get("status_str") if isinstance(status, dict) else None
                if status_str == "error":
                    raise ComfyUIError(f"ComfyUI workflow {prompt_id} failed: {status!r}")
                outputs = entry.get("outputs")
                if status_str in {"success", "completed"}:
                    return entry
                if isinstance(outputs, dict) and outputs:
                    return entry
            time.sleep(self.poll_interval)
        raise TimeoutError(f"ComfyUI workflow {prompt_id} did not finish before deadline")

    def download_outputs(self, history: dict[str, Any], output_dir: str | Path) -> tuple[Path, ...]:
        root = Path(output_dir).expanduser().resolve()
        root.mkdir(parents=True, exist_ok=True)
        saved: list[Path] = []
        outputs = history.get("outputs", {})
        if not isinstance(outputs, dict):
            raise ComfyUIError("ComfyUI history outputs are malformed")
        for node_id, node_output in outputs.items():
            if not isinstance(node_output, dict):
                continue
            for image in node_output.get("images", []):
                if not isinstance(image, dict):
                    continue
                filename = image.get("filename")
                if not isinstance(filename, str) or not filename:
                    continue
                query = {"filename": filename, "subfolder": str(image.get("subfolder", "")),
                         "type": str(image.get("type", "output"))}
                content = self._request("GET", "/view", query=query)
                safe_name = Path(filename).name
                if not safe_name or safe_name in {".", ".."}:
                    raise ComfyUIError(f"unsafe output filename from ComfyUI: {filename!r}")
                destination = root / f"{node_id}_{safe_name}"
                destination.write_bytes(content)
                saved.append(destination)
        if not saved:
            raise ComfyUIError("ComfyUI completed without returning downloadable image outputs")
        return tuple(saved)

    def run(self, workflow: dict[str, Any], output_dir: str | Path, *,
            deadline_seconds: float = 3600.0,
            client_id: str | None = None) -> ComfyUIResult:
        started = time.monotonic()
        prompt_id = self.submit(workflow, client_id=client_id)
        history = self.wait(prompt_id, deadline_seconds=deadline_seconds)
        files = self.download_outputs(history, output_dir)
        return ComfyUIResult(prompt_id, files, time.monotonic() - started, history)
