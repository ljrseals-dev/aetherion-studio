# Aetherion Studio identity migration v1

## Canonical public identity

- Python distribution: `aetherion-studio`
- Primary executable: `aetherion`
- Public package namespace: `aetherion`
- Current implementation namespace: `mingforge` (retained for compatibility)

## Compatibility contract

This migration avoids a flag-day rename. The `mingforge` executable and import namespace remain installed so existing scripts, workspaces, and integrations continue to work. Existing `MINGFORGE_*` environment variables and configuration keys are unchanged. New documentation and integrations should use the Aetherion names.

The Aetherion CLI delegates to the existing implementation; it does not fork or duplicate inference logic. Upstream Ming-Image attribution and model identifiers remain unchanged.

## Install and verify

```bash
python -m pip install -e ".[test]"
aetherion --help
mingforge --help
pytest -q
```

## Scope and non-claims

This is an identity and packaging milestone, not a completed graphical editor. It does not validate GPU inference, download model weights, decrypt checkpoints, or establish benchmark superiority. Real inference still requires separately provisioned runtimes, verified checkpoints, and suitable hardware.

## Follow-on work

1. Add public Aetherion import facades as APIs are reviewed.
2. Migrate internal module names only with compatibility shims and deprecation tests.
3. Complete the graphical editing and production workflow.
4. Run and record real inference on declared hardware.
