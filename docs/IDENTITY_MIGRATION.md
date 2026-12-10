# Aetherion Studio identity migration v1

## Canonical public identity

- Python distribution: `aetherion-studio`
- Primary executable: `aetherion`
- Public package namespace: `aetherion`
- Current implementation namespace: `mingforge` (retained for compatibility)

## Compatibility contract

This milestone deliberately avoids a flag-day rename. The `mingforge` executable and import namespace remain installed so existing scripts, workspaces, and integrations continue to work. Existing `MINGFORGE_*` environment variables and configuration keys are unchanged. New documentation and integrations should use `aetherion` where an executable or public package name is needed.

The Aetherion CLI delegates to the existing implementation; it does not fork or duplicate Ming-Image inference logic. The upstream Ming-Image repository and model identifiers remain explicitly attributed and unchanged.

## Install and verify

```bash
python -m pip install -e ".[test]"
aetherion --help
mingforge --help  # compatibility check
pytest -q
```

## Scope and non-claims

This is an identity and packaging milestone, not a completed graphical editor. It does not validate GPU inference, download model weights, decrypt checkpoints, or establish benchmark superiority. The existing test suite validates local code paths only; real Ming-Image and local Llama inference still require their separately provisioned runtimes and hardware.

## Follow-on milestones

1. Add public Aetherion import facades for stable modules as APIs are reviewed.
2. Migrate internal module names only with compatibility shims and deprecation tests.
3. Add a graphical layer editor with undoable, non-destructive operations.
4. Add model registry and reproducible benchmark reports.
5. Run and record real inference on declared hardware.
