#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
uji_semua.py — runner otomatis eksperimen UAS DAA 8-Puzzle BFS Kelompok 1.

File ini mengintegrasikan API project yang ada:
- ApplicationService / BreadthFirstSearchSolver untuk correctness dan constraint.
- ExperimentRunner.run_suite + services.benchmark_worker untuk benchmark formal.
Tidak mengubah algoritma atau file project lainnya.
"""
from __future__ import annotations

import csv
import datetime as dt
import os
import platform
import statistics
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from algorithms.bfs import BreadthFirstSearchSolver
from domain.puzzle import count_inversions, validate_state, verify_solution
from domain.search_models import SearchLimits
from services.application import ApplicationService
from services.measurement import MODE_MEMORY, MODE_TIME

GOAL = (1, 2, 3, 4, 5, 6, 7, 8, 0)
MOVE_ORDER = ("UP", "DOWN", "LEFT", "RIGHT")
WARMUPS = 2
TIME_REPETITIONS = 5
MEMORY_REPETITIONS = 5
MEMORY_BUDGET_MIB = 256.0

DEVICES: Dict[str, Dict[str, Any]] = {
    "L1": {"member_name": "M. Ronald Albert", "device_model": "Lenovo IdeaPad 3 14ARE05 (81W3)",
           "processor": "AMD Ryzen 3 4300U", "physical_cores": 4, "logical_threads": 4, "ram_gb": 12,
           "operating_system": "Windows 11 Home Single Language", "execution_environment": "VS Code"},
    "L2": {"member_name": "Shelfia Rahmadani", "device_model": "ASUS Gaming V16 V3607VUd",
           "processor": "Intel Core 7 240H", "physical_cores": 10, "logical_threads": 16, "ram_gb": 16,
           "operating_system": "Windows 11 Home Single Language", "execution_environment": "VS Code"},
    "L3": {"member_name": "Rafli Putra Armansyah", "device_model": "MSI Thin 15 B12UC",
           "processor": "Intel Core i7-12650H", "physical_cores": 10, "logical_threads": 16, "ram_gb": 24,
           "operating_system": "Windows 11 Home Single Language", "execution_environment": "VS Code"},
    "L4": {"member_name": "Muhammad Rafiq Al-ghifari", "device_model": "Lenovo IdeaPad Slim 3 14IRH10",
           "processor": "Intel Core i7-13620H", "physical_cores": 10, "logical_threads": 16, "ram_gb": 16,
           "operating_system": "Windows 11 26H2", "execution_environment": "VS Code"},
    "A1": {"member_name": "Fatimah Azzahra", "device_model": "realme C75 RMX3941",
           "processor": "MediaTek Helio G92 Max", "physical_cores": 8, "logical_threads": 8, "ram_gb": 8,
           "operating_system": "Android 15", "execution_environment": "Termux"},
    "LOCAL_DEV": {"member_name": "Pengujian Lokal (Internal)", "device_model": platform.node() or "Local Device",
                  "processor": platform.processor() or "NA", "physical_cores": "NA",
                  "logical_threads": os.cpu_count() or "NA", "ram_gb": "NA",
                  "operating_system": f"{platform.system()} {platform.release()}",
                  "execution_environment": "Python CLI (internal test)"},
}
SHORT_NAMES = {"L1": "Ronald", "L2": "Shelfia", "L3": "Rafli", "L4": "Rafiq", "A1": "Fatimah", "LOCAL_DEV": "LocalDev"}

FIELDS = [
    "session_id", "run_id", "recorded_at", "device_id", "member_name", "device_model",
    "processor", "physical_cores", "logical_threads", "ram_gb", "operating_system",
    "python_version", "execution_environment", "config_version", "phase", "case_id",
    "case_name", "scenario_id", "start_state", "goal_state", "inversion_count", "move_order",
    "expected_status", "expected_solution_length", "measurement_type", "repetition_no",
    "warmup_runs", "max_seconds", "max_states", "memory_budget_mib", "status",
    "status_reason", "validation_result", "bfs_executed", "solution_length", "discovered",
    "checked", "expanded", "generated", "max_frontier", "solution_moves", "elapsed_ns",
    "elapsed_ms", "peak_bytes", "peak_mib", "within_memory_budget", "mean_time_ms",
    "median_time_ms", "min_time_ms", "max_time_ms", "std_time_ms", "mean_memory_mib",
    "median_memory_mib", "min_memory_mib", "max_memory_mib", "std_memory_mib",
]

def _choose_device() -> str:
    if len(sys.argv) > 1:
        selected = sys.argv[1].strip().upper()
    else:
        print("Pilih ID perangkat:")
        for key, data in DEVICES.items():
            print(f"  {key} - {data['member_name']}")
        selected = input("Masukkan ID perangkat: ").strip().upper()
    if selected not in DEVICES:
        raise ValueError(f"ID perangkat tidak valid: {selected!r}. Pilihan: {', '.join(DEVICES)}")
    return selected

def _make_output_dir(device_id: str) -> Path:
    if device_id == "A1":
        downloads = Path.home() / "storage" / "downloads"
        try:
            downloads.mkdir(parents=True, exist_ok=True)
            probe = downloads / ".uji_semua_write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            return downloads
        except OSError:
            pass
    result_dir = ROOT / "results"
    result_dir.mkdir(parents=True, exist_ok=True)
    return result_dir

def _case_map(app: ApplicationService):
    return {case.id: case for case in app.get_cases()}

def _metrics(result):
    m = result.metrics
    return {
        "status": result.status.value,
        "status_reason": result.status_reason or "",
        "bfs_executed": result.bfs_executed,
        "solution_length": m.solution_length if m.solution_length is not None else "NA",
        "discovered": m.discovered,
        "checked": m.checked,
        "expanded": m.expanded,
        "generated": m.generated,
        "max_frontier": m.max_frontier,
        "solution_moves": " ".join(result.moves) if result.moves else ("(kosong)" if result.status.value == "SOLVED" else "NA"),
        "elapsed_ns": m.elapsed_ns if m.elapsed_ns is not None else "NA",
        "elapsed_ms": m.elapsed_ms if m.elapsed_ms is not None else "NA",
        "peak_bytes": m.peak_bytes if m.peak_bytes is not None else "NA",
        "peak_mib": m.peak_mib if m.peak_mib is not None else "NA",
    }

def _sample_stats(values: List[float]):
    if not values:
        return [None] * 5
    return [
        statistics.mean(values),
        statistics.median(values),
        min(values),
        max(values),
        statistics.stdev(values) if len(values) >= 2 else 0.0,
    ]

def _base_row(meta, session_id, config_version, phase, case, run_id=None):
    state_validation = validate_state(case.state)
    inversions = count_inversions(state_validation.state) if state_validation.is_valid and state_validation.state else "NA"
    expected_len = case.expected_solution_length if case.expected_solution_length is not None else "NA"
    row = {field: "NA" for field in FIELDS}
    row.update({
        "session_id": session_id,
        "run_id": run_id or str(uuid.uuid4()),
        "recorded_at": dt.datetime.now().astimezone().isoformat(),
        **meta,
        "python_version": platform.python_version(),
        "config_version": config_version,
        "phase": phase,
        "case_id": case.id,
        "case_name": case.name,
        "scenario_id": "NA",
        "start_state": str(tuple(case.state)),
        "goal_state": str(GOAL),
        "inversion_count": inversions,
        "move_order": ",".join(MOVE_ORDER),
        "expected_status": case.expected_status,
        "expected_solution_length": expected_len,
        "warmup_runs": 0,
        "memory_budget_mib": MEMORY_BUDGET_MIB,
        "status": "ERROR",
        "status_reason": "Belum dijalankan",
        "validation_result": "NA",
        "bfs_executed": False,
    })
    return row

def _apply_result(row, result):
    row.update(_metrics(result))
    row["bfs_executed"] = result.bfs_executed
    row["status"] = result.status.value

def _safe_value(value):
    return "NA" if value is None else value

def _apply_summary(row, stats, prefix):
    names = ("mean", "median", "min", "max", "std")
    for name, value in zip(names, stats):
        row[f"{name}_{prefix}"] = _safe_value(value)

def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    with path.open("x", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

def main() -> int:
    print("=" * 60)
    print("       UAS DESAIN DAN ANALISIS ALGORITMA")
    print("           BFS 8-PUZZLE | KELOMPOK 1")
    print("=" * 60)
    try:
        device_id = _choose_device()
        meta = {"device_id": device_id, **DEVICES[device_id]}
        app = ApplicationService(project_root=ROOT)
        app.set_device_id(device_id)
        cases = _case_map(app)
    except Exception as exc:
        print(f"Persiapan gagal: {type(exc).__name__}: {exc}")
        return 2

    required_ids = [f"C{i:02d}_" for i in range(9)]
    ordered_ids = list(cases)
    correctness_ids = ["C00_GOAL", "C01_STEP1", "C02_STEP2", "C03_STEP4",
                       "C04_STEP8", "C05_STEP12", "C06_STEP16",
                       "C07_UNSOLVABLE", "C08_INVALID_DUP"]
    benchmark_ids = correctness_ids[:7]
    missing = [cid for cid in correctness_ids if cid not in cases]
    if missing:
        print("Dataset tidak lengkap. Kasus hilang:", ", ".join(missing))
        return 2

    session_id = str(uuid.uuid4())
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = _make_output_dir(device_id)
    filename_base = f"BFS_{device_id}_{SHORT_NAMES[device_id]}_{stamp}"
    output_path = output_dir / f"{filename_base}.csv"
    suffix = 1
    while output_path.exists():
        output_path = output_dir / f"{filename_base}_{suffix}.csv"
        suffix += 1
    config_version = app.config.config_version
    unlimited = SearchLimits(max_seconds=None, max_states=None)
    rows: List[Dict[str, Any]] = []

    print(f"Anggota       : {meta['member_name']}")
    print(f"Device ID     : {device_id}")
    print(f"Perangkat     : {meta['device_model']}")
    print(f"Python        : {platform.python_version()}")
    print(f"OS aktual     : {platform.system()} {platform.release()}")
    print("Konfigurasi   : BFS 3x3 | FIFO | UP, DOWN, LEFT, RIGHT")
    print("Batas utama   : tanpa batas waktu/state | warm-up 2 | repetisi 5")
    print(f"Config        : {config_version}")

    # 1. Correctness test: gunakan service/solver resmi dan verifier project.
    print("\n[1/4] CORRECTNESS TESTING")
    solver = BreadthFirstSearchSolver(goal_state=app.config.goal_state)
    for cid in correctness_ids:
        case = cases[cid]
        row = _base_row(meta, session_id, config_version, "CORRECTNESS", case)
        try:
            result = solver.solve(case.state, limits=unlimited, case_id=case.id, measurement_mode="correctness")
            _apply_result(row, result)
            passed = result.status.value == case.expected_status
            if case.expected_solution_length is not None:
                passed = passed and result.metrics.solution_length == case.expected_solution_length
            validation_note = "Status dan panjang solusi sesuai."
            if result.status.value == "SOLVED":
                valid, validation_note = verify_solution(
                    tuple(case.state), tuple(app.config.goal_state), result.path, result.moves
                )
                passed = passed and valid
            row["validation_result"] = "PASS" if passed else "FAIL"
            row["status_reason"] = validation_note if passed else (
                f"Expected {case.expected_status}/{case.expected_solution_length}; "
                f"actual {result.status.value}/{result.metrics.solution_length}. {validation_note}"
            )
        except Exception as exc:
            row["status"] = "ERROR"
            row["status_reason"] = f"{type(exc).__name__}: {exc}"
            row["validation_result"] = "FAIL"
        rows.append(row)
        print(f"  {cid}: {row['validation_result']} ({row['status']})")

    # 2. Benchmark waktu: ExperimentRunner memanggil isolated worker yang tersedia.
    print("\n[2/4] TIME BENCHMARK")
    for cid in benchmark_ids:
        case = cases[cid]
        case_rows = []
        try:
            report = app.run_benchmark(
                [case], MODE_TIME, limits=unlimited, device_id=device_id,
                warmup_runs=WARMUPS, repetitions=TIME_REPETITIONS, isolated_worker=True,
            )
            case_report = report.case_reports[0]
            solved_times = []
            for rep, result in enumerate(case_report.results, 1):
                row = _base_row(meta, session_id, config_version, "TIME_BENCHMARK", case, report.run_id)
                row.update(measurement_type="TIME", repetition_no=rep, warmup_runs=WARMUPS,
                           max_seconds="NA", max_states="NA")
                _apply_result(row, result)
                row["elapsed_ns"] = _safe_value(result.metrics.elapsed_ns)
                row["elapsed_ms"] = _safe_value(result.metrics.elapsed_ms)
                if result.status.value == "SOLVED" and result.metrics.elapsed_ms is not None:
                    solved_times.append(result.metrics.elapsed_ms)
                case_rows.append(row)
            stats = _sample_stats(solved_times)
            for row in case_rows:
                _apply_summary(row, stats, "time_ms")
        except Exception as exc:
            for rep in range(1, TIME_REPETITIONS + 1):
                row = _base_row(meta, session_id, config_version, "TIME_BENCHMARK", case)
                row.update(measurement_type="TIME", repetition_no=rep, warmup_runs=WARMUPS)
                row["status_reason"] = f"{type(exc).__name__}: {exc}"
                case_rows.append(row)
        rows.extend(case_rows)
        successful = sum(1 for r in case_rows if r["status"] == "SOLVED")
        print(f"  {cid}: {successful}/{TIME_REPETITIONS} pengulangan SOLVED")

    # 3. Benchmark memori: sesi worker terpisah dari benchmark waktu.
    print("\n[3/4] MEMORY BENCHMARK")
    for cid in benchmark_ids:
        case = cases[cid]
        case_rows = []
        try:
            report = app.run_benchmark(
                [case], MODE_MEMORY, limits=unlimited, device_id=device_id,
                warmup_runs=0, repetitions=MEMORY_REPETITIONS, isolated_worker=True,
            )
            case_report = report.case_reports[0]
            solved_memory = []
            for rep, result in enumerate(case_report.results, 1):
                row = _base_row(meta, session_id, config_version, "MEMORY_BENCHMARK", case, report.run_id)
                row.update(measurement_type="MEMORY", repetition_no=rep, warmup_runs=0)
                _apply_result(row, result)
                peak_bytes = result.metrics.peak_bytes
                peak_mib = result.metrics.peak_mib
                row["peak_bytes"] = _safe_value(peak_bytes)
                row["peak_mib"] = _safe_value(peak_mib)
                row["within_memory_budget"] = (peak_mib <= MEMORY_BUDGET_MIB) if peak_mib is not None else "NA"
                if result.status.value == "SOLVED" and peak_mib is not None:
                    solved_memory.append(peak_mib)
                case_rows.append(row)
            stats = _sample_stats(solved_memory)
            for row in case_rows:
                _apply_summary(row, stats, "memory_mib")
        except Exception as exc:
            for rep in range(1, MEMORY_REPETITIONS + 1):
                row = _base_row(meta, session_id, config_version, "MEMORY_BENCHMARK", case)
                row.update(measurement_type="MEMORY", repetition_no=rep, warmup_runs=0)
                row["status_reason"] = f"{type(exc).__name__}: {exc}"
                case_rows.append(row)
        rows.extend(case_rows)
        successful = sum(1 for r in case_rows if r["status"] == "SOLVED")
        print(f"  {cid}: {successful}/{MEMORY_REPETITIONS} pengukuran SOLVED")

    # 4. Constraint analysis pada C06, satu pemanggilan per skenario.
    print("\n[4/4] CONSTRAINT ANALYSIS")
    scenarios = [
        ("S1", None, None), ("S2", None, 10), ("S3", None, 100),
        ("S4", None, 1000), ("S5", None, 10000),
        ("S6", 0.001, None), ("S7", 0.01, None),
        ("S8", 0.1, None), ("S9", 1.0, None),
    ]
    case = cases["C06_STEP16"]
    for scenario_id, max_seconds, max_states in scenarios:
        row = _base_row(meta, session_id, config_version, "CONSTRAINT_ANALYSIS", case)
        row.update(scenario_id=scenario_id, measurement_type="CONSTRAINT",
                   max_seconds=max_seconds if max_seconds is not None else "NA",
                   max_states=max_states if max_states is not None else "NA")
        try:
            limits = SearchLimits(max_seconds=max_seconds, max_states=max_states)
            result = solver.solve(case.state, limits=limits, case_id=case.id, measurement_mode="constraint")
            _apply_result(row, result)
            row["elapsed_ns"] = _safe_value(result.metrics.elapsed_ns)
            row["elapsed_ms"] = _safe_value(result.metrics.elapsed_ms)
        except Exception as exc:
            row["status"] = "ERROR"
            row["status_reason"] = f"{type(exc).__name__}: {exc}"
        rows.append(row)
        print(f"  {scenario_id}: {row['status']}")

    if len(rows) != 88:
        print(f"PERINGATAN: jumlah data {len(rows)}, target spesifikasi 88.")
    try:
        _write_csv(output_path, rows)
    except Exception as exc:
        print(f"Gagal menulis CSV: {type(exc).__name__}: {exc}")
        return 3

    pass_count = sum(1 for row in rows if row["validation_result"] == "PASS")
    fail_count = sum(1 for row in rows if row["validation_result"] == "FAIL" or row["status"] == "ERROR")
    error_count = sum(1 for row in rows if row["status"] == "ERROR")
    print("\n" + "=" * 60)
    print("                 PENGUJIAN SELESAI")
    print("=" * 60)
    print("Validasi        : 9")
    print("Waktu           : 35")
    print("Memori          : 35")
    print("Constraint      : 9")
    print(f"Total data      : {len(rows)}")
    print("Total file CSV  : 1")
    print(f"Validasi PASS   : {pass_count}")
    print(f"Perlu diperiksa : {fail_count} (ERROR: {error_count})")
    print(f"Lokasi file     : {output_path.resolve()}")
    print("=" * 60)
    if len(rows) == 88:
        print("Struktur data sesuai target 88 baris eksperimen.")
    print("Hasil hanya berasal dari eksekusi aktual; ERROR tetap dicatat apa adanya.")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nPengujian dihentikan oleh pengguna.")
        raise SystemExit(130)
