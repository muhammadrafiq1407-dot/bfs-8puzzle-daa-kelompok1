"""Titik masuk antarmuka GUI desktop (Tkinter + ttk) untuk Laboratorium BFS 8-Puzzle.

Jalankan pada laptop dengan:
    python main_gui.py

Jika Tkinter tidak tersedia (misalnya pada perangkat Android/Termux atau
instalasi Python tanpa dukungan Tk), tampilkan pesan penanganan yang jelas
dan arahkan pengguna ke CLI (python main.py).
"""

from __future__ import annotations

import sys

from domain.search_models import ConfigurationError
from services.application import ApplicationService


def main() -> int:
    try:
        import tkinter as tk  # noqa: F401
    except ImportError:
        sys.stderr.write(
            "[TKINTER TIDAK TERSEDIA]\n"
            "Modul Tkinter tidak ditemukan pada instalasi Python ini.\n"
            "- Jangan gunakan 'pip install tkinter' karena Tkinter adalah bagian\n"
            "  dari instalasi sistem Python (bukan paket PyPI).\n"
            "- Pada Windows: jalankan ulang installer resmi Python dan centang opsi 'tcl/tk and IDLE'.\n"
            "- Pada Ubuntu/Debian Linux: pasang melalui package manager (sudo apt install python3-tk).\n"
            "- Pada Android (Termux): gunakan antarmuka terminal CLI dengan 'python main.py'.\n"
        )
        return 1

    try:
        service = ApplicationService()
    except ConfigurationError as exc:
        sys.stderr.write(f"[KESALAHAN KONFIGURASI] {exc}\n")
        return 2

    try:
        from ui.gui.app import launch_gui

        return launch_gui(service)
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(
            f"[GAGAL MEMBUKA GUI] {type(exc).__name__}: {exc}\n"
            "Jika perangkat tidak memiliki display grafis (headless), gunakan CLI: python main.py\n"
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
