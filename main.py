"""Titik masuk utama antarmuka CLI terminal untuk proyek BFS 8-Puzzle.

Jalankan tanpa argumen untuk membuka menu interaktif:
    python main.py

CLI ini sepenuhnya independen dari Tkinter dan menggunakan parser argumen baris
perintah yang ditulis sendiri secara manual (tanpa library argparse).
"""

from __future__ import annotations

import sys
from typing import List, Optional, Sequence

from domain.search_models import ConfigurationError, SearchStatus
from services.application import ApplicationService
from services.experiment import PuzzleCase
from services.measurement import MODE_MEMORY, MODE_TIME
from ui.console import ConsoleApp


class CLIOptions:
    """Hasil penguraian argumen baris perintah secara manual."""

    __slots__ = (
        "show_help",
        "no_color",
        "ascii_only",
        "case_id",
        "solve_text",
        "benchmark_mode",
        "device_id",
        "max_seconds",
        "max_states",
        "export_csv",
    )

    def __init__(self) -> None:
        self.show_help: bool = False
        self.no_color: bool = False
        self.ascii_only: bool = False
        self.case_id: Optional[str] = None
        self.solve_text: Optional[str] = None
        self.benchmark_mode: Optional[str] = None
        self.device_id: Optional[str] = None
        self.max_seconds: Optional[float] = None
        self.max_states: Optional[int] = None
        self.export_csv: bool = False


def format_cli_help() -> str:
    """Menyusun teks bantuan CLI sepenuhnya dalam Bahasa Indonesia."""
    return (
        "Penggunaan: python main.py [OPSI]\n\n"
        "Laboratorium Eksperimen BFS — 8-Puzzle (Antarmuka CLI Terminal).\n\n"
        "Opsi baris perintah:\n"
        "  -h, --help                Tampilkan panduan argumen ini lalu keluar.\n"
        "  --no-color                Nonaktifkan warna ANSI pada keluaran terminal.\n"
        "  --ascii                   Gunakan karakter ASCII murni untuk papan dan garis.\n"
        "  --case <ID>               Jalankan langsung satu kasus dari data/cases.json (mis. C02_STEP2).\n"
        "  --solve \"<9 ANGKA>\"       Jalankan langsung BFS pada teks state (mis. \"1 2 3 4 5 6 0 7 8\").\n"
        "  --benchmark <time|memory> Jalankan pengukuran formal headless ('time' atau 'memory').\n"
        "  --device <ID>             Tetapkan Device ID (default: LOCAL_DEV).\n"
        "  --max-seconds <ANGKA>     Override batas waktu pencarian dalam detik.\n"
        "  --max-states <BULAT>      Override batas jumlah state unik.\n"
        "  --export                  Ekspor hasil eksekusi non-interaktif ke folder results/ (CSV).\n"
    )


def parse_cli_args(argv: Optional[Sequence[str]] = None) -> CLIOptions:
    """Mengurai daftar argumen baris perintah secara manual tanpa library argparse."""
    tokens = list(sys.argv[1:] if argv is None else argv)
    opts = CLIOptions()
    i = 0
    total = len(tokens)

    def _require_value(flag: str, idx: int) -> str:
        if idx + 1 >= total:
            raise ConfigurationError(f"Opsi '{flag}' membutuhkan satu nilai argumen.")
        return tokens[idx + 1]

    while i < total:
        arg = tokens[i]
        if arg in ("-h", "--help"):
            opts.show_help = True
            i += 1
        elif arg == "--no-color":
            opts.no_color = True
            i += 1
        elif arg == "--ascii":
            opts.ascii_only = True
            i += 1
        elif arg == "--export":
            opts.export_csv = True
            i += 1
        elif arg == "--case":
            opts.case_id = _require_value(arg, i)
            i += 2
        elif arg == "--solve":
            opts.solve_text = _require_value(arg, i)
            i += 2
        elif arg == "--benchmark":
            val = _require_value(arg, i).strip().lower()
            if val not in (MODE_TIME, MODE_MEMORY):
                raise ConfigurationError(
                    f"Nilai --benchmark tidak valid ({val!r}): pilih '{MODE_TIME}' atau '{MODE_MEMORY}'."
                )
            opts.benchmark_mode = val
            i += 2
        elif arg == "--device":
            opts.device_id = _require_value(arg, i)
            i += 2
        elif arg == "--max-seconds":
            raw_sec = _require_value(arg, i).strip()
            try:
                opts.max_seconds = float(raw_sec)
            except ValueError as exc:
                raise ConfigurationError(
                    f"Nilai --max-seconds ('{raw_sec}') bukan angka yang valid."
                ) from exc
            i += 2
        elif arg == "--max-states":
            raw_st = _require_value(arg, i).strip()
            if "." in raw_st or raw_st.lower() in ("true", "false"):
                raise ConfigurationError(
                    f"Nilai --max-states ('{raw_st}') harus berupa bilangan bulat."
                )
            try:
                opts.max_states = int(raw_st)
            except ValueError as exc:
                raise ConfigurationError(
                    f"Nilai --max-states ('{raw_st}') bukan bilangan bulat yang valid."
                ) from exc
            i += 2
        else:
            raise ConfigurationError(
                f"Argumen baris perintah tidak dikenali: '{arg}'. Gunakan --help untuk daftar opsi."
            )

    return opts


def main(argv: Optional[List[str]] = None) -> int:
    try:
        args = parse_cli_args(argv)
    except ConfigurationError as exc:
        sys.stderr.write(f"[ARGUMEN TIDAK VALID] {exc}\n")
        return 2

    if args.show_help:
        sys.stdout.write(format_cli_help())
        return 0

    try:
        service = ApplicationService()
        if args.device_id is not None:
            service.set_device_id(args.device_id)
        if args.max_seconds is not None or args.max_states is not None:
            current = service.get_limits()
            service.update_limits(
                max_seconds=(
                    args.max_seconds
                    if args.max_seconds is not None
                    else current.max_seconds
                ),
                max_states=(
                    args.max_states
                    if args.max_states is not None
                    else current.max_states
                ),
            )
    except ConfigurationError as exc:
        sys.stderr.write(f"[KESALAHAN KONFIGURASI] {exc}\n")
        return 2

    app = ConsoleApp(service, no_color=args.no_color, ascii_only=args.ascii_only)

    # Mode non-interaktif: benchmark headless
    if args.benchmark_mode is not None:
        try:
            if args.case_id is not None:
                cases = [service.get_case_by_id(args.case_id)]
            elif args.solve_text is not None:
                val = service.parse_and_validate_text(args.solve_text)
                if not val.is_valid or val.state is None:
                    sys.stderr.write(f"[INPUT SALAH] {val.error_message}\n")
                    return 1
                cases = [
                    PuzzleCase(
                        id="CLI_MANUAL",
                        name="Input Manual CLI",
                        state=val.state,
                        purpose="Input argumen --solve",
                        expected_status="SOLVED",
                        expected_solution_length=None,
                        optimality_proof="",
                    )
                ]
            else:
                cases = list(service.get_benchmark_default_cases())

            report = service.run_benchmark(cases=cases, mode=args.benchmark_mode)
            app.render_benchmark_report(report)
            if args.export_csv:
                csv_path = service.export_benchmark_report(report)
                sys.stdout.write(f"File CSV tersimpan di: {csv_path}\n")
            return 0
        except (ConfigurationError, RuntimeError) as exc:
            sys.stderr.write(f"[GAGAL] {exc}\n")
            return 2

    # Mode non-interaktif: solve satu kasus atau state teks
    if args.case_id is not None or args.solve_text is not None:
        try:
            if args.case_id is not None:
                case = service.get_case_by_id(args.case_id)
                result = service.solve_puzzle(case.state, case_id=case.id)
            else:
                assert args.solve_text is not None
                val = service.parse_and_validate_text(args.solve_text)
                if not val.is_valid or val.state is None:
                    invalid_base = service.solve_puzzle([], case_id="CLI_MANUAL")
                    result = invalid_base.with_updates(
                        status=SearchStatus.INVALID_INPUT,
                        status_reason=val.error_message or invalid_base.status_reason,
                    )
                else:
                    result = service.solve_puzzle(val.state, case_id="CLI_MANUAL")

            app.render_search_result(result)
            if args.export_csv:
                csv_path = service.export_search_result(result)
                sys.stdout.write(f"File CSV tersimpan di: {csv_path}\n")
            return 0 if result.status != SearchStatus.INVALID_INPUT else 1
        except ConfigurationError as exc:
            sys.stderr.write(f"[KESALAHAN KONFIGURASI] {exc}\n")
            return 2

    # Mode default: CLI interaktif lengkap
    return app.run()


if __name__ == "__main__":
    raise SystemExit(main())
