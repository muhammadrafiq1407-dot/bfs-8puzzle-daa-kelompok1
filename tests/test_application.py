"""Pengujian layanan aplikasi, konsistensi CLI/GUI, error JSON, dan kemandirian CLI tanpa Tkinter."""

from __future__ import annotations

import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from domain.search_models import ConfigurationError, SearchStatus
import main
from services.application import ApplicationService, resolve_project_root
from ui.console import ConsoleApp


class TestApplicationAndCLI(unittest.TestCase):
    """Menguji ApplicationService, konsistensi hasil, dan ketahanan CLI."""

    def setUp(self) -> None:
        self.service = ApplicationService()

    def test_all_dataset_cases_match_expectations(self) -> None:
        for case in self.service.get_cases():
            with self.subTest(case_id=case.id):
                res = self.service.solve_puzzle(case.state, case_id=case.id)
                self.assertEqual(res.status.value, case.expected_status)
                self.assertEqual(res.metrics.solution_length, case.expected_solution_length)

    def test_solve_and_simulation_metrics_identical(self) -> None:
        case = self.service.get_case_by_id("C02_STEP2")
        res_solve = self.service.solve_puzzle(case.state, case_id=case.id)
        res_sim = self.service.simulate_bfs(case.state, case_id=case.id)

        self.assertEqual(res_solve.status, res_sim.status)
        self.assertEqual(res_solve.moves, res_sim.moves)
        self.assertEqual(res_solve.path, res_sim.path)
        self.assertEqual(res_solve.metrics.discovered, res_sim.metrics.discovered)
        self.assertEqual(res_solve.metrics.checked, res_sim.metrics.checked)
        self.assertEqual(res_solve.metrics.expanded, res_sim.metrics.expanded)
        self.assertEqual(res_solve.metrics.generated, res_sim.metrics.generated)
        self.assertEqual(res_solve.metrics.max_frontier, res_sim.metrics.max_frontier)
        self.assertEqual(len(res_sim.simulation_events), 7)
        self.assertFalse(res_sim.simulation_truncated)

    def test_cli_runs_without_tkinter(self) -> None:
        """Membuktikan CLI berjalan bersih bahkan ketika modul tkinter diblokir."""
        project_root = resolve_project_root()
        code = (
            "import sys\n"
            "sys.modules['tkinter'] = None\n"
            "sys.modules['tkinter.ttk'] = None\n"
            "import main\n"
            "rc = main.main(['--case', 'C02_STEP2', '--no-color', '--ascii'])\n"
            "assert rc == 0, f'exit code {rc}'\n"
            "assert 'ui.gui' not in sys.modules\n"
        )
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f"stderr={proc.stderr}\nstdout={proc.stdout}")
        self.assertIn("Terpecahkan (SOLVED)", proc.stdout)
        self.assertIn("14", proc.stdout)
        self.assertIn("18", proc.stdout)

    def test_cli_invalid_manual_input_does_not_crash_and_allows_retry(self) -> None:
        """Input salah pada menu 3 menampilkan penyebab, contoh, lalu menerima percobaan ulang."""
        answers = iter(
            [
                "3",  # masuk menu manual
                "1 2 3 a 5 6 7 8 0",  # input salah (huruf)
                "y",  # coba lagi
                "1 2 3 4 5 6 0 7 8",  # input benar
                "",  # pause
                "4",  # selesaikan dengan BFS
                "0",  # kembali dari post-solve
                "0",  # keluar
            ]
        )
        buffer = io.StringIO()
        cli = ConsoleApp(
            self.service,
            no_color=True,
            ascii_only=True,
            input_fn=lambda _prompt: next(answers, "0"),
            output_stream=buffer,
        )
        exit_code = cli.run()
        output = buffer.getvalue()

        self.assertEqual(exit_code, 0)
        self.assertIn("[INPUT SALAH]", output)
        self.assertIn("Contoh input yang benar", output)
        self.assertIn("[VALID]", output)
        self.assertIsNotNone(cli.last_result)
        assert cli.last_result is not None
        self.assertEqual(cli.last_result.status, SearchStatus.SOLVED)
        self.assertEqual(cli.last_result.metrics.discovered, 14)

    def test_cli_row_by_row_input_and_animation_playback(self) -> None:
        """Mode panduan per baris ('b') dan pemutar animasi ('o') berjalan lancar."""
        answers = iter(
            [
                "3",  # menu buat/ketik soal
                "b",  # panduan per baris
                "1 2 3",
                "4 5 6",
                "_ 7 8",  # pakai '_' untuk kotak kosong
                "",
                "4",  # selesaikan dengan BFS
                "1",  # buka pemutar langkah/animasi
                "o",  # putar animasi otomatis
                "",  # selesai pause animasi
                "0",  # kembali dari pemutar langkah
                "0",  # kembali ke beranda
                "0",  # keluar
            ]
        )
        buffer = io.StringIO()
        cli = ConsoleApp(
            self.service,
            no_color=True,
            ascii_only=True,
            input_fn=lambda _prompt: next(answers, "0"),
            output_stream=buffer,
        )
        exit_code = cli.run()
        output = buffer.getvalue()
        self.assertEqual(exit_code, 0)
        self.assertIn("BAGIAN 1", output)
        self.assertIn("BAGIAN 2", output)
        self.assertIn("Animasi selesai", output)

    def test_corrupted_json_raises_configuration_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_cfg = Path(tmp) / "experiment.json"
            bad_cfg.write_text("{json rusak", encoding="utf-8")
            with self.assertRaises(ConfigurationError):
                ApplicationService(config_path=bad_cfg)

            bad_cases = Path(tmp) / "cases.json"
            bad_cases.write_text('{"cases": []}', encoding="utf-8")
            with self.assertRaises(ConfigurationError):
                ApplicationService(cases_path=bad_cases)

    def test_manual_cli_arg_parser(self) -> None:
        opts = main.parse_cli_args(
            [
                "--no-color",
                "--ascii",
                "--case",
                "C02_STEP2",
                "--device",
                "LOCAL_DEV",
                "--max-seconds",
                "12.5",
                "--max-states",
                "500",
                "--export",
            ]
        )
        self.assertTrue(opts.no_color)
        self.assertTrue(opts.ascii_only)
        self.assertEqual(opts.case_id, "C02_STEP2")
        self.assertEqual(opts.device_id, "LOCAL_DEV")
        self.assertAlmostEqual(opts.max_seconds or 0.0, 12.5)
        self.assertEqual(opts.max_states, 500)
        self.assertTrue(opts.export_csv)

        with self.assertRaises(ConfigurationError):
            main.parse_cli_args(["--opsi-tidak-ada"])
        with self.assertRaises(ConfigurationError):
            main.parse_cli_args(["--benchmark", "invalid_mode"])

    def test_cli_and_gui_service_consistency(self) -> None:
        """Memverifikasi CLI dan GUI (jika Tk tersedia) menghasilkan solusi & metrik identik."""
        case = self.service.get_case_by_id("C02_STEP2")
        cli_result = self.service.solve_puzzle(case.state, case_id=case.id)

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
            gui._on_run_bfs_clicked()
            for _ in range(50):
                root.update()
                if not gui._job_running and gui._last_result is not None:
                    break
                root.after(20)
            self.assertIsNotNone(gui._last_result)
            assert gui._last_result is not None
            self.assertEqual(gui._last_result.status, cli_result.status)
            self.assertEqual(gui._last_result.moves, cli_result.moves)
            self.assertEqual(gui._last_result.path, cli_result.path)
            self.assertEqual(gui._last_result.metrics.discovered, cli_result.metrics.discovered)
            self.assertEqual(gui._last_result.metrics.checked, cli_result.metrics.checked)
            self.assertEqual(gui._last_result.metrics.expanded, cli_result.metrics.expanded)
            self.assertEqual(gui._last_result.metrics.generated, cli_result.metrics.generated)
            self.assertEqual(gui._last_result.metrics.max_frontier, cli_result.metrics.max_frontier)

            # Uji animasi langkah berikutnya dan klik-geser ubin di GUI
            gui._playback_next()
            root.update()
            self.assertEqual(gui._playback_index, 1)
            gui._on_scramble_clicked()
            root.update()
            gui._on_close()
        except Exception:
            try:
                root.destroy()
            except Exception:
                pass
            raise


if __name__ == "__main__":
    unittest.main()
