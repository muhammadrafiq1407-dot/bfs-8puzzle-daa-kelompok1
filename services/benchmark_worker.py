"""Proses worker terisolasi tanpa GUI untuk pengukuran waktu dan memori formal.

Worker ini dijalankan sebagai subprocess lintas platform:
    python -m services.benchmark_worker

Modul ini tidak pernah mengimpor Tkinter atau modul GUI sehingga aktivitas
antarmuka grafis maupun thread lain tidak mengganggu pengukuran waktu maupun
puncak alokasi memori Python (tracemalloc).
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List

from algorithms.bfs import BreadthFirstSearchSolver
from domain.search_models import ConfigurationError, SearchLimits, SearchResult
from services.measurement import (
    MODE_MEMORY,
    MODE_TIME,
    measure_memory_runs,
    measure_time_runs,
    summarize_measurements,
)


def _serialize_result(result: SearchResult) -> Dict[str, Any]:
    m = result.metrics
    return {
        "status": result.status.value,
        "status_reason": result.status_reason,
        "start_state": list(result.start_state) if result.start_state is not None else None,
        "goal_state": list(result.goal_state),
        "path": [list(st) for st in result.path],
        "moves": list(result.moves),
        "metrics": {
            "discovered": m.discovered,
            "checked": m.checked,
            "expanded": m.expanded,
            "generated": m.generated,
            "max_frontier": m.max_frontier,
            "solution_length": m.solution_length,
            "elapsed_ns": m.elapsed_ns,
            "peak_bytes": m.peak_bytes,
        },
        "limits": {
            "max_seconds": result.limits.max_seconds,
            "max_states": result.limits.max_states,
        },
        "bfs_executed": result.bfs_executed,
        "measurement_mode": result.measurement_mode,
        "case_id": result.case_id,
    }


def execute_worker_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Menjalankan satu permintaan benchmark di dalam proses worker terisolasi."""
    mode = payload.get("mode")
    if mode not in (MODE_TIME, MODE_MEMORY):
        raise ConfigurationError(
            f"Mode pengukuran worker tidak valid ({mode!r}): gunakan '{MODE_TIME}' atau '{MODE_MEMORY}'."
        )

    goal_state = tuple(payload["goal_state"])
    raw_start_state = payload["start_state"]
    case_id = str(payload.get("case_id", "MANUAL"))

    limits_data = payload.get("limits", {})
    limits = SearchLimits(
        max_seconds=limits_data.get("max_seconds"),
        max_states=limits_data.get("max_states"),
    )

    solver = BreadthFirstSearchSolver(goal_state=goal_state)
    budget_mib = payload.get("memory_evaluation_budget_mib")

    results: List[SearchResult]
    if mode == MODE_TIME:
        warmup_runs = int(payload.get("warmup_runs", 2))
        timed_runs = int(payload.get("timed_runs", 5))
        results = measure_time_runs(
            solver=solver,
            raw_start_state=raw_start_state,
            limits=limits,
            warmup_runs=warmup_runs,
            timed_runs=timed_runs,
            case_id=case_id,
        )
    else:
        memory_runs = int(payload.get("memory_runs", 3))
        results = measure_memory_runs(
            solver=solver,
            raw_start_state=raw_start_state,
            limits=limits,
            memory_runs=memory_runs,
            case_id=case_id,
        )

    summary = summarize_measurements(
        results,
        mode=mode,
        memory_evaluation_budget_mib=budget_mib,
    )
    return {
        "ok": True,
        "results": [_serialize_result(r) for r in results],
        "summary": summary,
    }


def main() -> int:
    """Titik masuk CLI worker: baca JSON dari stdin, tulis JSON hasil ke stdout."""
    try:
        raw_input = sys.stdin.read()
        if not raw_input.strip():
            raise ConfigurationError("Payload JSON worker kosong.")
        payload = json.loads(raw_input)
        if not isinstance(payload, dict):
            raise ConfigurationError("Payload JSON worker harus berupa objek JSON.")
        response = execute_worker_payload(payload)
        sys.stdout.write(json.dumps(response, ensure_ascii=False))
        sys.stdout.flush()
        return 0
    except Exception as exc:  # noqa: BLE001
        error_payload = {
            "ok": False,
            "error_type": type(exc).__name__,
            "error_message": str(exc),
        }
        sys.stdout.write(json.dumps(error_payload, ensure_ascii=False))
        sys.stdout.flush()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
