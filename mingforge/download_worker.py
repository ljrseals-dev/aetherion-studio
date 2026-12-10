from __future__ import annotations

import argparse
import json
from pathlib import Path

from .model_catalog import fetch_model


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--job-file", required=True)
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--cache-dir", required=True)
    parser.add_argument("--revision")
    args = parser.parse_args()
    job_file = Path(args.job_file)
    record = json.loads(job_file.read_text(encoding="utf-8"))
    try:
        result = fetch_model(args.model_id, revision=args.revision, cache_dir=args.cache_dir)
        record.update(state="completed", resolved_revision=result["resolved_revision"],
                      snapshot_path=result["snapshot_path"])
    except BaseException as exc:
        record.update(state="failed", error=f"{type(exc).__name__}: {exc}")
        job_file.write_text(json.dumps(record, indent=2), encoding="utf-8")
        raise
    job_file.write_text(json.dumps(record, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
