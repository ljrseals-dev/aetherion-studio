from __future__ import annotations

import argparse
import json
import os
import signal
import time
from pathlib import Path

from .model_catalog import fetch_model


def _stop_worker(signum: int, frame: object) -> None:
    # The controller has already persisted "stopped" or "cancelled".
    # Exit cleanly so the generic failure handler cannot overwrite that state.
    raise SystemExit(128 + signum)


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

    signal.signal(signal.SIGTERM, _stop_worker)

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
            args.model_id,
            revision=args.revision,
            cache_dir=args.cache_dir,
            allow_patterns=args.allow_patterns or None,
            ignore_patterns=args.ignore_patterns or None,
        )
        record = json.loads(job_file.read_text(encoding="utf-8"))
        # Do not overwrite a stop/cancel request that raced with completion.
        if record.get("state") not in {"stopped", "cancelled"}:
            record.update(
                state="completed",
                resolved_revision=result["resolved_revision"],
                snapshot_path=result["snapshot_path"],
                error=None,
            )
            job_file.write_text(json.dumps(record, indent=2), encoding="utf-8")
    except SystemExit:
        raise
    except Exception as exc:
        record = json.loads(job_file.read_text(encoding="utf-8"))
        if record.get("state") not in {"stopped", "cancelled"}:
            record.update(state="failed", error=f"{type(exc).__name__}: {exc}")
            job_file.write_text(json.dumps(record, indent=2), encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
