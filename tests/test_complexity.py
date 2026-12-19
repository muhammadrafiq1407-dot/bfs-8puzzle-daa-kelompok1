"""Pengujian perhitungan kompleksitas teoritis BFS dan integrasi Tab 6 GUI."""

from __future__ import annotations

import unittest

from domain.puzzle import GOAL_STATE
from services.application import ApplicationService
from services.complexity import (
    average_branching_factor,
    compute_theoretical_complexity,
    format_bytes_human,
    geometric_sum_exact,
    puzzle_graph_stats,
)


class TestTheoreticalComplexity(unittest.TestCase):
    """Memverifikasi rumus matematis Big-O, Ω, Θ, Time, dan Space Complexity."""

    def setUp(self) -> None:
        self.service = ApplicationService()

    def test_puzzle_graph_stats_exact_values(self) -> None:
        # 2x2 (3-Puzzle): 4! = 24, V = 12, avg_b = 2.0, E = 12, 2E = 24
        s2 = puzzle_graph_stats(2)
        self.assertEqual(s2["total_permutations"], 24.0)
        self.assertEqual(s2["reachable_v"], 12.0)
        self.assertAlmostEqual(s2["avg_branching_factor"], 2.0)
        self.assertEqual(s2["undirected_edges_e"], 12.0)
        self.assertEqual(s2["directed_edges_2e"], 24.0)

        # 3x3 (8-Puzzle): 9! = 362880, V = 181440, avg_b = 8/3, E = 241920, 2E = 483840
        s3 = puzzle_graph_stats(3)
        self.assertEqual(s3["total_permutations"], 362880.0)
        self.assertEqual(s3["reachable_v"], 181440.0)
        self.assertAlmostEqual(s3["avg_branching_factor"], 8.0 / 3.0)
        self.assertAlmostEqual(s3["undirected_edges_e"], 241920.0)
        self.assertAlmostEqual(s3["directed_edges_2e"], 483840.0)

        # 4x4 (15-Puzzle): avg_b = 3.0
        self.assertAlmostEqual(average_branching_factor(4), 3.0)

    def test_geometric_sum_and_edge_cases(self) -> None:
        self.assertAlmostEqual(geometric_sum_exact(1.0, 5), 6.0)
        self.assertAlmostEqual(geometric_sum_exact(2.0, 0), 1.0)
        self.assertAlmostEqual(geometric_sum_exact(2.0, 3), 15.0)
        self.assertAlmostEqual(geometric_sum_exact(3.0, 2), 13.0)
        self.assertEqual(format_bytes_human(512), "512 B")
        self.assertIn("MiB", format_bytes_human(2 * 1024 * 1024))

    def test_report_for_goal_and_solved_case(self) -> None:
        res_goal = self.service.solve_puzzle(GOAL_STATE, case_id="C00_GOAL")
        rep_goal = compute_theoretical_complexity(
            board_dim=3,
            depth=0,
            start_state=GOAL_STATE,
            goal_state=GOAL_STATE,
            actual_result=res_goal,
        )
        self.assertIn("Θ(1)", rep_goal.big_theta_time)
        self.assertIn("Ω(1)", rep_goal.big_omega_time)
        self.assertIn("O(V + E)", rep_goal.big_o_time)

        c02 = self.service.get_case_by_id("C02_STEP2")
        res_c02 = self.service.solve_puzzle(c02.state, case_id=c02.id)
        rep_c02 = compute_theoretical_complexity(
            board_dim=3,
            depth=res_c02.metrics.solution_length or 0,
            start_state=c02.state,
            goal_state=GOAL_STATE,
            actual_result=res_c02,
        )
        self.assertIn("PERBANDINGAN AKTUAL BFS", rep_c02.explanation_text)
        self.assertTrue(rep_c02.within_budget_depth)
        self.assertGreaterEqual(len(rep_c02.component_rows), 7)

    def test_report_for_unsolvable_case_skips_bfs(self) -> None:
        c07 = self.service.get_case_by_id("C07_UNSOLVABLE")
        res_c07 = self.service.solve_puzzle(c07.state, case_id=c07.id)
        rep_c07 = compute_theoretical_complexity(
            board_dim=3,
            depth=0,
            start_state=c07.state,
            goal_state=GOAL_STATE,
            actual_result=res_c07,
        )
        self.assertIn("28 pasang", rep_c07.big_theta_time)
        self.assertIn("O(k)", rep_c07.big_o_space)

    def test_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            compute_theoretical_complexity(board_dim=1, depth=2)
        with self.assertRaises(ValueError):
            compute_theoretical_complexity(board_dim=3, branching_factor=0.5, depth=2)
        with self.assertRaises(ValueError):
            compute_theoretical_complexity(board_dim=3, depth=-1)
        with self.assertRaises(ValueError):
            compute_theoretical_complexity(board_dim=3, bytes_per_state=0)

    def test_gui_complexity_tab_integration(self) -> None:
        try:
            import tkinter as tk
            from ui.gui.app import BFSDesktopApp
        except ImportError:
            self.skipTest("Tkinter tidak tersedia pada lingkungan ini.")
            return

        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError:
            self.skipTest("Display GUI tidak tersedia pada lingkungan ini.")
            return

        try:
            gui = BFSDesktopApp(root, self.service)
            self.assertEqual(len(gui.notebook.tabs()), 6)
            gui.notebook.select(gui.tab_complexity)
            root.update()

            # Jalankan BFS nyata dari Tab 6 untuk papan aktif
            gui.tab_complexity.recalculate(run_bfs_if_board=True)
            root.update()
            self.assertIsNotNone(gui.tab_complexity._last_report)
            self.assertIn("O(V + E)", gui.tab_complexity.card_vars["bigo_time"].get())

            # Uji preset fleksibel 15-Puzzle (4x4)
            gui.tab_complexity._apply_preset(dim=4, d=20)
            root.update()
            self.assertEqual(gui.tab_complexity._last_report.board_dim, 4)
            self.assertEqual(gui.tab_complexity._last_report.depth, 20)

            # Uji preset 2x2
            gui.tab_complexity._apply_preset(dim=2, d=4)
            root.update()
            self.assertEqual(gui.tab_complexity._last_report.board_dim, 2)

            gui._on_close()
        except Exception:
            try:
                root.destroy()
            except Exception:
                pass
            raise


if __name__ == "__main__":
    unittest.main()
