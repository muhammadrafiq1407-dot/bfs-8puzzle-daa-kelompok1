"""Pengelolaan dataset kasus, konfigurasi eksperimen, dan orkestrasi benchmark.

Seluruh model eksperimen ditulis sebagai class OOP Python murni tanpa library
dataclasses ataupun uuid.
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from algorithms.bfs import BreadthFirstSearchSolver, CancelCheckFn, ClockNsFn
from domain.puzzle import GOAL_STATE, MOVE_ORDER, validate_state
from domain.search_models import (
    ConfigurationError,
    SearchLimits,
    SearchMetrics,
    SearchResult,
    SearchStatus,
)
from services.measurement import (
    MODE_MEMORY,
    MODE_TIME,
    VALID_BENCHMARK_MODES,
    measure_memory_runs,
    measure_time_runs,
    summarize_measurements,
)
from storage.csv_writer import (
    build_result_row,
    collect_python_version,
    collect_system_info,
    generate_run_id,
    utc_timestamp_iso,
)

ProgressCallbackFn = Callable[[int, int, str], None]


class PuzzleCase:
    """Satu kasus pengujian/eksperimen 8-Puzzle yang dimuat dari data/cases.json."""

    __slots__ = (
        "id",
        "name",
        "state",
        "purpose",
        "expected_status",
        "expected_solution_length",
        "optimality_proof",
        "category",
        "benchmark_default",
    )

    def __init__(
        self,
        *,
        id: str,
        name: str,
        state: Tuple[Any, ...],
        purpose: str,
        expected_status: str,
        expected_solution_length: Optional[int],
        optimality_proof: str,
        category: str = "umum",
        benchmark_default: bool = True,
    ) -> None:
        self.id = id
        self.name = name
        self.state = state
        self.purpose = purpose
        self.expected_status = expected_status
        self.expected_solution_length = expected_solution_length
        self.optimality_proof = optimality_proof
        self.category = category
        self.benchmark_default = benchmark_default


class ExperimentConfig:
    """Konfigurasi eksperimen tervalidasi dari config/experiment.json."""

    __slots__ = (
        "config_version",
        "is_temporary_dev_default",
        "dev_default_note",
        "default_device_id",
        "goal_state",
        "move_order",
        "limits",
        "warmup_runs",
        "time_runs",
        "memory_runs",
        "isolated_worker",
        "memory_evaluation_budget_mib",
        "memory_budget_note",
        "max_recorded_steps",
        "frontier_preview_limit",
    )

    def __init__(
        self,
        *,
        config_version: str,
        is_temporary_dev_default: bool,
        dev_default_note: str,
        default_device_id: str,
        goal_state: Tuple[int, ...],
        move_order: Tuple[str, ...],
        limits: SearchLimits,
        warmup_runs: int,
        time_runs: int,
        memory_runs: int,
        isolated_worker: bool,
        memory_evaluation_budget_mib: Optional[float],
        memory_budget_note: str,
        max_recorded_steps: int,
        frontier_preview_limit: int,
    ) -> None:
        self.config_version = config_version
        self.is_temporary_dev_default = is_temporary_dev_default
        self.dev_default_note = dev_default_note
        self.default_device_id = default_device_id
        self.goal_state = goal_state
        self.move_order = move_order
        self.limits = limits
        self.warmup_runs = warmup_runs
        self.time_runs = time_runs
        self.memory_runs = memory_runs
        self.isolated_worker = isolated_worker
        self.memory_evaluation_budget_mib = memory_evaluation_budget_mib
        self.memory_budget_note = memory_budget_note
        self.max_recorded_steps = max_recorded_steps
        self.frontier_preview_limit = frontier_preview_limit


class CaseBenchmarkReport:
    """Hasil pengukuran formal satu kasus beserta ringkasan statistiknya."""

    __slots__ = (
        "case_id",
        "case_name",
        "mode",
        "results",
        "summary",
        "isolated_process",
    )

    def __init__(
        self,
        *,
        case_id: str,
        case_name: str,
        mode: str,
        results: Tuple[SearchResult, ...],
        summary: Dict[str, Any],
        isolated_process: bool,
    ) -> None:
        self.case_id = case_id
        self.case_name = case_name
        self.mode = mode
        self.results = results
        self.summary = summary
        self.isolated_process = isolated_process


class ExperimentSuiteReport:
    """Hasil gabungan benchmark untuk satu atau lebih kasus."""

    __slots__ = (
        "run_id",
        "recorded_at",
        "device_id",
        "config_version",
        "mode",
        "limits",
        "warmup_runs",
        "repetitions",
        "isolated_process",
        "case_reports",
        "cancelled",
    )

    def __init__(
        self,
        *,
        run_id: str,
        recorded_at: str,
        device_id: str,
        config_version: str,
        mode: str,
        limits: SearchLimits,
        warmup_runs: int,
        repetitions: int,
        isolated_process: bool,
        case_reports: Tuple[CaseBenchmarkReport, ...],
        cancelled: bool = False,
    ) -> None:
        self.run_id = run_id
        self.recorded_at = recorded_at
        self.device_id = device_id
        self.config_version = config_version
        self.mode = mode
        self.limits = limits
        self.warmup_runs = warmup_runs
        self.repetitions = repetitions
        self.isolated_process = isolated_process
        self.case_reports = case_reports
        self.cancelled = cancelled


def _read_json_file(path: Path, label: str) -> Dict[str, Any]:
    file_path = Path(path)
    if not file_path.exists():
        raise ConfigurationError(f"File {label} tidak ditemukan: {file_path}")
    try:
        raw_text = file_path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ConfigurationError(
            f"Format JSON pada file {label} ({file_path}) rusak di baris {exc.lineno}, "
            f"kolom {exc.colno}: {exc.msg}"
        ) from exc
    except OSError as exc:
        raise ConfigurationError(
            f"Gagal membaca file {label} ({file_path}): {exc}"
        ) from exc

    if not isinstance(data, dict):
        raise ConfigurationError(
            f"Isi file {label} ({file_path}) harus berupa objek JSON."
        )
    return data


def _require_int(data: Dict[str, Any], key: str, minimum: int, label: str) -> int:
    val = data.get(key)
    if isinstance(val, bool) or not isinstance(val, int) or val < minimum:
        raise ConfigurationError(
            f"Konfigurasi '{key}' pada {label} tidak valid ({val!r}): "
            f"harus bilangan bulat minimal {minimum}."
        )
    return val


def load_experiment_config(config_path: Path) -> ExperimentConfig:
    """Memuat dan memvalidasi config/experiment.json secara ketat."""
    data = _read_json_file(config_path, "konfigurasi eksperimen")

    config_version = data.get("config_version")
    if not isinstance(config_version, str) or not config_version.strip():
        raise ConfigurationError(
            "Konfigurasi 'config_version' harus berupa teks yang tidak kosong."
        )

    goal_raw = data.get("goal_state", list(GOAL_STATE))
    goal_val = validate_state(goal_raw)
    if not goal_val.is_valid or goal_val.state is None:
        raise ConfigurationError(
            f"Konfigurasi 'goal_state' tidak valid: {goal_val.error_message}"
        )

    move_order_raw = data.get("move_order", list(MOVE_ORDER))
    if not isinstance(move_order_raw, list) or tuple(move_order_raw) != MOVE_ORDER:
        raise ConfigurationError(
            f"Konfigurasi 'move_order' wajib bernilai {list(MOVE_ORDER)}, "
            f"ditemukan: {move_order_raw!r}."
        )

    limits_raw = data.get("limits", {})
    if not isinstance(limits_raw, dict):
        raise ConfigurationError("Bagian 'limits' pada konfigurasi harus berupa objek JSON.")
    limits = SearchLimits(
        max_seconds=limits_raw.get("max_seconds"),
        max_states=limits_raw.get("max_states"),
    )

    bench_raw = data.get("benchmark", {})
    if not isinstance(bench_raw, dict):
        raise ConfigurationError(
            "Bagian 'benchmark' pada konfigurasi harus berupa objek JSON."
        )
    warmup_runs = _require_int(bench_raw, "warmup_runs", 0, "benchmark")
    time_runs = _require_int(bench_raw, "time_runs", 1, "benchmark")
    memory_runs = _require_int(bench_raw, "memory_runs", 1, "benchmark")

    isolated_worker = bench_raw.get("isolated_worker", True)
    if not isinstance(isolated_worker, bool):
        raise ConfigurationError(
            "Konfigurasi 'isolated_worker' harus bernilai boolean (true/false)."
        )

    budget_raw = bench_raw.get("memory_evaluation_budget_mib")
    if budget_raw is not None:
        if isinstance(budget_raw, bool) or not isinstance(budget_raw, (int, float)) or budget_raw <= 0:
            raise ConfigurationError(
                "Konfigurasi 'memory_evaluation_budget_mib' harus angka positif atau null."
            )
        budget_mib: Optional[float] = float(budget_raw)
    else:
        budget_mib = None

    sim_raw = data.get("simulation", {})
    if not isinstance(sim_raw, dict):
        raise ConfigurationError(
            "Bagian 'simulation' pada konfigurasi harus berupa objek JSON."
        )
    max_recorded_steps = _require_int(sim_raw, "max_recorded_steps", 1, "simulation")
    frontier_preview_limit = _require_int(
        sim_raw, "frontier_preview_limit", 1, "simulation"
    )

    default_device_id = data.get("default_device_id", "LOCAL_DEV")
    if not isinstance(default_device_id, str) or not default_device_id.strip():
        raise ConfigurationError("Konfigurasi 'default_device_id' harus teks tidak kosong.")

    return ExperimentConfig(
        config_version=config_version.strip(),
        is_temporary_dev_default=bool(data.get("is_temporary_dev_default", True)),
        dev_default_note=str(
            data.get(
                "dev_default_note",
                "Nilai default pengembangan sementara.",
            )
        ),
        default_device_id=default_device_id.strip(),
        goal_state=goal_val.state,
        move_order=MOVE_ORDER,
        limits=limits,
        warmup_runs=warmup_runs,
        time_runs=time_runs,
        memory_runs=memory_runs,
        isolated_worker=isolated_worker,
        memory_evaluation_budget_mib=budget_mib,
        memory_budget_note=str(
            bench_raw.get(
                "memory_budget_note",
                "Anggaran evaluasi hasil pengukuran tracemalloc, bukan batas RAM keras.",
            )
        ),
        max_recorded_steps=max_recorded_steps,
        frontier_preview_limit=frontier_preview_limit,
    )


def load_puzzle_cases(cases_path: Path) -> Tuple[PuzzleCase, ...]:
    """Memuat daftar kasus pengujian dari data/cases.json dengan validasi struktur."""
    data = _read_json_file(cases_path, "dataset kasus")
    raw_cases = data.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise ConfigurationError(
            "File dataset kasus harus memiliki daftar 'cases' yang tidak kosong."
        )

    cases: List[PuzzleCase] = []
    seen_ids = set()
    valid_statuses = {status.value for status in SearchStatus}

    for idx, item in enumerate(raw_cases):
        if not isinstance(item, dict):
            raise ConfigurationError(
                f"Entri kasus ke-{idx + 1} pada {cases_path} harus berupa objek JSON."
            )
        case_id = item.get("id")
        name = item.get("name")
        state_raw = item.get("state")
        purpose = item.get("purpose", "")
        expected_status = item.get("expected_status")
        expected_len = item.get("expected_solution_length")
        proof = item.get("optimality_proof", "")

        if not isinstance(case_id, str) or not case_id.strip():
            raise ConfigurationError(f"Kasus ke-{idx + 1} tidak memiliki 'id' yang valid.")
        if case_id in seen_ids:
            raise ConfigurationError(f"ID kasus duplikat ditemukan: '{case_id}'.")
        seen_ids.add(case_id)

        if not isinstance(name, str) or not name.strip():
            raise ConfigurationError(f"Kasus '{case_id}' tidak memiliki 'name' yang valid.")
        if not isinstance(state_raw, list):
            raise ConfigurationError(
                f"Kasus '{case_id}' harus memiliki field 'state' berupa array JSON."
            )
        if expected_status not in valid_statuses:
            raise ConfigurationError(
                f"Kasus '{case_id}' memiliki expected_status tidak dikenal: {expected_status!r}."
            )
        if expected_len is not None and (
            isinstance(expected_len, bool) or not isinstance(expected_len, int) or expected_len < 0
        ):
            raise ConfigurationError(
                f"Kasus '{case_id}' memiliki expected_solution_length tidak valid: {expected_len!r}."
            )

        cases.append(
            PuzzleCase(
                id=case_id.strip(),
                name=name.strip(),
                state=tuple(state_raw),
                purpose=str(purpose),
                expected_status=str(expected_status),
                expected_solution_length=expected_len,
                optimality_proof=str(proof),
                category=str(item.get("category", "umum")),
                benchmark_default=bool(item.get("benchmark_default", True)),
            )
        )

    return tuple(cases)


def _deserialize_worker_result(item: Dict[str, Any]) -> SearchResult:
    metrics_raw = item["metrics"]
    limits_raw = item["limits"]
    return SearchResult(
        status=SearchStatus(item["status"]),
        status_reason=str(item["status_reason"]),
        start_state=(
            tuple(item["start_state"]) if item["start_state"] is not None else None
        ),
        goal_state=tuple(item["goal_state"]),
        path=tuple(tuple(st) for st in item["path"]),
        moves=tuple(item["moves"]),
        metrics=SearchMetrics(
            discovered=int(metrics_raw["discovered"]),
            checked=int(metrics_raw["checked"]),
            expanded=int(metrics_raw["expanded"]),
            generated=int(metrics_raw["generated"]),
            max_frontier=int(metrics_raw["max_frontier"]),
            solution_length=metrics_raw["solution_length"],
            elapsed_ns=metrics_raw["elapsed_ns"],
            peak_bytes=metrics_raw["peak_bytes"],
        ),
        limits=SearchLimits(
            max_seconds=limits_raw["max_seconds"],
            max_states=limits_raw["max_states"],
        ),
        bfs_executed=bool(item["bfs_executed"]),
        measurement_mode=str(item["measurement_mode"]),
        case_id=str(item["case_id"]),
    )


class ExperimentRunner:
    """Menjalankan eksperimen pengukuran waktu/memori secara terisolasi atau in-process."""

    def __init__(
        self,
        *,
        project_root: Path,
        solver: BreadthFirstSearchSolver,
        config: ExperimentConfig,
    ) -> None:
        self.project_root = Path(project_root).resolve()
        self.solver = solver
        self.config = config

    def run_suite(
        self,
        cases: Sequence[PuzzleCase],
        mode: str,
        *,
        limits: Optional[SearchLimits] = None,
        device_id: Optional[str] = None,
        warmup_runs: Optional[int] = None,
        repetitions: Optional[int] = None,
        isolated_worker: Optional[bool] = None,
        should_cancel: Optional[CancelCheckFn] = None,
        progress_callback: Optional[ProgressCallbackFn] = None,
        clock_ns: ClockNsFn = time.perf_counter_ns,
    ) -> ExperimentSuiteReport:
        """Menjalankan benchmark pada sekumpulan kasus dan mengembalikan laporan terstruktur."""
        if mode not in VALID_BENCHMARK_MODES:
            raise ConfigurationError(
                f"Mode benchmark tidak valid ({mode!r}): pilih '{MODE_TIME}' atau '{MODE_MEMORY}'."
            )
        if not cases:
            raise ConfigurationError("Minimal satu kasus harus dipilih untuk pengukuran.")

        active_limits = limits if limits is not None else self.config.limits
        active_limits.validate()

        active_device = (device_id or self.config.default_device_id).strip()
        if not active_device:
            raise ConfigurationError("Device ID tidak boleh kosong.")

        active_warmup = (
            self.config.warmup_runs if warmup_runs is None else warmup_runs
        )
        if mode == MODE_TIME:
            active_reps = self.config.time_runs if repetitions is None else repetitions
        else:
            active_reps = (
                self.config.memory_runs if repetitions is None else repetitions
            )

        if isinstance(active_warmup, bool) or not isinstance(active_warmup, int) or active_warmup < 0:
            raise ConfigurationError("warmup_runs harus bilangan bulat >= 0.")
        if isinstance(active_reps, bool) or not isinstance(active_reps, int) or active_reps < 1:
            raise ConfigurationError("Jumlah pengulangan harus bilangan bulat >= 1.")

        use_isolated = (
            self.config.isolated_worker if isolated_worker is None else isolated_worker
        )

        run_id = generate_run_id("RUN")
        recorded_at = utc_timestamp_iso()
        case_reports: List[CaseBenchmarkReport] = []
        cancelled = False
        total_cases = len(cases)

        for index, case in enumerate(cases):
            if should_cancel is not None and should_cancel():
                cancelled = True
                break

            if progress_callback is not None:
                progress_callback(
                    index,
                    total_cases,
                    f"Mengukur kasus {case.id} ({index + 1}/{total_cases}) — mode {mode}...",
                )

            if use_isolated:
                results, summary, was_cancelled = self._run_case_isolated(
                    case=case,
                    mode=mode,
                    limits=active_limits,
                    warmup_runs=active_warmup,
                    repetitions=active_reps,
                    should_cancel=should_cancel,
                )
                if was_cancelled:
                    cancelled = True
                    break
            else:
                if mode == MODE_TIME:
                    results = measure_time_runs(
                        solver=self.solver,
                        raw_start_state=case.state,
                        limits=active_limits,
                        warmup_runs=active_warmup,
                        timed_runs=active_reps,
                        case_id=case.id,
                        clock_ns=clock_ns,
                    )
                else:
                    results = measure_memory_runs(
                        solver=self.solver,
                        raw_start_state=case.state,
                        limits=active_limits,
                        memory_runs=active_reps,
                        case_id=case.id,
                    )
                summary = summarize_measurements(
                    results,
                    mode=mode,
                    memory_evaluation_budget_mib=self.config.memory_evaluation_budget_mib,
                )

            case_reports.append(
                CaseBenchmarkReport(
                    case_id=case.id,
                    case_name=case.name,
                    mode=mode,
                    results=tuple(results),
                    summary=summary,
                    isolated_process=use_isolated,
                )
            )

            if progress_callback is not None:
                progress_callback(
                    index + 1,
                    total_cases,
                    f"Selesai kasus {case.id} ({index + 1}/{total_cases}).",
                )

        return ExperimentSuiteReport(
            run_id=run_id,
            recorded_at=recorded_at,
            device_id=active_device,
            config_version=self.config.config_version,
            mode=mode,
            limits=active_limits,
            warmup_runs=active_warmup if mode == MODE_TIME else 0,
            repetitions=active_reps,
            isolated_process=use_isolated,
            case_reports=tuple(case_reports),
            cancelled=cancelled,
        )

    def _run_case_isolated(
        self,
        *,
        case: PuzzleCase,
        mode: str,
        limits: SearchLimits,
        warmup_runs: int,
        repetitions: int,
        should_cancel: Optional[CancelCheckFn],
    ) -> Tuple[List[SearchResult], Dict[str, Any], bool]:
        payload = {
            "mode": mode,
            "case_id": case.id,
            "start_state": list(case.state),
            "goal_state": list(self.solver.goal_state),
            "limits": {
                "max_seconds": limits.max_seconds,
                "max_states": limits.max_states,
            },
            "warmup_runs": warmup_runs,
            "timed_runs": repetitions,
            "memory_runs": repetitions,
            "memory_evaluation_budget_mib": self.config.memory_evaluation_budget_mib,
        }
        encoded = json.dumps(payload, ensure_ascii=False)

        process = subprocess.Popen(
            [sys.executable, "-m", "services.benchmark_worker"],
            cwd=str(self.project_root),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )

        stdout_chunks: List[str] = []
        stderr_chunks: List[str] = []

        def _drain_stream(stream: Any, bucket: List[str]) -> None:
            if stream is None:
                return
            try:
                bucket.append(stream.read())
            except Exception:  # noqa: BLE001
                pass

        out_thread = threading.Thread(
            target=_drain_stream, args=(process.stdout, stdout_chunks), daemon=True
        )
        err_thread = threading.Thread(
            target=_drain_stream, args=(process.stderr, stderr_chunks), daemon=True
        )
        out_thread.start()
        err_thread.start()

        try:
            assert process.stdin is not None
            process.stdin.write(encoded)
            process.stdin.close()

            # Polling ringan agar pembatalan pengguna hanya menghentikan subprocess milik program ini,
            # sementara stdout/stderr dikuras paralel sehingga bebas deadlock buffer pipa OS.
            while process.poll() is None:
                if should_cancel is not None and should_cancel():
                    process.terminate()
                    try:
                        process.wait(timeout=3.0)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=3.0)
                    out_thread.join(timeout=1.0)
                    err_thread.join(timeout=1.0)
                    return [], {}, True
                time.sleep(0.05)

            out_thread.join(timeout=5.0)
            err_thread.join(timeout=5.0)
            stdout_text = "".join(stdout_chunks)
            stderr_text = "".join(stderr_chunks)
        finally:
            if process.stdin is not None and not process.stdin.closed:
                process.stdin.close()
            if process.stdout is not None and not process.stdout.closed:
                process.stdout.close()
            if process.stderr is not None and not process.stderr.closed:
                process.stderr.close()

        try:
            response = json.loads(stdout_text) if stdout_text.strip() else {}
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                f"Worker benchmark mengembalikan keluaran tidak valid: {stdout_text!r} "
                f"(stderr: {stderr_text!r})"
            ) from exc

        if process.returncode != 0 or not response.get("ok"):
            err_msg = response.get("error_message") or stderr_text or "Kesalahan worker tidak diketahui."
            err_type = response.get("error_type", "WorkerError")
            if err_type == "ConfigurationError":
                raise ConfigurationError(err_msg)
            raise RuntimeError(f"Worker pengukuran gagal ({err_type}): {err_msg}")

        results = [_deserialize_worker_result(item) for item in response["results"]]
        summary = response["summary"]
        return results, summary, False

    def build_csv_rows_from_report(
        self,
        report: ExperimentSuiteReport,
    ) -> List[Dict[str, Any]]:
        """Mengubah seluruh hasil mentah ExperimentSuiteReport menjadi baris CSV."""
        py_ver = collect_python_version()
        sys_info = collect_system_info()
        rows: List[Dict[str, Any]] = []

        for case_report in report.case_reports:
            for rep_idx, res in enumerate(case_report.results, start=1):
                rows.append(
                    build_result_row(
                        run_id=report.run_id,
                        recorded_at=report.recorded_at,
                        device_id=report.device_id,
                        case_id=case_report.case_id,
                        result=res,
                        measurement_type=report.mode,
                        repetition_no=rep_idx,
                        config_version=report.config_version,
                        python_version=py_ver,
                        system_info=sys_info,
                    )
                )
        return rows
