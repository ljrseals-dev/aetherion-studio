# Aetherion Weights Manager UI

The local web interface exposes the curated model catalog and managed-download lifecycle without replacing the existing \`mingforge models\` commands or Ming-Image integration.

## Run

Install the optional Hugging Face client and test dependencies:

\`\`\`bash
python -m pip install -e ".[models,test]"
python -m mingforge.weights_ui
\`\`\`

Open \`http://127.0.0.1:8765\`. Stop the server with Ctrl+C. Choose another port with \`--port\`.

The server accepts only a literal loopback IP address. Remote binding is intentionally rejected; the interface has no authentication layer and is not designed to be exposed to a LAN, reverse proxy, or public network.

## Included workflows

- Browse registered models, source links, and license notes.
- Fetch only stable IDs already present in \`models/registry.json\`.
- Supply an optional revision and repeatable include/exclude file patterns.
- Search Hugging Face for recently updated image-model candidates.
- Review candidate model cards; discovery never edits the trusted registry or downloads candidate weights.
- Refresh managed job state and use pause, resume, stop, or cancel controls where supported.

## Platform and progress limits

Managed pause/resume/stop/cancel currently use POSIX signals and therefore require Linux or macOS. On Windows, retain the synchronous CLI path:

\`\`\`bash
mingforge models fetch <registered-model-id>
\`\`\`

The current snapshot downloader reports lifecycle states, not byte-level progress. A running state is not a percentage estimate. The UI polls job state every five seconds.

Weights remain outside Git. The UI does not execute discovered model code, add unreviewed repositories to the catalog, or accept arbitrary Hugging Face repository IDs. Review each model card, license, provenance, file formats, and hardware requirements before promoting a discovery candidate through a separate reviewed registry change.
