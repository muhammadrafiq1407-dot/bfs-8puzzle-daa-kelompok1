"""Layanan aplikasi bersama yang dipakai oleh CLI dan GUI.

Seluruh penyelesaian, simulasi BFS, pengukuran, dan ekspor CSV melalui layanan
ini sehingga CLI dan GUI selalu memanggil implementasi BFS dan aturan metrik
yang identik tanpa library siap pakai (tanpa dataclasses atau uuid).
"""

from __future__ import annotations

from pathlib import Path
import time
from typing import Any, List, Optional, Sequence, Tuple

from algorithms.bfs import BreadthFirstSearchSolver, CancelCheckFn, ClockNsFn
from domain.puzzle import ValidationResult, parse_state_text, validate_state
from domain.search_models import (
    BFSStepEvent,
    ConfigurationError,
    SearchLimits,
    SearchResult,
)
from services.experiment import (
    ExperimentConfig,
    ExperimentRunner,
    ExperimentSuiteReport,
    ProgressCallbackFn,
    PuzzleCase,
    load_experiment_config,
    load_puzzle_cases,
)
from services.measurement import MODE_DEMO
from storage.csv_writer import (
    build_result_row,
    export_rows_to_csv,
    generate_run_id,
    utc_timestamp_iso,
)


def resolve_project_root() -> Path:
    """Menentukan direktori akar proyek secara dinamis tanpa path pribadi."""
    return Path(__file__).resolve().parent.parent


class ApplicationService:
    """Fasad layanan aplikasi 8-Puzzle BFS untuk CLI maupun GUI."""

    def __init__(
        self,
        project_root: Optional[Path] = None,
        config_path: Optional[Path] = None,
        cases_path: Optional[Path] = None,
        results_dir: Optional[Path] = None,
    ) -> None:
        self.project_root = (
            Path(project_root).resolve() if project_root is not None else resolve_project_root()
        )
        self.config_path = (
            Path(config_path)
            if config_path is not None
            else self.project_root / "config" / "experiment.json"
        )
        self.cases_path = (
            Path(cases_path)
            if cases_path is not None
            else self.project_root / "data" / "cases.json"
        )
        self.results_dir = (
            Path(results_dir)
            if results_dir is not None
            else self.project_root / "results"
        )

        self.config: ExperimentConfig = load_experiment_config(self.config_path)
        self.cases: Tuple[PuzzleCase, ...] = load_puzzle_cases(self.cases_path)
        self.active_limits: SearchLimits = self.config.limits
        self.active_device_id: str = self.config.default_device_id
        self.solver: BreadthFirstSearchSolver = BreadthFirstSearchSolver(
            goal_state=self.config.goal_state
        )
        self.experiment_runner: ExperimentRunner = ExperimentRunner(
            project_root=self.project_root,
            solver=self.solver,
            config=self.config,
        )

    def get_cases(self) -> Tuple[PuzzleCase, ...]:
        """Mengembalikan seluruh daftar kasus dari data/cases.json."""
        return self.cases

    def get_benchmark_default_cases(self) -> Tuple[PuzzleCase, ...]:
        """Mengembalikan daftar kasus bawaan untuk benchmark."""
        return tuple(c for c in self.cases if c.benchmark_default)

    def get_case_by_id(self, case_id: str) -> PuzzleCase:
        """Mencari satu kasus berdasarkan ID."""
        for case in self.cases:
            if case.id == case_id:
                return case
        raise ConfigurationError(f"Kasus dengan ID '{case_id}' tidak ditemukan.")

    def get_limits(self) -> SearchLimits:
        """Mengembalikan batas pencarian yang sedang aktif."""
        return self.active_limits

    def update_limits(
        self,
        max_seconds: Optional[float],
        max_states: Optional[int],
    ) -> SearchLimits:
        """Memperbarui batas pencarian aktif setelah validasi ketat."""
        new_limits = SearchLimits(max_seconds=max_seconds, max_states=max_states)
        self.active_limits = new_limits
        return self.active_limits

    def reset_limits_to_default(self) -> SearchLimits:
        """Mengembalikan batas pencarian aktif ke default config/experiment.json."""
        self.active_limits = self.config.limits
        return self.active_limits

    def set_device_id(self, device_id: str) -> str:
        """Memperbarui Device ID aktif (misalnya LOCAL_DEV, L1..L4, A1)."""
        cleaned = device_id.strip()
        if not cleaned:
            raise ConfigurationError("Device ID tidak boleh kosong.")
        self.active_device_id = cleaned
        return self.active_device_id

    @staticmethod
    def validate_raw_state(raw_state: Any) -> ValidationResult:
        """Memvalidasi state tuple/list."""
        return validate_state(raw_state)

    @staticmethod
    def parse_and_validate_text(text: str) -> ValidationResult:
        """Mengurai teks input pengguna dan memvalidasinya."""
        return parse_state_text(text)

    def solve_puzzle(
        self,
        raw_state: Any,
        limits: Optional[SearchLimits] = None,
        *,
        case_id: str = "MANUAL",
        should_cancel: Optional[CancelCheckFn] = None,
        clock_ns: ClockNsFn = time.perf_counter_ns,
    ) -> SearchResult:
        """Menjalankan penyelesaian BFS (mode demonstrasi/interaktif) dengan solver tunggal."""
        active_limits = limits if limits is not None else self.active_limits
        active_limits.validate()

        req_start = clock_ns()
        result = self.solver.solve(
            raw_start_state=raw_state,
            limits=active_limits,
            clock_ns=clock_ns,
            should_cancel=should_cancel,
            observer=None,
            case_id=case_id,
            measurement_mode=MODE_DEMO,
            record_elapsed=True,
        )
        total_req_ns = clock_ns() - req_start
        return result.with_updates(total_request_ns=total_req_ns)

    def simulate_bfs(
        self,
        raw_state: Any,
        limits: Optional[SearchLimits] = None,
        *,
        case_id: str = "MANUAL",
        max_recorded_steps: Optional[int] = None,
        frontier_preview_limit: Optional[int] = None,
        should_cancel: Optional[CancelCheckFn] = None,
        clock_ns: ClockNsFn = time.perf_counter_ns,
    ) -> SearchResult:
        """Menjalankan BFS yang sama sambil merekam jejak langkah untuk visualisasi simulasi."""
        active_limits = limits if limits is not None else self.active_limits
        active_limits.validate()

        step_cap = (
            self.config.max_recorded_steps
            if max_recorded_steps is None
            else max_recorded_steps
        )
        preview_cap = (
            self.config.frontier_preview_limit
            if frontier_preview_limit is None
            else frontier_preview_limit
        )
        if isinstance(step_cap, bool) or not isinstance(step_cap, int) or step_cap < 1:
            raise ConfigurationError("max_recorded_steps harus bilangan bulat >= 1.")

        events: List[BFSStepEvent] = []
        total_steps = 0
        truncated = False

        def record_step(event: BFSStepEvent) -> None:
            nonlocal total_steps, truncated
            total_steps += 1
            if len(events) < step_cap:
                events.append(event)
            else:
                truncated = True

        req_start = clock_ns()
        result = self.solver.solve(
            raw_start_state=raw_state,
            limits=active_limits,
            clock_ns=clock_ns,
            should_cancel=should_cancel,
            observer=record_step,
            frontier_preview_limit=preview_cap,
            case_id=case_id,
            measurement_mode=MODE_DEMO,
            record_elapsed=True,
        )
        total_req_ns = clock_ns() - req_start

        return result.with_updates(
            total_request_ns=total_req_ns,
            simulation_events=tuple(events),
            simulation_truncated=truncated,
            simulation_total_steps=total_steps,
        )

    def run_benchmark(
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
        """Menjalankan sesi pengukuran waktu atau memori formal."""
        active_limits = limits if limits is not None else self.active_limits
        active_device = device_id if device_id is not None else self.active_device_id
        return self.experiment_runner.run_suite(
            cases=cases,
            mode=mode,
            limits=active_limits,
            device_id=active_device,
            warmup_runs=warmup_runs,
            repetitions=repetitions,
            isolated_worker=isolated_worker,
            should_cancel=should_cancel,
            progress_callback=progress_callback,
            clock_ns=clock_ns,
        )

    def export_search_result(
        self,
        result: SearchResult,
        *,
        device_id: Optional[str] = None,
        output_dir: Optional[Path] = None,
        filename: Optional[str] = None,
    ) -> Path:
        """Mengekspor satu hasil pencarian interaktif ke CSV pada folder results/."""
        run_id = generate_run_id("SOLVE")
        recorded_at = utc_timestamp_iso()
        row = build_result_row(
            run_id=run_id,
            recorded_at=recorded_at,
            device_id=device_id or self.active_device_id,
            case_id=result.case_id,
            result=result,
            measurement_type=result.measurement_mode,
            repetition_no=1,
            config_version=self.config.config_version,
        )
        return export_rows_to_csv(
            rows=[row],
            output_dir=output_dir or self.results_dir,
            filename_prefix=f"solve_{result.case_id.lower()}",
            filename=filename,
        )

    def export_benchmark_report(
        self,
        report: ExperimentSuiteReport,
        *,
        output_dir: Optional[Path] = None,
        filename: Optional[str] = None,
    ) -> Path:
        """Mengekspor seluruh baris mentah hasil benchmark ke CSV pada folder results/."""
        rows = self.experiment_runner.build_csv_rows_from_report(report)
        return export_rows_to_csv(
            rows=rows,
            output_dir=output_dir or self.results_dir,
            filename_prefix=f"benchmark_{report.mode}_{report.device_id.lower()}",
            filename=filename,
        )
