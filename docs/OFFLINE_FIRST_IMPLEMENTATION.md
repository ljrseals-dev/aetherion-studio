# Aetherion Studio offline-first implementation

## Baseline

The existing product is a Python/MingForge production toolkit with a CLI,
local project scaffold, model catalog and download manager, Ming-Image adapters,
ComfyUI integration, procedural rendering, editable-layer packaging, and
evidence/provenance support. It is not yet a verified desktop application.
The deterministic SimulatedOfflineLLM is a demo/test stand-in, not a neural
inference provider.

## Offline-first contract

- Local project, asset, document, prompt, and history operations work without
  network access.
- Model discovery, downloads, remote providers, and integrations are optional
  and require explicit user action.
- Startup never downloads weights, authenticates, or transmits project data.
- Missing inference runtimes disable only inference features.
- Imported content and model responses are untrusted data. Generated commands
  are never executed automatically.

## M2 initial implementation slice

mingforge.local_projects.LocalProject adds dependency-free project creation,
validated manifest loading, atomic metadata replacement, monotonic revision
snapshots, history listing, and explicit restoration. It is additive and does
not alter the legacy mingforge.studio format or CLI.

This slice does not complete autosave, file-level undo, project archive
import/export, recovery UI, or a desktop shell.

## Required continuation

1. Reconcile open PRs #30, #22, #7, and #2 against current main. Do not merge
   stale or unrelated branches automatically. PR #30 requires independent
   review; #22 has a stale base and conflicts; #7 and #2 also have stale bases
   and conflicts.
2. Extend project history to file-level undo, autosave, recovery journals, and
   safe import/export with path traversal and symlink defenses.
3. Add a content-addressed asset index with SHA-256, metadata, thumbnails,
   provenance, and offline search.
4. Add opt-in local inference adapters for Ollama, LM Studio, and supported
   llama.cpp/GGUF runtimes. Probe only after explicit enablement; never download
   models implicitly.
5. Add a versioned prompt library with deterministic evaluation and structured
   output validation.
6. Deliver a desktop interface using a reviewed, pinned toolkit. Keep the local
   workspace usable when model providers are unavailable.
7. Add offline integration tests that block DNS/network access and assert no
   external calls during project, asset, prompt, recovery, and export workflows.
8. Build reproducible installers and obtain independent QA evidence.

## Evidence rules

Record base/head SHA, branch, PR, changed files, exact test output, Actions
workflow/run IDs, dependency/license inventory, and known limitations. Tests
not executed are NOT RUN. Authored code not executed is WRITTEN — NOT
COMPILED/RUN. Never claim production readiness based on scaffolding.
