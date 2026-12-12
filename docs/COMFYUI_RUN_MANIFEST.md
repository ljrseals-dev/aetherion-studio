# ComfyUI run manifests

`mingforge.comfyui_manifest` creates a portable JSON manifest after a successful
ComfyUI adapter run. It computes SHA-256 digests directly from the workflow,
each supplied model component, and each returned output file.

## Example

```python
from mingforge.comfyui_adapter import ComfyUIAPI
from mingforge.comfyui_manifest import build_comfyui_run_manifest, serialize_run_manifest

workflow_path = "workflows/ming_gguf_api.json"
workflow = ComfyUIAPI.load_workflow(workflow_path)
result = ComfyUIAPI().run(workflow, "artifacts/ming-output")

manifest = build_comfyui_run_manifest(
    result=result,
    workflow_path=workflow_path,
    model_components=[
        {"role": "dit", "path": "/models/ming-design.gguf"},
        {"role": "text_encoder", "path": "/models/text-encoder.safetensors"},
        {"role": "vae", "path": "/models/vae.safetensors"},
    ],
    comfyui_version="VERSION_FROM_YOUR_INSTALL",
    custom_node_versions={"ComfyUI-GGUF": "VERSION_FROM_YOUR_INSTALL"},
    hardware={
        "cpu": "EXACT_CPU_MODEL",
        "ram_gb": 0,
        "gpu": "EXACT_GPU_MODEL",
        "vram_gb": 0,
    },
    source_commit="YOUR_AETHERION_SOURCE_COMMIT",
    run_id="OWNER_ASSIGNED_RUN_ID",
)
with open("artifacts/ming-run-manifest.json", "w", encoding="utf-8") as stream:
    stream.write(serialize_run_manifest(manifest))
```

Replace every example placeholder with values read from the actual installation.
The manifest builder rejects missing files and invalid commit IDs; it does not
fill hardware or runtime fields from guesses. Model component hashes are computed
from the exact files at manifest creation time.

## Measurement boundaries

The recorded elapsed duration is explicitly scoped to adapter submission,
history polling, and output download. It is **not** pure model inference latency.
The manifest does not infer image-quality scores, prompt adherence, GPU utilization,
or throughput. Add such metrics only from separately instrumented, reproducible
measurements with documented methodology.

A manifest proves which bytes were hashed and which metadata was supplied; it
does not establish that a model graph is compatible, that a run was reproducible,
or that a model license permits a particular use. Keep the raw workflow, output
files, environment details, and manifest together as an evidence bundle.
