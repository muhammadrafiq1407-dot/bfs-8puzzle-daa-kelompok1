"""Pengujian fasilitas pengukuran waktu dan memori BFS secara terpisah."""

from __future__ import annotations

import tracemalloc
import unittest

from algorithms.bfs import BreadthFirstSearchSolver
from domain.puzzle import GOAL_STATE
from domain.search_models import SearchLimits, SearchMetrics, SearchResult, SearchStatus
from services.measurement import (
    MODE_MEMORY,
    MODE_TIME,
    compute_max_manual,
    compute_mean_manual,
    compute_median_manual,
    compute_min_manual,
    measure_memory_runs,
    measure_time_runs,
    merge_sort_numbers,
    summarize_measurements,
)


class StepClock:
    """Jam deterministik untuk memverifikasi pengukuran waktu tanpa bergantung kecepatan CPU."""

    def __init__(self, increment_ns: int = 100_000) -> None:
        self.t = 0
        self.inc = increment_ns

    def __call__(self) -> int:
        val = self.t
        self.t += self.inc
        return val


class TestMeasurement(unittest.TestCase):
    """Menguji aturan pengukuran waktu, tracemalloc, dan ringkasan statistik."""

    def setUp(self) -> None:
        self.solver = BreadthFirstSearchSolver(goal_state=GOAL_STATE)
        self.two_step = (1, 2, 3, 4, 5, 6, 0, 7, 8)
        self.limits = SearchLimits(max_seconds=10.0, max_states=100_000)

    def tearDown(self) -> None:
        if tracemalloc.is_tracing():
            tracemalloc.stop()

    def test_time_measurement_disables_tracemalloc_and_excludes_warmup(self) -> None:
        tracemalloc.start()
        try:
            clock = StepClock(increment_ns=250_000)
            results = measure_time_runs(
                solver=self.solver,
                raw_start_state=self.two_step,
                limits=self.limits,
                warmup_runs=2,
                timed_runs=4,
                case_id="C02_STEP2",
                clock_ns=clock,
            )
            self.assertFalse(tracemalloc.is_tracing())
            self.assertEqual(len(results), 4)
            for r in results:
                self.assertEqual(r.status, SearchStatus.SOLVED)
                self.assertIsNotNone(r.metrics.elapsed_ns)
                self.assertIsNone(r.metrics.peak_bytes)
                self.assertEqual(r.metrics.discovered, 14)
        finally:
            if tracemalloc.is_tracing():
                tracemalloc.stop()

    def test_memory_measurement_records_peak_and_clears_elapsed(self) -> None:
        results = measure_memory_runs(
            solver=self.solver,
            raw_start_state=self.two_step,
            limits=self.limits,
            memory_runs=2,
            case_id="C02_STEP2",
        )
        self.assertFalse(tracemalloc.is_tracing())
        self.assertEqual(len(results), 2)
        for r in results:
            self.assertEqual(r.status, SearchStatus.SOLVED)
            self.assertIsNone(r.metrics.elapsed_ns)
            self.assertIsNotNone(r.metrics.peak_bytes)
            assert r.metrics.peak_bytes is not None
            self.assertGreater(r.metrics.peak_bytes, 0)

    def test_memory_tracing_always_stopped_on_exception(self) -> None:
        def boom() -> None:
            raise RuntimeError("Simulasi kegagalan di tengah pengukuran memori")

        with self.assertRaises(RuntimeError):
            measure_memory_runs(
                solver=self.solver,
                raw_start_state=self.two_step,
                limits=self.limits,
                memory_runs=1,
                after_start_hook=boom,
            )
        self.assertFalse(tracemalloc.is_tracing())

    def test_unsolvable_not_measured_as_zero_ms(self) -> None:
        unsolvable = (1, 2, 3, 4, 5, 6, 8, 7, 0)
        res_t = measure_time_runs(
            self.solver, unsolvable, self.limits, warmup_runs=2, timed_runs=3
        )
        self.assertEqual(len(res_t), 1)
        self.assertFalse(res_t[0].bfs_executed)
        self.assertIsNone(res_t[0].metrics.elapsed_ns)
        self.assertIsNone(res_t[0].metrics.peak_bytes)

    def test_summary_never_mixes_solved_with_terminated_runs(self) -> None:
        solved_a = SearchResult(
            status=SearchStatus.SOLVED,
            status_reason="OK",
            start_state=self.two_step,
            goal_state=GOAL_STATE,
            path=(self.two_step, GOAL_STATE),
            moves=("RIGHT",),
            metrics=SearchMetrics(
                discovered=14, checked=7, expanded=6, generated=18,
                max_frontier=8, solution_length=2, elapsed_ns=1_000_000, peak_bytes=None,
            ),
            limits=self.limits,
            bfs_executed=True,
            measurement_mode=MODE_TIME,
        )
        solved_b = SearchResult(
            status=SearchStatus.SOLVED,
            status_reason="OK",
            start_state=self.two_step,
            goal_state=GOAL_STATE,
            path=(self.two_step, GOAL_STATE),
            moves=("RIGHT",),
            metrics=SearchMetrics(
                discovered=14, checked=7, expanded=6, generated=18,
                max_frontier=8, solution_length=2, elapsed_ns=3_000_000, peak_bytes=None,
            ),
            limits=self.limits,
            bfs_executed=True,
            measurement_mode=MODE_TIME,
        )
        stopped = SearchResult(
            status=SearchStatus.TIME_LIMIT,
            status_reason="Batas waktu",
            start_state=self.two_step,
            goal_state=GOAL_STATE,
            path=(),
            moves=(),
            metrics=SearchMetrics(
                discovered=5, checked=3, expanded=3, generated=8,
                max_frontier=4, solution_length=None, elapsed_ns=999_000_000, peak_bytes=None,
            ),
            limits=self.limits,
            bfs_executed=True,
            measurement_mode=MODE_TIME,
        )

        summary = summarize_measurements([solved_a, solved_b, stopped], mode=MODE_TIME)
        self.assertEqual(summary["total_runs"], 3)
        self.assertEqual(summary["solved_runs"], 2)
        self.assertEqual(summary["non_solved_runs"], 1)
        # Median dan mean harus hanya dari 1 ms dan 3 ms -> 2 ms, bukan tercemar 999 ms!
        self.assertAlmostEqual(summary["solved_median_ms"], 2.0, places=6)
        self.assertAlmostEqual(summary["solved_mean_ms"], 2.0, places=6)

    def test_manual_sorting_and_statistics_helpers(self) -> None:
        raw_odd = [40, 10, 50, 20, 30]
        self.assertEqual(merge_sort_numbers(raw_odd), [10, 20, 30, 40, 50])
        self.assertEqual(compute_min_manual(raw_odd), 10)
        self.assertEqual(compute_max_manual(raw_odd), 50)
        self.assertAlmostEqual(compute_mean_manual(raw_odd), 30.0)
        self.assertAlmostEqual(compute_median_manual(raw_odd), 30.0)

        raw_even = [100, 10, 30, 20]
        self.assertAlmostEqual(compute_median_manual(raw_even), 25.0)
        self.assertAlmostEqual(compute_mean_manual(raw_even), 40.0)


if __name__ == "__main__":
    unittest.main()
