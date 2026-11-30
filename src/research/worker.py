"""Step 10 async evaluation worker (third managed service).

Reads new records from ``data/eval_queue.jsonl``, runs the evaluation loop and
appends reports to ``data/eval_reports.jsonl``. Tracks its line offset in
``data/run/worker_state.json`` so records are evaluated exactly once.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from .config import Settings, get_settings
from .evaluation import EvaluationLoop
from .gateway import LLMGateway
from .schemas import EvalRecord


def _load_new_records(path: Path, offset: int) -> tuple[list[EvalRecord], int]:
    if not path.exists():
        return [], offset
    lines = path.read_text(encoding="utf-8").splitlines()
    if offset > len(lines):
        offset = 0
    records: list[EvalRecord] = []
    for line in lines[offset:]:
        try:
            records.append(EvalRecord.model_validate(json.loads(line)))
        except Exception:
            continue
    return records, len(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="ERP agentic RAG async evaluation worker")
    parser.add_argument("--interval", type=int, default=60, help="poll interval in seconds")
    args = parser.parse_args(argv)

    settings: Settings = get_settings()
    settings.ensure_dirs()
    run_dir = settings.data_dir / "run"
    run_dir.mkdir(parents=True, exist_ok=True)

    queue_path = settings.data_dir / "eval_queue.jsonl"
    report_path = settings.data_dir / "eval_reports.jsonl"
    state_path = run_dir / "worker_state.json"

    loop = EvaluationLoop(settings, LLMGateway(settings))
    offset = 0
    if state_path.exists():
        try:
            offset = int(json.loads(state_path.read_text(encoding="utf-8")).get("offset", 0))
        except Exception:
            offset = 0

    print(
        f"eval worker started: interval={args.interval}s queue={queue_path} "
        f"reports={report_path}",
        flush=True,
    )
    try:
        while True:
            try:
                records, new_offset = _load_new_records(queue_path, offset)
                if records:
                    report = loop.run(records)
                    with report_path.open("a", encoding="utf-8") as handle:
                        handle.write(report.model_dump_json() + "\n")
                    state_path.write_text(json.dumps({"offset": new_offset}), encoding="utf-8")
                    offset = new_offset
                    print(
                        f"evaluated {len(records)} record(s): "
                        f"avg={report.average_score} decision={report.decision}",
                        flush=True,
                    )
            except Exception as exc:  # keep the worker alive on transient failures
                print(f"eval worker error: {type(exc).__name__}: {exc}", flush=True)
            time.sleep(max(1, args.interval))
    except KeyboardInterrupt:
        print("eval worker stopped", flush=True)


if __name__ == "__main__":
    main()
