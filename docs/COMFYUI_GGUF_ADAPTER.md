# ComfyUI API adapter (GGUF workflow hand-off)

Aetherion's `mingforge.comfyui_adapter.ComfyUIAPI` queues and collects an existing ComfyUI **API-format** workflow through the standard HTTP API.

## Scope

The adapter posts an API-format workflow to `POST /prompt`, polls `GET /history/{prompt_id}`, and downloads image outputs through `GET /view`. It returns the prompt ID, downloaded paths, elapsed wall time and history metadata. HTTP transport is injectable for deterministic tests.

It does not construct node graphs, convert UI-format workflow JSON, install ComfyUI or custom nodes, download model weights, or assert that a particular community GGUF artifact is compatible.

## Ming GGUF workflow requirements

For `ming-design-02-gguf`, supply a workflow already validated against the installed ComfyUI and ComfyUI-GGUF versions. The graph must identify the exact DiT/GGUF file, text encoder, VAE, loader/node classes, custom-node versions and generation settings. A successful queue response is not proof of inference; only returned outputs establish workflow completion. Record component hashes and workflow SHA-256 in the evidence bundle.

Example:

```python
from mingforge.comfyui_adapter import ComfyUIAPI

api = ComfyUIAPI("http://127.0.0.1:8188")
workflow = api.load_workflow("workflows/ming_gguf_api.json")
result = api.run(workflow, "artifacts/comfyui-ming")
print(result.prompt_id, result.output_files, result.elapsed_seconds)
```

Do not expose an unauthenticated ComfyUI port to the public internet. Use a trusted local interface or properly authenticated private endpoint.

## Validation status

Unit tests use a mocked transport. They validate request formatting, polling, error handling and output retrieval. They do not start ComfyUI, load GGUF weights, run Ming inference, or measure hardware performance. Those live checks remain required before creating a `benchmarked` evidence record.
