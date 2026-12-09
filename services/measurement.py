"""Fasilitas pengukuran waktu, memori, dan perhitungan statistik manual.

Prinsip utama:
1. Mode pengukuran waktu memakai time.perf_counter_ns() pada inti BFS saja,
   dengan tracemalloc dalam keadaan NONAKTIF.
2. Mode pengukuran memori memakai sesi terpisah dengan tracemalloc yang mulai
   tepat sebelum pemanggilan inti BFS dan selalu dihentikan melalui finally.
3. Pengurutan data (Merge Sort), perhitungan nilai minimum, maksimum, rata-rata
   (mean), dan nilai tengah (median) diimplementasikan sendiri dari nol tanpa
   menggunakan library siap pakai seperti statistics atau dataclasses.
"""

from __future__ import annotations

import gc
import time
import tracemalloc
from typing import Any, Callable, Dict, List, Optional, Sequence, Union

from algorithms.bfs import BreadthFirstSearchSolver, ClockNsFn
from domain.puzzle import count_inversions, is_solvable, validate_state
from domain.search_models import (
    ConfigurationError,
    SearchLimits,
    SearchMetrics,
    SearchResult,
    SearchStatus,
)

MODE_DEMO = "demo"
MODE_TIME = "time"
MODE_MEMORY = "memory"
VALID_BENCHMARK_MODES = (MODE_TIME, MODE_MEMORY)

Number = Union[int, float]


def merge_sort_numbers(values: Sequence[Number]) -> List[Number]:
    """Mengurutkan daftar angka secara menaik menggunakan algoritma Merge Sort O(n log n)."""
    n = len(values)
    if n <= 1:
        return list(values)

    mid = n // 2
    left_sorted = merge_sort_numbers(values[:mid])
    right_sorted = merge_sort_numbers(values[mid:])

    merged: List[Number] = []
    i = 0
    j = 0
    len_left = len(left_sorted)
    len_right = len(right_sorted)

    while i < len_left and j < len_right:
        if left_sorted[i] <= right_sorted[j]:
            merged.append(left_sorted[i])
            i += 1
        else:
            merged.append(right_sorted[j])
            j += 1

    while i < len_left:
        merged.append(left_sorted[i])
        i += 1

    while j < len_right:
        merged.append(right_sorted[j])
        j += 1

    return merged


def compute_min_manual(values: Sequence[Number]) -> Number:
    """Mencari nilai terkecil secara manual melalui penelusuran linear O(n)."""
    if not values:
        raise ValueError("compute_min_manual membutuhkan minimal satu angka.")
    smallest = values[0]
    for item in values[1:]:
        if item < smallest:
            smallest = item
    return smallest


def compute_max_manual(values: Sequence[Number]) -> Number:
    """Mencari nilai terbesar secara manual melalui penelusuran linear O(n)."""
    if not values:
        raise ValueError("compute_max_manual membutuhkan minimal satu angka.")
    largest = values[0]
    for item in values[1:]:
        if item > largest:
            largest = item
    return largest


def compute_mean_manual(values: Sequence[Number]) -> float:
    """Menghitung rata-rata aritmetika (mean) secara manual dalam O(n)."""
    if not values:
        raise ValueError("compute_mean_manual membutuhkan minimal satu angka.")
    total = 0.0
    count = 0
    for item in values:
        total += float(item)
        count += 1
    return total / count


def compute_median_manual(values: Sequence[Number]) -> float:
    """Menghitung median secara manual setelah pengurutan Merge Sort."""
    if not values:
        raise ValueError("compute_median_manual membutuhkan minimal satu angka.")
    ordered = merge_sort_numbers(values)
    n = len(ordered)
    mid = n // 2
    if n % 2 == 1:
        return float(ordered[mid])
    return (float(ordered[mid - 1]) + float(ordered[mid])) / 2.0


def _validate_positive_int(name: str, value: int, minimum: int = 1) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ConfigurationError(
            f"Konfigurasi {name} tidak valid ({value!r}): harus bilangan bulat minimal {minimum}."
        )
    return value


def _precheck_start_state(
    solver: BreadthFirstSearchSolver,
    raw_start_state: Any,
    limits: SearchLimits,
    case_id: str,
    mode: str,
) -> Optional[SearchResult]:
    """Memvalidasi input dan inversi sebelum sesi pengukuran dimulai.

    Mengembalikan SearchResult langsung jika INVALID_INPUT atau UNSOLVABLE,
    atau None jika valid dan solvable sehingga siap masuk sesi pengukuran.
    """
    validation = validate_state(raw_start_state)
    if not validation.is_valid or validation.state is None:
        return SearchResult(
            status=SearchStatus.INVALID_INPUT,
            status_reason=validation.error_message or "Input state tidak valid.",
            start_state=None,
            goal_state=solver.goal_state,
            path=(),
            moves=(),
            metrics=SearchMetrics(
                discovered=0,
                checked=0,
                expanded=0,
                generated=0,
                max_frontier=0,
                solution_length=None,
                elapsed_ns=None,
                peak_bytes=None,
            ),
            limits=limits,
            bfs_executed=False,
            measurement_mode=mode,
            case_id=case_id,
        )

    start_state = validation.state
    if not is_solvable(start_state, solver.goal_state):
        inv = count_inversions(start_state)
        goal_inv = count_inversions(solver.goal_state)
        return SearchResult(
            status=SearchStatus.UNSOLVABLE,
            status_reason=(
                f"Puzzle tidak dapat diselesaikan berdasarkan pemeriksaan inversi sebelum BFS: "
                f"jumlah inversi state awal = {inv} (ganjil), sedangkan inversi goal = "
                f"{goal_inv} (genap). BFS tidak dijalankan."
            ),
            start_state=start_state,
            goal_state=solver.goal_state,
            path=(),
            moves=(),
            metrics=SearchMetrics(
                discovered=0,
                checked=0,
                expanded=0,
                generated=0,
                max_frontier=0,
                solution_length=None,
                elapsed_ns=None,
                peak_bytes=None,
            ),
            limits=limits,
            bfs_executed=False,
            measurement_mode=mode,
            case_id=case_id,
        )

    return None


def measure_time_runs(
    solver: BreadthFirstSearchSolver,
    raw_start_state: Any,
    limits: SearchLimits,
    *,
    warmup_runs: int = 2,
    timed_runs: int = 5,
    case_id: str = "MANUAL",
    clock_ns: ClockNsFn = time.perf_counter_ns,
) -> List[SearchResult]:
    """Menjalankan sesi pengukuran waktu formal tanpa tracemalloc dan tanpa observer.

    Interval waktu yang diukur adalah inti BFS (inisialisasi frontier dan
    records hingga rekonstruksi solusi dan persiapan SearchResult selesai).
    """
    limits.validate()
    _validate_positive_int("warmup_runs", warmup_runs, minimum=0)
    _validate_positive_int("timed_runs", timed_runs, minimum=1)

    precheck = _precheck_start_state(solver, raw_start_state, limits, case_id, MODE_TIME)
    if precheck is not None:
        return [precheck]

    start_state = tuple(raw_start_state)

    # Pastikan tracemalloc benar-benar nonaktif selama pengukuran waktu.
    if tracemalloc.is_tracing():
        tracemalloc.stop()

    for _ in range(warmup_runs):
        solver.solve_core(
            start_state=start_state,
            limits=limits,
            clock_ns=clock_ns,
            should_cancel=None,
            observer=None,
            case_id=case_id,
            measurement_mode=MODE_TIME,
            record_elapsed=True,
        )

    results: List[SearchResult] = []
    for _ in range(timed_runs):
        res = solver.solve_core(
            start_state=start_state,
            limits=limits,
            clock_ns=clock_ns,
            should_cancel=None,
            observer=None,
            case_id=case_id,
            measurement_mode=MODE_TIME,
            record_elapsed=True,
        )
        results.append(res)

    return results


def measure_memory_runs(
    solver: BreadthFirstSearchSolver,
    raw_start_state: Any,
    limits: SearchLimits,
    *,
    memory_runs: int = 3,
    case_id: str = "MANUAL",
    after_start_hook: Optional[Callable[[], None]] = None,
) -> List[SearchResult]:
    """Menjalankan sesi pengukuran puncak alokasi memori Python dengan tracemalloc.

    - Input dan konfigurasi disiapkan sebelum tracemalloc.start().
    - Tracing dimulai tepat sebelum pemanggilan inti BFS.
    - Puncak diambil setelah pencarian kembali, dan tracing selalu dihentikan di finally.
    - elapsed_ns ditetapkan None (NA) agar overhead tracemalloc tidak dianggap waktu formal.
    """
    limits.validate()
    _validate_positive_int("memory_runs", memory_runs, minimum=1)

    precheck = _precheck_start_state(
        solver, raw_start_state, limits, case_id, MODE_MEMORY
    )
    if precheck is not None:
        return [precheck]

    start_state = tuple(raw_start_state)
    results: List[SearchResult] = []

    for _ in range(memory_runs):
        if tracemalloc.is_tracing():
            tracemalloc.stop()
        gc.collect()
        tracemalloc.start()
        try:
            if after_start_hook is not None:
                after_start_hook()
            raw_res = solver.solve_core(
                start_state=start_state,
                limits=limits,
                should_cancel=None,
                observer=None,
                case_id=case_id,
                measurement_mode=MODE_MEMORY,
                record_elapsed=False,
            )
            _, peak_bytes = tracemalloc.get_traced_memory()
        finally:
            if tracemalloc.is_tracing():
                tracemalloc.stop()

        updated_metrics = raw_res.metrics.with_updates(
            elapsed_ns=None,
            peak_bytes=peak_bytes,
        )
        results.append(raw_res.with_updates(metrics=updated_metrics))

    return results


def summarize_measurements(
    results: Sequence[SearchResult],
    mode: str,
    memory_evaluation_budget_mib: Optional[float] = None,
) -> Dict[str, Any]:
    """Merangkum hasil pengukuran mentah tanpa mencampur SOLVED dengan run yang terhenti."""
    status_counts: Dict[str, int] = {}
    for res in results:
        key = res.status.value
        status_counts[key] = status_counts.get(key, 0) + 1

    solved_results = [r for r in results if r.status == SearchStatus.SOLVED]
    terminated_results = [r for r in results if r.status != SearchStatus.SOLVED]

    summary: Dict[str, Any] = {
        "mode": mode,
        "total_runs": len(results),
        "solved_runs": len(solved_results),
        "non_solved_runs": len(terminated_results),
        "status_counts": status_counts,
        "solution_length": (
            solved_results[0].metrics.solution_length if solved_results else None
        ),
        "discovered": results[0].metrics.discovered if results else 0,
        "checked": results[0].metrics.checked if results else 0,
        "expanded": results[0].metrics.expanded if results else 0,
        "generated": results[0].metrics.generated if results else 0,
        "max_frontier": results[0].metrics.max_frontier if results else 0,
    }

    if mode == MODE_TIME:
        solved_ns = [
            r.metrics.elapsed_ns
            for r in solved_results
            if r.metrics.elapsed_ns is not None
        ]
        if solved_ns:
            min_ns = int(compute_min_manual(solved_ns))
            med_ns = compute_median_manual(solved_ns)
            mean_ns = compute_mean_manual(solved_ns)
            max_ns = int(compute_max_manual(solved_ns))
            summary.update(
                {
                    "solved_min_ns": min_ns,
                    "solved_median_ns": med_ns,
                    "solved_mean_ns": mean_ns,
                    "solved_max_ns": max_ns,
                    "solved_min_ms": min_ns / 1_000_000.0,
                    "solved_median_ms": med_ns / 1_000_000.0,
                    "solved_mean_ms": mean_ns / 1_000_000.0,
                    "solved_max_ms": max_ns / 1_000_000.0,
                }
            )
        else:
            summary.update(
                {
                    "solved_min_ns": None,
                    "solved_median_ns": None,
                    "solved_mean_ns": None,
                    "solved_max_ns": None,
                    "solved_min_ms": None,
                    "solved_median_ms": None,
                    "solved_mean_ms": None,
                    "solved_max_ms": None,
                }
            )
    elif mode == MODE_MEMORY:
        solved_bytes = [
            r.metrics.peak_bytes
            for r in solved_results
            if r.metrics.peak_bytes is not None
        ]
        if solved_bytes:
            min_b = int(compute_min_manual(solved_bytes))
            med_b = compute_median_manual(solved_bytes)
            mean_b = compute_mean_manual(solved_bytes)
            max_b = int(compute_max_manual(solved_bytes))
            max_mib = max_b / 1_048_576.0
            within_budget: Optional[bool] = None
            if memory_evaluation_budget_mib is not None:
                within_budget = max_mib <= memory_evaluation_budget_mib
            summary.update(
                {
                    "solved_min_bytes": min_b,
                    "solved_median_bytes": med_b,
                    "solved_mean_bytes": mean_b,
                    "solved_max_bytes": max_b,
                    "solved_min_mib": min_b / 1_048_576.0,
                    "solved_median_mib": med_b / 1_048_576.0,
                    "solved_mean_mib": mean_b / 1_048_576.0,
                    "solved_max_mib": max_mib,
                    "memory_evaluation_budget_mib": memory_evaluation_budget_mib,
                    "within_memory_evaluation_budget": within_budget,
                }
            )
        else:
            summary.update(
                {
                    "solved_min_bytes": None,
                    "solved_median_bytes": None,
                    "solved_mean_bytes": None,
                    "solved_max_bytes": None,
                    "solved_min_mib": None,
                    "solved_median_mib": None,
                    "solved_mean_mib": None,
                    "solved_max_mib": None,
                    "memory_evaluation_budget_mib": memory_evaluation_budget_mib,
                    "within_memory_evaluation_budget": None,
                }
            )

    return summary
