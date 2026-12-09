"""Pengujian kebenaran inti algoritma BFS, metrik, batas, pembatalan, dan statelessness."""

from __future__ import annotations

import unittest

from algorithms.bfs import BreadthFirstSearchSolver
from domain.puzzle import GOAL_STATE, verify_solution
from domain.search_models import ConfigurationError, SearchLimits, SearchStatus


class DeterministicClock:
    """Jam nanodetik tiruan yang dapat diinjeksi untuk uji batas waktu deterministik."""

    def __init__(self, step_ns: int) -> None:
        self._now = 0
        self._step = step_ns

    def __call__(self) -> int:
        val = self._now
        self._now += self._step
        return val


class TestBreadthFirstSearch(unittest.TestCase):
    """Menguji seluruh kontrak implementasi BFS pada 8-Puzzle."""

    def setUp(self) -> None:
        self.solver = BreadthFirstSearchSolver(goal_state=GOAL_STATE)

    def test_case_a_already_goal(self) -> None:
        res = self.solver.solve(GOAL_STATE)
        self.assertEqual(res.status, SearchStatus.SOLVED)
        self.assertTrue(res.bfs_executed)
        self.assertEqual(res.metrics.solution_length, 0)
        self.assertEqual(len(res.path), 1)
        self.assertEqual(res.path[0], GOAL_STATE)
        self.assertEqual(res.moves, ())
        self.assertEqual(res.metrics.discovered, 1)
        self.assertEqual(res.metrics.checked, 1)
        self.assertEqual(res.metrics.expanded, 0)
        self.assertEqual(res.metrics.generated, 0)
        self.assertEqual(res.metrics.max_frontier, 1)
        self.assertIsNotNone(res.metrics.elapsed_ns)

    def test_case_b_one_step(self) -> None:
        start = (1, 2, 3, 4, 5, 6, 7, 0, 8)
        res = self.solver.solve(start)
        self.assertEqual(res.status, SearchStatus.SOLVED)
        self.assertEqual(res.metrics.solution_length, 1)
        self.assertEqual(res.moves, ("RIGHT",))
        ok, msg = verify_solution(start, GOAL_STATE, res.path, res.moves)
        self.assertTrue(ok, msg)

    def test_case_c_two_steps_exact_metrics(self) -> None:
        start = (1, 2, 3, 4, 5, 6, 0, 7, 8)
        res = self.solver.solve(start)
        self.assertEqual(res.status, SearchStatus.SOLVED)
        self.assertEqual(res.metrics.solution_length, 2)
        self.assertEqual(res.moves, ("RIGHT", "RIGHT"))
        self.assertEqual(len(res.path), 3)
        self.assertEqual(res.path[-1], GOAL_STATE)
        self.assertEqual(res.metrics.discovered, 14)
        self.assertEqual(res.metrics.checked, 7)
        self.assertEqual(res.metrics.expanded, 6)
        self.assertEqual(res.metrics.generated, 18)
        self.assertEqual(res.metrics.max_frontier, 8)
        ok, msg = verify_solution(start, GOAL_STATE, res.path, res.moves)
        self.assertTrue(ok, msg)

    def test_case_d_four_steps(self) -> None:
        start = (1, 2, 3, 5, 0, 6, 4, 7, 8)
        res = self.solver.solve(start)
        self.assertEqual(res.status, SearchStatus.SOLVED)
        self.assertEqual(res.metrics.solution_length, 4)
        self.assertEqual(res.moves, ("LEFT", "DOWN", "RIGHT", "RIGHT"))
        self.assertEqual(len(res.path), 5)
        self.assertEqual(res.path[-1], GOAL_STATE)
        ok, msg = verify_solution(start, GOAL_STATE, res.path, res.moves)
        self.assertTrue(ok, msg)

    def test_case_e_unsolvable_by_inversions_skips_bfs(self) -> None:
        start = (1, 2, 3, 4, 5, 6, 8, 7, 0)
        res = self.solver.solve(start)
        self.assertEqual(res.status, SearchStatus.UNSOLVABLE)
        self.assertFalse(res.bfs_executed)
        self.assertIn("inversi", res.status_reason.lower())
        self.assertEqual(res.metrics.discovered, 0)
        self.assertEqual(res.metrics.checked, 0)
        self.assertEqual(res.metrics.expanded, 0)
        self.assertEqual(res.metrics.generated, 0)
        self.assertEqual(res.metrics.max_frontier, 0)
        self.assertIsNone(res.metrics.solution_length)
        self.assertIsNone(res.metrics.elapsed_ns)
        self.assertEqual(res.path, ())
        self.assertEqual(res.moves, ())

    def test_case_f_invalid_input_skips_bfs(self) -> None:
        for bad in [(1, 2, 3), (True, 2, 3, 4, 5, 6, 7, 8, 0), (1, 2, 3, 4, 5, 6, 7, 7, 0)]:
            res = self.solver.solve(bad)
            self.assertEqual(res.status, SearchStatus.INVALID_INPUT)
            self.assertFalse(res.bfs_executed)
            self.assertEqual(res.metrics.discovered, 0)
            self.assertEqual(res.metrics.checked, 0)
            self.assertIsNone(res.metrics.solution_length)
            self.assertIsNone(res.metrics.elapsed_ns)
            self.assertEqual(res.path, ())
            self.assertEqual(res.moves, ())

    def test_case_g_state_limit_semantics(self) -> None:
        # 2-step case dengan max_states=1 -> STATE_LIMIT, discovered <= 1
        two_step = (1, 2, 3, 4, 5, 6, 0, 7, 8)
        res = self.solver.solve(two_step, limits=SearchLimits(max_seconds=None, max_states=1))
        self.assertEqual(res.status, SearchStatus.STATE_LIMIT)
        self.assertTrue(res.bfs_executed)
        self.assertLessEqual(res.metrics.discovered, 1)
        self.assertEqual(res.metrics.discovered, 1)
        self.assertIsNone(res.metrics.solution_length)
        self.assertEqual(res.path, ())
        self.assertEqual(res.moves, ())

        # Goal state dengan max_states=1 tetap SOLVED (karena tidak menambah state baru)
        res_goal = self.solver.solve(
            GOAL_STATE, limits=SearchLimits(max_seconds=None, max_states=1)
        )
        self.assertEqual(res_goal.status, SearchStatus.SOLVED)
        self.assertEqual(res_goal.metrics.discovered, 1)
        self.assertEqual(res_goal.metrics.solution_length, 0)

        # Goal sudah masuk antrean (discovered=7) namun belum di-dequeue saat state ke-8 ditolak -> STATE_LIMIT, bukan SOLVED!
        res_enqueued_goal = self.solver.solve(
            two_step, limits=SearchLimits(max_seconds=None, max_states=7)
        )
        self.assertEqual(res_enqueued_goal.status, SearchStatus.STATE_LIMIT)
        self.assertEqual(res_enqueued_goal.metrics.discovered, 7)
        self.assertIsNone(res_enqueued_goal.metrics.solution_length)
        self.assertEqual(res_enqueued_goal.path, ())

    def test_case_h_time_limit_deterministic_clock(self) -> None:
        two_step = (1, 2, 3, 4, 5, 6, 0, 7, 8)
        # Setiap panggilan clock maju 2_000_000 ns (2 ms); batas 0.005 s (5 ms) -> pasti berhenti deterministik
        fake_clock = DeterministicClock(step_ns=2_000_000)
        res = self.solver.solve(
            two_step,
            limits=SearchLimits(max_seconds=0.005, max_states=None),
            clock_ns=fake_clock,
        )
        self.assertEqual(res.status, SearchStatus.TIME_LIMIT)
        self.assertTrue(res.bfs_executed)
        self.assertIsNone(res.metrics.solution_length)
        self.assertEqual(res.path, ())
        self.assertEqual(res.moves, ())

    def test_cancellation_status_not_unsolvable(self) -> None:
        two_step = (1, 2, 3, 4, 5, 6, 0, 7, 8)
        calls = {"n": 0}

        def cancel_after_three() -> bool:
            calls["n"] += 1
            return calls["n"] >= 3

        res = self.solver.solve(two_step, should_cancel=cancel_after_three)
        self.assertEqual(res.status, SearchStatus.CANCELLED)
        self.assertNotEqual(res.status, SearchStatus.UNSOLVABLE)
        self.assertEqual(res.status_reason, "Pencarian dibatalkan pengguna.")
        self.assertIsNone(res.metrics.solution_length)
        self.assertEqual(res.path, ())

    def test_limits_configuration_validation(self) -> None:
        invalid_limits = [
            (None, 0),
            (None, -3),
            (None, True),
            (None, 1.5),
            (0.0, None),
            (-2.0, None),
            (float("nan"), None),
            (float("inf"), None),
            (float("-inf"), None),
            (True, None),
        ]
        for max_sec, max_st in invalid_limits:
            with self.subTest(max_sec=max_sec, max_st=max_st):
                with self.assertRaises(ConfigurationError):
                    SearchLimits(max_seconds=max_sec, max_states=max_st)

    def test_solver_reuse_no_state_leakage(self) -> None:
        # Gunakan SATU objek solver secara berurutan pada kasus berbeda
        r1 = self.solver.solve((1, 2, 3, 5, 0, 6, 4, 7, 8))
        r2 = self.solver.solve((1, 2, 3, 4, 5, 6, 0, 7, 8))
        r3 = self.solver.solve(GOAL_STATE)
        r4 = self.solver.solve((1, 2, 3, 4, 5, 6, 0, 7, 8))

        self.assertEqual(r1.metrics.solution_length, 4)
        self.assertEqual(r2.metrics.discovered, 14)
        self.assertEqual(r2.metrics.checked, 7)
        self.assertEqual(r3.metrics.discovered, 1)
        self.assertEqual(r3.metrics.checked, 1)
        self.assertEqual(r4.metrics.discovered, 14)
        self.assertEqual(r4.metrics.checked, 7)
        self.assertEqual(r4.metrics.expanded, 6)
        self.assertEqual(r4.metrics.generated, 18)
        self.assertEqual(r4.metrics.max_frontier, 8)


if __name__ == "__main__":
    unittest.main()
