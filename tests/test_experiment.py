"""Pengujian ExperimentRunner, proses worker terisolasi, dan ekspor/baca ulang CSV."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from domain.search_models import SearchStatus
from services.application import ApplicationService
from services.measurement import MODE_MEMORY, MODE_TIME
from storage.csv_writer import (
    CSV_FIELDNAMES,
    NA_VALUE,
    format_csv_line,
    parse_csv_records,
    read_csv_rows,
)


class TestExperimentAndCSV(unittest.TestCase):
    """Menguji benchmark worker terisolasi, pembatalan, dan integritas CSV."""

    def setUp(self) -> None:
        self.service = ApplicationService()

    def test_isolated_worker_time_and_csv_roundtrip(self) -> None:
        c2 = self.service.get_case_by_id("C02_STEP2")
        report = self.service.run_benchmark(
            cases=[c2],
            mode=MODE_TIME,
            device_id="LOCAL_DEV",
            warmup_runs=1,
            repetitions=3,
            isolated_worker=True,
        )
        self.assertFalse(report.cancelled)
        self.assertTrue(report.isolated_process)
        self.assertEqual(len(report.case_reports), 1)
        cr = report.case_reports[0]
        self.assertEqual(len(cr.results), 3)
        self.assertEqual(cr.summary["discovered"], 14)
        self.assertEqual(cr.summary["checked"], 7)
        self.assertEqual(cr.summary["max_frontier"], 8)

        with tempfile.TemporaryDirectory() as tmp:
            csv_path = self.service.export_benchmark_report(report, output_dir=Path(tmp))
            self.assertTrue(csv_path.exists())
            rows = read_csv_rows(csv_path)
            self.assertEqual(len(rows), 3)
            self.assertEqual(tuple(rows[0].keys()), CSV_FIELDNAMES)
            for idx, row in enumerate(rows, start=1):
                self.assertEqual(row["device_id"], "LOCAL_DEV")
                self.assertEqual(row["case_id"], "C02_STEP2")
                self.assertEqual(row["measurement_type"], MODE_TIME)
                self.assertEqual(row["repetition_no"], str(idx))
                self.assertEqual(row["status"], "SOLVED")
                self.assertEqual(row["solution_length"], "2")
                self.assertEqual(row["discovered"], "14")
                self.assertNotEqual(row["elapsed_ns"], NA_VALUE)
                self.assertEqual(row["peak_bytes"], NA_VALUE)
                self.assertEqual(row["peak_mib"], NA_VALUE)

    def test_isolated_worker_memory_and_csv_na_columns(self) -> None:
        c2 = self.service.get_case_by_id("C02_STEP2")
        c_unsolv = self.service.get_case_by_id("C07_UNSOLVABLE")
        report = self.service.run_benchmark(
            cases=[c2, c_unsolv],
            mode=MODE_MEMORY,
            device_id="LOCAL_DEV",
            repetitions=2,
            isolated_worker=True,
        )
        self.assertEqual(len(report.case_reports), 2)

        with tempfile.TemporaryDirectory() as tmp:
            csv_path = self.service.export_benchmark_report(report, output_dir=Path(tmp))
            rows = read_csv_rows(csv_path)
            # C02_STEP2 (2 runs) + C07_UNSOLVABLE (1 precheck row) = 3 rows
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[0]["case_id"], "C02_STEP2")
            self.assertEqual(rows[0]["elapsed_ns"], NA_VALUE)
            self.assertNotEqual(rows[0]["peak_bytes"], NA_VALUE)

            self.assertEqual(rows[2]["case_id"], "C07_UNSOLVABLE")
            self.assertEqual(rows[2]["status"], SearchStatus.UNSOLVABLE.value)
            self.assertEqual(rows[2]["solution_length"], NA_VALUE)
            self.assertEqual(rows[2]["elapsed_ns"], NA_VALUE)
            self.assertEqual(rows[2]["peak_bytes"], NA_VALUE)
            self.assertEqual(rows[2]["discovered"], "0")

    def test_benchmark_cancellation_before_start(self) -> None:
        c2 = self.service.get_case_by_id("C02_STEP2")
        report = self.service.run_benchmark(
            cases=[c2],
            mode=MODE_TIME,
            warmup_runs=1,
            repetitions=2,
            isolated_worker=False,
            should_cancel=lambda: True,
        )
        self.assertTrue(report.cancelled)
        self.assertEqual(len(report.case_reports), 0)

    def test_manual_csv_escaping_and_parsing_rfc4180(self) -> None:
        line1 = format_csv_line(["col_a", "col_b", "col_c"])
        line2 = format_csv_line(["normal", 'ada, koma dan "kutip"', "baris1\nbaris2"])
        parsed = parse_csv_records(line1 + "\r\n" + line2 + "\r\n")
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0], ["col_a", "col_b", "col_c"])
        self.assertEqual(parsed[1], ["normal", 'ada, koma dan "kutip"', "baris1\nbaris2"])


if __name__ == "__main__":
    unittest.main()
