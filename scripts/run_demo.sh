#!/usr/bin/env bash
set -euo pipefail
python -m pip install -e .
mingforge demo --prompt "A luminous robot in a misty futuristic city" --out artifacts/demo.png
mingforge optimize --trials 32 --out artifacts/search.json
