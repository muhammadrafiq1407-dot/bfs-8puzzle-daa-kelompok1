"""Layanan aplikasi, pengukuran, perhitungan statistik manual, dan orkestrasi eksperimen.

Catatan: modul ini sengaja tidak mengimpor modul GUI agar CLI dan worker
pengukuran tetap dapat berjalan tanpa Tkinter.
"""

from services.application import ApplicationService, resolve_project_root
from services.experiment import (
    CaseBenchmarkReport,
    ExperimentConfig,
    ExperimentRunner,
    ExperimentSuiteReport,
    PuzzleCase,
    load_experiment_config,
    load_puzzle_cases,
)
from services.measurement import (
    MODE_DEMO,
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

__all__ = [
    "ApplicationService",
    "resolve_project_root",
    "CaseBenchmarkReport",
    "ExperimentConfig",
    "ExperimentRunner",
    "ExperimentSuiteReport",
    "PuzzleCase",
    "load_experiment_config",
    "load_puzzle_cases",
    "MODE_DEMO",
    "MODE_MEMORY",
    "MODE_TIME",
    "compute_max_manual",
    "compute_mean_manual",
    "compute_median_manual",
    "compute_min_manual",
    "measure_memory_runs",
    "measure_time_runs",
    "merge_sort_numbers",
    "summarize_measurements",
]
