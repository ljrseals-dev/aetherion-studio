from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

from .model_catalog import fetch_model


def _write_record(path: Path, record: dict) -> None:
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(record, indent=2), encoding="utf-8")
    temporary.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--job-file", required=True)
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--cache-dir", required=True)
    parser.add_argument("--revision")
    parser.add_argument("--include", action="append", dest="allow_patterns", default=[])
    parser.add_argument("--exclude", action="append", dest="ignore_patterns", default=[])
    args = parser.parse_args()
    job_file = Path(args.job_file)
    # Parent records the worker PID before releasing this startup handshake.
    for _ in range(200):
        record = json.loads(job_file.read_text(encoding="utf-8"))
        if record.get("pid") == os.getpid() and record.get("state") == "running":
            break
        time.sleep(0.05)
    else:
        raise RuntimeError("Download job startup handshake timed out")
    try:
        result = fetch_model(
            args.model_id, revision=args.revision, cache_dir=args.cache_dir,
            allow_patterns=args.allow_patterns or None,
            ignore_patterns=args.ignore_patterns or None,
            license_acknowledged=bool(record.get("license_acknowledged", False)),
        )
        record.update(state="completed", resolved_revision=result["resolved_revision"],
                      snapshot_path=result["snapshot_path"])
    except BaseException as exc:
        record.update(state="failed", error=f"{type(exc).__name__}: {exc}")
        _write_record(job_file, record)
        raise
    _write_record(job_file, record)


if __name__ == "__main__":
    main()
