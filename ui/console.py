"""Antarmuka CLI terminal untuk Laboratorium Eksperimen BFS — 8-Puzzle.

Dirancang agar:
1. Mudah dipahami oleh orang awam (menu dikelompokkan rapi, input fleksibel
   1 baris / rapat / per baris / acak, serta istilah teknis disertai arti singkat).
2. Tetap memenuhi seluruh standar akademik UAS Desain dan Analisis Algoritma.
3. Memiliki fitur pemutar animasi langkah solusi di terminal yang tidak pernah
   mencemari pengukuran waktu inti BFS.
4. Tetap terbaca bersih pada terminal tanpa warna, redirect file, maupun layar
   sempit Android (Termux), serta berjalan penuh tanpa Tkinter.
"""

from __future__ import annotations

import os
import sys
import time
from typing import Callable, List, Optional, Sequence, TextIO, Tuple

from domain.puzzle import (
    GOAL_STATE,
    MOVE_ORDER,
    count_inversions,
    describe_move_effect,
    find_moved_tile,
    format_board_ascii,
    format_board_unicode,
    format_move_id,
    format_state_inline,
    is_solvable,
    scramble_from_goal,
    validate_state,
)
from domain.search_models import (
    ConfigurationError,
    STATUS_LABELS_ID,
    SearchResult,
    SearchStatus,
)
from services.application import ApplicationService
from services.experiment import ExperimentSuiteReport, PuzzleCase
from services.measurement import MODE_MEMORY, MODE_TIME


# =====================================================================
# 1. DETEKSI KEMAMPUAN TERMINAL & TEMA VISUAL CLI
# =====================================================================


def _detect_color_support(stream: TextIO, force_no_color: bool) -> bool:
    """Mendeteksi dukungan warna ANSI secara aman (otomatis mati saat redirect ke file)."""
    if force_no_color or os.environ.get("NO_COLOR"):
        return False
    if not hasattr(stream, "isatty") or not stream.isatty():
        return False
    if os.name == "nt":
        return bool(
            os.environ.get("WT_SESSION")
            or os.environ.get("TERM_PROGRAM")
            or os.environ.get("ANSICON")
            or os.environ.get("ConEmuANSI") == "ON"
            or os.environ.get("TERM")
        )
    term = os.environ.get("TERM", "")
    return term != "" and term.lower() != "dumb"


def _detect_unicode_support(stream: TextIO, force_ascii: bool) -> bool:
    """Mendeteksi apakah encoding terminal mendukung garis bingkai Unicode."""
    if force_ascii:
        return False
    encoding = getattr(stream, "encoding", None) or "utf-8"
    try:
        "╔═╗║╚╝┌─┬┐│├┼┤└┴┘·►█░".encode(encoding)
        return True
    except (UnicodeEncodeError, LookupError):
        return False


class TerminalTheme:
    """Pengatur warna lembut, bingkai bagian, papan visual, dan fallback ASCII."""

    def __init__(
        self,
        *,
        stream: TextIO = sys.stdout,
        no_color: bool = False,
        ascii_only: bool = False,
    ) -> None:
        self.stream = stream
        self.use_color = _detect_color_support(stream, no_color)
        self.use_unicode = _detect_unicode_support(stream, ascii_only)

    @property
    def width(self) -> int:
        raw_cols = os.environ.get("COLUMNS", "").strip()
        cols = int(raw_cols) if raw_cols.isdigit() else 76
        if cols < 46:
            return 46
        if cols > 78:
            return 78
        return cols

    def _wrap(self, code: str, text: str) -> str:
        if not self.use_color:
            return text
        return f"\033[{code}m{text}\033[0m"

    def title(self, text: str) -> str:
        return self._wrap("1;34", text)

    def accent(self, text: str) -> str:
        return self._wrap("1;36", text)

    def success(self, text: str) -> str:
        return self._wrap("1;32", text)

    def warning(self, text: str) -> str:
        return self._wrap("1;33", text)

    def error(self, text: str) -> str:
        return self._wrap("1;31", text)

    def muted(self, text: str) -> str:
        return self._wrap("2", text)

    def bold(self, text: str) -> str:
        return self._wrap("1", text)

    def rule(self, heavy: bool = False) -> str:
        ch = ("═" if heavy else "─") if self.use_unicode else ("=" if heavy else "-")
        return ch * self.width

    def section_title(self, label: str) -> str:
        marker = "▸" if self.use_unicode else ">"
        return self.accent(f"  {marker} {label}")

    def progress_bar(self, current: int, total: int, bar_width: int = 18) -> str:
        if total <= 0:
            filled = bar_width
        else:
            filled = int((current * bar_width) / total)
        if filled < 0:
            filled = 0
        if filled > bar_width:
            filled = bar_width
        fill_ch = "█" if self.use_unicode else "#"
        empty_ch = "░" if self.use_unicode else "."
        bar = (fill_ch * filled) + (empty_ch * (bar_width - filled))
        return f"[{bar}]"

    def format_board(
        self,
        state: Sequence[int],
        *,
        highlight_tile: Optional[int] = None,
    ) -> str:
        if self.use_unicode:
            raw = format_board_unicode(state, highlight_tile=highlight_tile)
        else:
            raw = format_board_ascii(state, highlight_tile=highlight_tile)

        if highlight_tile is not None and self.use_color:
            tag = f"[{highlight_tile}]"
            raw = raw.replace(tag, self.warning(tag))
        return raw

    def banner_box(self, main_title: str, sub_title: str, page_name: Optional[str] = None) -> str:
        inner_w = self.width - 2
        if self.use_unicode:
            tl, tr, bl, br, hz, vt = "╔", "╗", "╚", "╝", "═", "║"
        else:
            tl, tr, bl, br, hz, vt = "+", "+", "+", "+", "=", "|"

        lines = [self.title(f"{tl}{hz * inner_w}{tr}")]
        t1 = f" {main_title}"[:inner_w]
        lines.append(
            self.title(vt) + self.bold(f"{t1:<{inner_w}}") + self.title(vt)
        )
        t2 = f" {sub_title}"[:inner_w]
        lines.append(
            self.title(vt) + self.muted(f"{t2:<{inner_w}}") + self.title(vt)
        )
        if page_name:
            t3 = f" Halaman: {page_name}"[:inner_w]
            lines.append(
                self.title(vt) + self.accent(f"{t3:<{inner_w}}") + self.title(vt)
            )
        lines.append(self.title(f"{bl}{hz * inner_w}{br}"))
        return "\n".join(lines)

    def status_badge(self, status: SearchStatus) -> str:
        label = STATUS_LABELS_ID.get(status, status.value)
        if status == SearchStatus.SOLVED:
            return self.success(f"[BERHASIL] {label}")
        if status in (
            SearchStatus.TIME_LIMIT,
            SearchStatus.STATE_LIMIT,
            SearchStatus.CANCELLED,
        ):
            return self.warning(f"[DIHENTIKAN] {label}")
        return self.error(f"[TIDAK DAPAT DISELESAIKAN / INPUT SALAH] {label}")


# =====================================================================
# 2. APLIKASI TERMINAL INTERAKTIF (LABORATORIUM BFS 8-PUZZLE)
# =====================================================================


class ConsoleApp:
    """Aplikasi terminal interaktif yang ramah pemula dan lengkap untuk UAS DAA."""

    def __init__(
        self,
        service: ApplicationService,
        *,
        no_color: bool = False,
        ascii_only: bool = False,
        input_fn: Callable[[str], str] = input,
        output_stream: TextIO = sys.stdout,
    ) -> None:
        self.service = service
        self.input_fn = input_fn
        self.out = output_stream
        self.theme = TerminalTheme(
            stream=output_stream,
            no_color=no_color,
            ascii_only=ascii_only,
        )

        default_case = self._find_default_case()
        self.current_case_id: str = default_case.id
        self.current_case_name: str = default_case.name
        self.current_state_raw: Tuple[object, ...] = default_case.state
        self.last_result: Optional[SearchResult] = None
        self.last_simulation: Optional[SearchResult] = None
        self.last_benchmark: Optional[ExperimentSuiteReport] = None
        self._scramble_counter: int = 1

    # -----------------------------------------------------------------
    # Utilitas I/O & Tata Letak Dasar
    # -----------------------------------------------------------------
    def _find_default_case(self) -> PuzzleCase:
        for case in self.service.get_cases():
            if case.id == "C02_STEP2":
                return case
        return self.service.get_cases()[0]

    def _println(self, text: str = "") -> None:
        self.out.write(f"{text}\n")
        self.out.flush()

    def _ask(self, prompt: str) -> str:
        self.out.write(prompt)
        self.out.flush()
        try:
            return self.input_fn("")
        except EOFError:
            return "0"

    def _pause(self, message: str = "  Tekan [Enter] untuk melanjutkan...") -> None:
        try:
            self._ask(self.theme.muted(message))
        except KeyboardInterrupt:
            self._println("")

    def _print_header(self, page_name: Optional[str] = None) -> None:
        self._println("")
        self._println(
            self.theme.banner_box(
                "LABORATORIUM BFS — PENYELESAI 8-PUZZLE (3x3)",
                "Desain & Analisis Algoritma | Kelompok 1 | Struktur Data & BFS Murni",
                page_name=page_name,
            )
        )

    def _print_boards_pair(
        self,
        left_title: str,
        left_state: Sequence[int],
        right_title: str,
        right_state: Sequence[int],
        *,
        left_highlight: Optional[int] = None,
        right_highlight: Optional[int] = None,
        show_arrow: bool = True,
    ) -> None:
        """Menampilkan dua papan 3x3 berdampingan dengan panah arah di tengahnya."""
        left_lines = self.theme.format_board(
            left_state, highlight_tile=left_highlight
        ).splitlines()
        right_lines = self.theme.format_board(
            right_state, highlight_tile=right_highlight
        ).splitlines()
        arrow = ("  ──►  " if self.theme.use_unicode else "  -->  ") if show_arrow else "       "
        blank_gap = "       "

        if self.theme.width >= 54:
            left_hdr = self.theme.bold(f"{left_title:<22}")
            right_hdr = self.theme.bold(right_title)
            self._println(f"    {left_hdr}   {right_hdr}")
            mid_idx = len(left_lines) // 2
            for row_i, (l_line, r_line) in enumerate(zip(left_lines, right_lines)):
                mid_conn = self.theme.accent(arrow) if row_i == mid_idx else blank_gap
                # Panjang visual papan selalu 13 karakter; tambahkan spasi hingga 18 kolom sebelum konektor.
                pad_spaces = " " * 5
                self._println(f"    {l_line}{pad_spaces}{mid_conn}{r_line}")
        else:
            self._println(f"    {self.theme.bold(left_title)}")
            for line in left_lines:
                self._println(f"    {line}")
            self._println(f"    {self.theme.bold(right_title)}")
            for line in right_lines:
                self._println(f"    {line}")

    def _print_home_dashboard(self) -> None:
        """Menampilkan kartu ringkasan soal yang sedang aktif beserta gambar papannya."""
        limits = self.service.get_limits()
        max_sec = f"{limits.max_seconds:g} dtk" if limits.max_seconds is not None else "Tanpa batas"
        max_st = f"{limits.max_states:,}" if limits.max_states is not None else "Tanpa batas"
        val = self.service.validate_raw_state(self.current_state_raw)

        self._println(self.theme.section_title("SOAL PUZZLE YANG SEDANG AKTIF"))
        if val.is_valid and val.state is not None:
            solvable = is_solvable(val.state, self.service.config.goal_state)
            badge = (
                self.theme.success("Dapat Diselesaikan (Inversi Genap)")
                if solvable
                else self.theme.warning("Tidak Dapat Diselesaikan (Inversi Ganjil)")
            )
            self._println(f"    Soal   : {self.theme.bold(self.current_case_id)} — {self.current_case_name}")
            self._println(f"    Status : {badge}")
            self._println("")
            self._print_boards_pair(
                "Papan Soal Saat Ini",
                val.state,
                "Papan Tujuan (Goal)",
                self.service.config.goal_state,
            )
            blank_sym = "·" if self.theme.use_unicode else "."
            self._println(
                self.theme.muted(
                    f"    Keterangan: '{blank_sym}' adalah kotak kosong (angka 0) yang dapat digeser."
                )
            )
        else:
            self._println(f"    Soal   : {self.theme.bold(self.current_case_id)} — {self.current_case_name}")
            self._println(
                f"    Susunan: {list(self.current_state_raw)}  "
                + self.theme.error("[Contoh Input Salah — akan ditolak validasi]")
            )

        self._println(
            self.theme.muted(
                f"    Pengaturan: Batas Waktu={max_sec} | Batas State={max_st} | Perangkat={self.service.active_device_id}"
            )
        )
        self._println(self.theme.rule())

    # -----------------------------------------------------------------
    # Tampilan Penyelesaian Terstruktur (3 Bagian Rapi)
    # -----------------------------------------------------------------
    def render_search_result(self, result: SearchResult) -> None:
        """Menampilkan hasil penyelesaian BFS secara terstruktur dalam 3 bagian jelas."""
        self._println("")
        self._println(self.theme.rule(heavy=True))
        self._println(self.theme.section_title("BAGIAN 1 — KESIMPULAN PENYELESAIAN"))
        self._println(self.theme.rule())
        self._println(f"  Status Akhir : {self.theme.status_badge(result.status)}")
        self._println(f"  Penjelasan   : {result.status_reason}")
        self._println("")

        if result.start_state is not None:
            self._print_boards_pair(
                "Papan Awal",
                result.start_state,
                "Papan Tujuan (Goal)",
                result.goal_state,
            )
            self._println("")

        if result.status == SearchStatus.SOLVED:
            total_steps = len(result.moves)
            if total_steps == 0:
                self._println(
                    self.theme.success(
                        "  Langkah Solusi: Papan awal sudah sama dengan Papan Tujuan (0 geseran)."
                    )
                )
            else:
                self._println(
                    self.theme.bold(
                        f"  Urutan Geseran Terpendek ({total_steps} langkah optimal):"
                    )
                )
                preview_cap = 12
                for idx, mv in enumerate(result.moves[:preview_cap], start=1):
                    effect = describe_move_effect(
                        result.path[idx - 1], result.path[idx], mv
                    )
                    self._println(f"    {idx:>2}. {effect}")
                if total_steps > preview_cap:
                    sisa = total_steps - preview_cap
                    self._println(
                        self.theme.muted(
                            f"    ... dan {sisa} langkah berikutnya (buka menu Langkah/Animasi untuk melihat semua)."
                        )
                    )
            self._println("")

        # Bagian 2: Tabel Statistik Pencarian BFS + Penjelasan Bahasa Awam
        m = result.metrics
        sol_len_str = (
            f"{m.solution_length} langkah"
            if m.solution_length is not None
            else "NA (belum/tidak ada solusi)"
        )
        self._println(self.theme.section_title("BAGIAN 2 — STATISTIK PROSES PENCARIAN BFS"))
        self._println(self.theme.rule())
        stat_rows = [
            ("Panjang Solusi (solution_length)", sol_len_str, "Jumlah geseran paling sedikit"),
            ("Posisi Ditemukan (discovered)", f"{m.discovered:,}", "Susunan papan unik yang dicatat"),
            ("Posisi Diperiksa (checked)", f"{m.checked:,}", "Diambil dari antrean & dicek"),
            ("Posisi Dikembangkan (expanded)", f"{m.expanded:,}", "Dicari cabang geseran berikutnya"),
            ("Cabang Dicoba (generated)", f"{m.generated:,}", "Total calon geseran (termasuk ulang)"),
            ("Antrean Terpadat (max_frontier)", f"{m.max_frontier:,}", "Isi maksimum antrean FIFO"),
        ]
        for label, val_str, hint in stat_rows:
            if self.theme.width >= 68:
                self._println(
                    f"  {label:<33} : {self.theme.bold(f'{val_str:<12}')} {self.theme.muted(f'({hint})')}"
                )
            else:
                self._println(f"  {label:<32} : {val_str}")
        self._println("")

        # Bagian 3: Catatan Waktu & Memori
        if not result.bfs_executed:
            elapsed_str = "NA (BFS tidak dijalankan karena ditolak pada tahap validasi/inversi)"
        elif m.elapsed_ns is not None and m.elapsed_ms is not None:
            elapsed_str = f"{m.elapsed_ms:.4f} ms ({m.elapsed_ns:,} ns)"
        else:
            elapsed_str = "NA"

        peak_str = (
            f"{m.peak_mib:.4f} MiB ({m.peak_bytes:,} byte)"
            if m.peak_bytes is not None and m.peak_mib is not None
            else "NA (diukur terpisah pada Menu 7 Benchmark Memori)"
        )

        self._println(self.theme.section_title("BAGIAN 3 — CATATAN PENGUKURAN WAKTU & MEMORI"))
        self._println(self.theme.rule())
        self._println(f"  Kode Soal (Case ID)               : {result.case_id}")
        self._println(f"  Jenis Eksekusi                    : {result.measurement_mode} (interaktif)")
        self._println(f"  Waktu Inti BFS (elapsed_ns)       : {elapsed_str}")
        if result.total_request_ms is not None:
            self._println(
                f"  Waktu Total Permintaan            : {result.total_request_ms:.4f} ms (termasuk pra-cek)"
            )
        self._println(f"  Puncak Memori Python (peak_bytes) : {peak_str}")
        self._println(self.theme.rule(heavy=True))

    # -----------------------------------------------------------------
    # Menu Utama yang Sederhana & Terkelompok Rapi
    # -----------------------------------------------------------------
    def run(self) -> int:
        """Menjalankan loop menu utama CLI."""
        while True:
            self._print_header("Beranda Menu Utama")
            self._print_home_dashboard()

            self._println(self.theme.section_title("PILIH ATAU BUAT SOAL PUZZLE"))
            self._println("    1. Cara Pakai & Aturan Permainan  (penjelasan singkat & ramah pemula)")
            self._println("    2. Pilih Contoh Soal Siap Pakai   (0 langkah s.d. 16 langkah & kasus uji)")
            self._println("    3. Buat / Ketik Soal Sendiri      (bebas ketik 1 baris, per baris, atau acak)")
            self._println("")
            self._println(self.theme.section_title("PENYELESAIAN & VISUALISASI LANGKAH"))
            self._println(
                "    4. "
                + self.theme.bold("Selesaikan Puzzle Sekarang")
                + "     (cari solusi terpendek dengan BFS)"
            )
            self._println("    5. Lihat Cara BFS Mencari Solusi  (simulasi isi antrean FIFO tahap demi tahap)")
            self._println("    6. Putar Animasi & Langkah Solusi (lihat pergeseran ubin awal sampai tujuan)")
            self._println("")
            self._println(self.theme.section_title("EKSPERIMEN UAS & PENGATURAN"))
            self._println("    7. Uji Kecepatan Waktu & Memori   (benchmark formal terisolasi)")
            self._println("    8. Simpan Hasil ke File Tabel CSV (ekspor ke folder results/)")
            self._println("    9. Pengaturan Batas & Perangkat   (batas waktu, batas state, Device ID)")
            self._println("    0. Keluar Program")
            self._println(self.theme.rule())

            try:
                choice = self._ask("  Ketik nomor menu [0-9] lalu tekan Enter: ").strip()
            except KeyboardInterrupt:
                self._println("\n  Program ditutup dengan aman. Sampai jumpa!")
                return 0

            if choice == "0":
                self._println("\n  Terima kasih telah menggunakan Laboratorium BFS 8-Puzzle!")
                return 0
            elif choice == "1":
                self._menu_guide()
            elif choice == "2":
                self._menu_select_preset()
            elif choice == "3":
                self._menu_manual_input()
            elif choice == "4":
                self._menu_solve_bfs()
            elif choice == "5":
                self._menu_simulate_bfs()
            elif choice == "6":
                self._menu_show_solution_steps()
            elif choice == "7":
                self._menu_benchmark()
            elif choice == "8":
                self._menu_export()
            elif choice == "9":
                self._menu_settings()
            else:
                self._println(
                    self.theme.error(
                        f"\n  Menu '{choice}' tidak ada. Silakan ketik angka 0 sampai 9."
                    )
                )
                self._pause()

    # -----------------------------------------------------------------
    # Menu 1: Panduan Singkat yang Mudah Dimengerti Awam
    # -----------------------------------------------------------------
    def _menu_guide(self) -> None:
        self._print_header("1. Cara Pakai & Aturan Permainan")
        self._println(self.theme.section_title("APA ITU PERMAINAN 8-PUZZLE?"))
        self._println("  Bayangkan kotak 3x3 berisi ubin angka 1 sampai 8 dan satu kotak kosong (0).")
        self._println("  Tujuan kita adalah menggeser ubin di samping kotak kosong sampai susunannya")
        self._println(f"  rapi menjadi urutan tujuan: {format_state_inline(GOAL_STATE)}.")
        self._println("")
        self._println(self.theme.section_title("ARTI ARAH GERAKAN (ATAS, BAWAH, KIRI, KANAN)"))
        self._println("  - Arah gerakan selalu dilihat dari KOTAK KOSONG (0).")
        self._println("  - Contoh: 'Kanan (RIGHT)' artinya kotak kosong bergeser ke kanan,")
        self._println("    bertukar posisi dengan ubin angka yang ada di sebelah kanannya.")
        self._println(
            f"  - Algoritma BFS selalu mengecek 4 arah secara urut: {', '.join(MOVE_ORDER)}."
        )
        self._println("")
        self._println(self.theme.section_title("3 LANGKAH MUDAH MENGGUNAKAN PROGRAM INI"))
        self._println("  Langkah 1 -> Pilih soal di Menu [2] atau buat soal sendiri di Menu [3].")
        self._println("  Langkah 2 -> Tekan Menu [4] untuk menyelesaikan puzzle dengan algoritma BFS.")
        self._println("  Langkah 3 -> Putar animasi pergeseran ubinnya di Menu [6] atau simpan CSV di Menu [8].")
        self._println("")
        self._println(self.theme.section_title("CARA MENGETIK SOAL SENDIRI (BEBAS PILIH YANG PALING MUDAH)"))
        self._println("  - Pakai spasi     : 1 2 3 4 5 6 0 7 8")
        self._println("  - Rapat 9 angka   : 123456078")
        self._println("  - Pakai garis '_' : 1 2 3 4 5 6 _ 7 8   ('_' otomatis dibaca kotak kosong)")
        self._println("  - Atau ketik 'b' di Menu 3 untuk dipandu mengisi Baris 1, Baris 2, Baris 3!")
        self._println(self.theme.rule())
        self._pause()

    # -----------------------------------------------------------------
    # Menu 2: Pilih Contoh Soal Siap Pakai
    # -----------------------------------------------------------------
    def _menu_select_preset(self) -> None:
        while True:
            self._print_header("2. Pilih Contoh Soal Siap Pakai")
            self._println("  Daftar soal pengujian resmi (dari paling mudah hingga kasus khusus):")
            self._println("")
            cases = self.service.get_cases()
            for idx, case in enumerate(cases, start=1):
                state_preview = " ".join(str(x) for x in case.state)
                if case.expected_status == "SOLVED":
                    tag = self.theme.success(f"Bisa selesai ({case.expected_solution_length} langkah)")
                elif case.expected_status == "UNSOLVABLE":
                    tag = self.theme.warning("Uji Tidak Bisa Selesai (Inversi Ganjil)")
                else:
                    tag = self.theme.error("Uji Contoh Input Salah")

                self._println(f"  [{idx}] {self.theme.bold(case.name)}  ({case.id})")
                self._println(f"      Susunan : {state_preview}  |  {tag}")
                self._println(self.theme.muted(f"      Fungsi  : {case.purpose}"))

            self._println(self.theme.rule())
            self._println("  [0] Kembali ke Beranda")
            choice = self._ask(f"\n  Pilih nomor soal [1-{len(cases)}, atau 0 kembali]: ").strip()

            if choice == "0" or choice == "":
                return
            if not choice.isdigit() or not (1 <= int(choice) <= len(cases)):
                self._println(
                    self.theme.error(
                        f"  Pilihan '{choice}' tidak valid. Ketik angka 1 sampai {len(cases)}, atau 0."
                    )
                )
                self._pause()
                continue

            selected = cases[int(choice) - 1]
            self._activate_selected_state(
                case_id=selected.id,
                case_name=selected.name,
                raw_state=selected.state,
            )
            self._println(
                self.theme.success(f"\n  Soal aktif diganti ke: {selected.name} ({selected.id})")
            )
            val = self.service.validate_raw_state(selected.state)
            if val.is_valid and val.state is not None:
                self._println("")
                self._print_boards_pair(
                    "Papan Soal Terpilih", val.state, "Papan Tujuan (Goal)", GOAL_STATE
                )
            self._pause()
            return

    def _activate_selected_state(
        self,
        *,
        case_id: str,
        case_name: str,
        raw_state: Tuple[object, ...],
    ) -> None:
        self.current_case_id = case_id
        self.current_case_name = case_name
        self.current_state_raw = raw_state
        self.last_result = None
        self.last_simulation = None

    # -----------------------------------------------------------------
    # Menu 3: Input Puzzle Sendiri (Sangat Mudah & Fleksibel)
    # -----------------------------------------------------------------
    def _menu_manual_input(self) -> None:
        while True:
            self._print_header("3. Buat / Ketik Soal Puzzle Sendiri")
            self._println("  Masukkan angka 0 sampai 8 (angka 0 atau '_' artinya kotak kosong).")
            self._println("")
            self._println("  CARA PALING MUDAH:")
            self._println("  - Langsung ketik 9 angka  -> contoh: 1 2 3 4 5 6 0 7 8  atau  123456078")
            self._println("  - Ketik 'b' lalu Enter    -> dipandu isi per baris (Baris Atas, Tengah, Bawah)")
            self._println("  - Ketik 'a' lalu Enter    -> buatkan soal acak otomatis yang pasti valid")
            self._println("  - Ketik '0' lalu Enter    -> kembali ke Beranda")
            self._println(self.theme.rule())

            raw = self._ask("  Ketik susunan angka / 'b' / 'a' / '0': ").strip()
            if raw == "0":
                return

            if raw.lower() == "b":
                self._println("")
                self._println(self.theme.accent("  --- Mode Panduan Isi Per Baris (masing-masing 3 angka) ---"))
                r1 = self._ask("  Baris 1 (Atas)   [contoh: 1 2 3] : ").strip()
                r2 = self._ask("  Baris 2 (Tengah) [contoh: 4 5 6] : ").strip()
                r3 = self._ask("  Baris 3 (Bawah)  [contoh: 0 7 8] : ").strip()
                raw = f"{r1} {r2} {r3}"
            elif raw.lower() == "a":
                self._println("")
                self._println("  Pilih tingkat kerumitan soal acak:")
                self._println("    1. Mudah     (6 geseran acak dari Tujuan)")
                self._println("    2. Sedang    (12 geseran acak dari Tujuan)")
                self._println("    3. Menantang (20 geseran acak dari Tujuan)")
                lvl = self._ask("  Pilih tingkat [1-3, default 2]: ").strip()
                steps = 6 if lvl == "1" else (20 if lvl == "3" else 12)
                seed = 20261200 + self._scramble_counter
                self._scramble_counter += 1
                scrambled = scramble_from_goal(steps=steps, seed=seed, goal=GOAL_STATE)
                self._activate_selected_state(
                    case_id="ACAK",
                    case_name=f"Soal Acak Otomatis (seed={seed})",
                    raw_state=scrambled,
                )
                self._println("")
                self._println(
                    self.theme.success(
                        f"  [VALID] Soal acak berhasil dibuat ({format_state_inline(scrambled)})."
                    )
                )
                self._println("")
                self._print_boards_pair("Papan Soal Acak", scrambled, "Papan Tujuan (Goal)", GOAL_STATE)
                self._pause()
                return

            validation = self.service.parse_and_validate_text(raw)
            if not validation.is_valid or validation.state is None:
                self._println("")
                self._println(self.theme.error(f"  [INPUT SALAH] {validation.error_message}"))
                self._println("  Contoh input yang benar: 1 2 3 4 5 6 0 7 8  (atau 123456078)")
                retry = self._ask("  Ingin mencoba lagi? [y/t, default y]: ").strip().lower()
                if retry in ("t", "n", "tidak", "0"):
                    return
                continue

            state = validation.state
            inv = count_inversions(state)
            solvable = is_solvable(state, self.service.config.goal_state)
            self._activate_selected_state(
                case_id="MANUAL",
                case_name="Soal Buatan Pengguna",
                raw_state=state,
            )

            self._println("")
            self._println(
                self.theme.success("  [VALID] Susunan puzzle diterima dan siap diselesaikan!")
            )
            self._println(
                f"  Pemeriksaan Inversi: {inv} pasangan -> "
                + (
                    self.theme.success("GENAP (puzzle ini BISA diselesaikan).")
                    if solvable
                    else self.theme.warning(
                        "GANJIL (secara matematis TIDAK BISA mencapai tujuan; BFS tidak akan dijalankan)."
                    )
                )
            )
            self._println("")
            self._print_boards_pair("Papan Input Anda", state, "Papan Tujuan (Goal)", GOAL_STATE)
            self._pause()
            return

    # -----------------------------------------------------------------
    # Menu 4: Selesaikan dengan BFS
    # -----------------------------------------------------------------
    def _menu_solve_bfs(self) -> None:
        self._print_header("4. Selesaikan Puzzle dengan BFS")
        self._println(f"  Menjalankan pencarian BFS pada soal: {self.theme.bold(self.current_case_name)}...")
        self._println(self.theme.muted("  (Tekan Ctrl+C kapan saja jika ingin membatalkan pencarian.)"))

        cancelled = False

        def check_cancel() -> bool:
            return cancelled

        try:
            result = self.service.solve_puzzle(
                self.current_state_raw,
                case_id=self.current_case_id,
                should_cancel=check_cancel,
            )
        except KeyboardInterrupt:
            cancelled = True
            result = self.service.solve_puzzle(
                self.current_state_raw,
                case_id=self.current_case_id,
                should_cancel=lambda: True,
            )
        except ConfigurationError as exc:
            self._println(self.theme.error(f"\n  [KESALAHAN KONFIGURASI] {exc}"))
            self._pause()
            return

        self.last_result = result
        self.render_search_result(result)

        while True:
            self._println("  Apa yang ingin Anda lakukan selanjutnya?")
            if result.status == SearchStatus.SOLVED:
                self._println("    1. Putar animasi / lihat gambar papan langkah demi langkah")
            self._println("    2. Lihat bagaimana antrean BFS menemukan hasil ini (Simulasi)")
            self._println("    3. Simpan hasil ini ke file CSV")
            self._println("    0. Kembali ke Beranda")
            act = self._ask("  Pilihan [0-3]: ").strip()
            if act == "0" or act == "":
                return
            elif act == "1" and result.status == SearchStatus.SOLVED:
                self._display_solution_steps(result)
            elif act == "2":
                self._menu_simulate_bfs()
                return
            elif act == "3":
                path = self.service.export_search_result(result)
                self._println(self.theme.success(f"\n  File CSV berhasil disimpan di:\n  {path}"))
                self._pause()
            else:
                self._println(self.theme.warning("  Pilihan tidak tersedia."))

    # -----------------------------------------------------------------
    # Menu 5: Simulasi Proses Antrean BFS
    # -----------------------------------------------------------------
    def _menu_simulate_bfs(self) -> None:
        self._print_header("5. Simulasi Cara Kerja Antrean BFS")
        self._println(
            "  Di halaman ini Anda melihat 'isi pikiran' algoritma BFS lapis demi lapis:\n"
            "  setiap papan yang diambil dari depan antrean FIFO, cabang baru yang masuk\n"
            "  antrean, dan cabang duplikat yang diabaikan."
        )
        self._println(
            self.theme.muted(
                f"  (Catatan: rekaman tampilan dibatasi maksimal {self.service.config.max_recorded_steps} langkah awal agar ringan.)"
            )
        )

        try:
            sim_result = self.service.simulate_bfs(
                self.current_state_raw,
                case_id=self.current_case_id,
            )
        except KeyboardInterrupt:
            self._println(self.theme.warning("\n  Simulasi dibatalkan pengguna."))
            self._pause()
            return
        except ConfigurationError as exc:
            self._println(self.theme.error(f"\n  [KESALAHAN KONFIGURASI] {exc}"))
            self._pause()
            return

        self.last_simulation = sim_result
        self.last_result = sim_result

        if not sim_result.bfs_executed:
            self.render_search_result(sim_result)
            self._pause()
            return

        events = sim_result.simulation_events
        if not events:
            self._println("  Tidak ada langkah simulasi yang terekam.")
            self._pause()
            return

        if sim_result.simulation_truncated:
            self._println(
                self.theme.warning(
                    f"\n  [INFO] Menampilkan {len(events)} langkah pertama dari total "
                    f"{sim_result.simulation_total_steps:,} langkah pemeriksaan BFS."
                )
            )

        idx = 0
        total = len(events)
        while True:
            ev = events[idx]
            self._println("")
            self._println(self.theme.rule(heavy=True))
            bar = self.theme.progress_bar(ev.step_number, total)
            self._println(
                f"  {bar}  {self.theme.bold(f'Pemeriksaan Antrean ke-{ev.step_number} dari {total}')}"
                f"  |  Lapis Kedalaman (depth) = {ev.depth}"
            )
            self._println(
                self.theme.muted(
                    f"  Statistik saat ini: ditemukan={ev.discovered} | diperiksa={ev.checked} | "
                    f"dikembangkan={ev.expanded} | cabang={ev.generated} | antrean_maks={ev.max_frontier}"
                )
            )
            self._println("")
            self._println("  Papan yang sedang diambil dari depan antrean FIFO:")
            for line in self.theme.format_board(ev.current_state).splitlines():
                self._println(f"    {line}")
            self._println("")

            if ev.is_goal:
                self._println(
                    self.theme.success(
                        "  >>> PAPAN TUJUAN (GOAL) DITEMUKAN SAAT KELUAR ANTREAN!\n"
                        "      BFS berhenti di sini dan menyusun jalur terpendek lewat jejak parent."
                    )
                )
            else:
                self._println("  Percobaan menggeser kotak kosong (urut: Atas, Bawah, Kiri, Kanan):")
                for cand in ev.candidates:
                    if cand.outcome == "NEW":
                        tag = self.theme.success("[BARU -> Masuk ke belakang antrean]")
                    elif cand.outcome == "DUPLICATE":
                        tag = self.theme.muted("[SUDAH PERNAH ADA -> Diabaikan]")
                    else:
                        tag = self.theme.warning("[DITOLAK -> Batas max_states penuh]")
                    self._println(
                        f"    - Geser {format_move_id(cand.move):<13} -> "
                        f"[{format_state_inline(cand.state)}]  {tag}"
                    )

            self._println("")
            self._println(
                f"  Isi antrean tunggu FIFO sesudah langkah ini ({ev.frontier_size_after} papan menunggu):"
            )
            if not ev.frontier_preview:
                self._println(self.theme.muted("    (antrean kosong)"))
            else:
                for pos, st in enumerate(ev.frontier_preview, start=1):
                    self._println(f"    Antrean #{pos}: [{format_state_inline(st)}]")
                if ev.frontier_size_after > len(ev.frontier_preview):
                    sisa = ev.frontier_size_after - len(ev.frontier_preview)
                    self._println(self.theme.muted(f"    ... serta {sisa:,} papan lainnya di belakang."))

            self._println(self.theme.rule())
            self._println(
                "  Tombol: [Enter/n] Maju | [p] Mundur | [j <no>] Lompat | [r] Ringkasan Hasil | [0] Kembali"
            )
            cmd = self._ask("  Pilih tombol: ").strip().lower()
            if cmd == "0":
                return
            elif cmd in ("", "n"):
                if idx < total - 1:
                    idx += 1
                else:
                    self._println(self.theme.accent("  Sudah berada di akhir simulasi."))
            elif cmd == "p":
                if idx > 0:
                    idx -= 1
                else:
                    self._println(self.theme.accent("  Sudah berada di langkah pertama."))
            elif cmd == "r":
                self.render_search_result(sim_result)
                self._pause()
            elif cmd.startswith("j"):
                parts = cmd.split()
                if len(parts) == 2 and parts[1].isdigit():
                    target = int(parts[1])
                    if 1 <= target <= total:
                        idx = target - 1
                    else:
                        self._println(self.theme.error(f"  Masukkan nomor antara 1 sampai {total}."))
                else:
                    self._println(self.theme.error("  Contoh mengetik lompat: j 3"))
            else:
                self._println(self.theme.warning("  Perintah tidak dikenali."))

    # -----------------------------------------------------------------
    # Menu 6: Pemutar Animasi & Langkah Solusi
    # -----------------------------------------------------------------
    def _menu_show_solution_steps(self) -> None:
        self._print_header("6. Putar Animasi & Langkah Solusi")
        if self.last_result is None:
            self._println(
                "  Soal aktif belum dijalankan. Menjalankan BFS otomatis terlebih dahulu..."
            )
            self.last_result = self.service.solve_puzzle(
                self.current_state_raw, case_id=self.current_case_id
            )
        self._display_solution_steps(self.last_result)

    def _render_single_solution_frame(
        self,
        result: SearchResult,
        step_idx: int,
    ) -> None:
        total_moves = len(result.moves)
        state = result.path[step_idx]
        bar = self.theme.progress_bar(step_idx, total_moves)

        stage_badge = ""
        if step_idx == 0:
            stage_badge = " [POSISI AWAL]"
        elif step_idx == total_moves:
            stage_badge = " [TUJUAN TERCAPAI!]"

        self._println("")
        self._println(self.theme.rule(heavy=True))
        self._println(
            f"  {bar}  {self.theme.bold(f'Langkah ke-{step_idx} dari {total_moves}')}"
            + (self.theme.success(stage_badge) if step_idx == total_moves else self.theme.accent(stage_badge))
        )

        if step_idx == 0:
            self._println("  Keadaan awal sebelum ubin digeser:")
            self._println("")
            for line in self.theme.format_board(state).splitlines():
                self._println(f"    {line}")
        else:
            prev_state = result.path[step_idx - 1]
            mv = result.moves[step_idx - 1]
            moved_tile = find_moved_tile(prev_state, state)
            self._println("  Aksi   : " + self.theme.bold(describe_move_effect(prev_state, state, mv)))
            self._println(self.theme.muted(f"  Sorotan: Ubin [{moved_tile}] baru saja bertukar tempat dengan kotak kosong."))
            self._println("")
            self._print_boards_pair(
                f"Sebelum (Langkah {step_idx - 1})",
                prev_state,
                f"Sesudah (Langkah {step_idx})",
                state,
                left_highlight=moved_tile,
                right_highlight=moved_tile,
            )
        self._println(self.theme.rule())

    def _play_cli_animation(self, result: SearchResult) -> None:
        """Memutar animasi langkah solusi secara bertahap di terminal (bisa dihentikan Ctrl+C)."""
        total_moves = len(result.moves)
        is_interactive_tty = hasattr(self.out, "isatty") and self.out.isatty()
        delay_sec = 0.55 if is_interactive_tty else 0.0

        self._println("")
        self._println(
            self.theme.accent(
                f"  >>> Memutar animasi {total_moves} langkah penyelesaian (tekan Ctrl+C untuk jeda)..."
            )
        )
        try:
            for idx in range(0, total_moves + 1):
                self._render_single_solution_frame(result, idx)
                if idx < total_moves and delay_sec > 0:
                    time.sleep(delay_sec)
            self._println(self.theme.success("  >>> Animasi selesai! Papan telah mencapai susunan Tujuan."))
        except KeyboardInterrupt:
            self._println(self.theme.warning("\n  >>> Pemutaran animasi dihentikan oleh pengguna."))

    def _display_solution_steps(self, result: SearchResult) -> None:
        if result.status != SearchStatus.SOLVED:
            self._println(
                self.theme.warning(
                    f"  Langkah solusi tidak tersedia karena status adalah {result.status.value}."
                )
            )
            self._println(f"  Penjelasan: {result.status_reason}")
            self._pause()
            return

        total_moves = len(result.moves)
        self._println(
            f"  Solusi paling hemat ditemukan dalam {self.theme.bold(str(total_moves))} langkah "
            f"(dari {result.metrics.checked:,} posisi yang diperiksa oleh BFS)."
        )
        if total_moves == 0:
            self._println(self.theme.success("  Papan awal sudah sama dengan Tujuan (0 geseran)."))
            for line in self.theme.format_board(result.path[0]).splitlines():
                self._println(f"    {line}")
            self._pause()
            return

        step_idx = 0
        while True:
            self._render_single_solution_frame(result, step_idx)
            self._println(
                "  Kontrol: [Enter/n] Berikutnya | [p] Sebelumnya | "
                "[o] Putar Animasi | [a] Daftar Semua | [0] Kembali"
            )
            cmd = self._ask("  Pilih kontrol: ").strip().lower()
            if cmd == "0":
                return
            elif cmd in ("", "n"):
                if step_idx < total_moves:
                    step_idx += 1
                else:
                    self._println(self.theme.success("  Sudah sampai di Papan Tujuan (Goal)!"))
            elif cmd == "p":
                if step_idx > 0:
                    step_idx -= 1
                else:
                    self._println(self.theme.accent("  Sudah berada di posisi awal (Langkah 0)."))
            elif cmd == "o":
                self._play_cli_animation(result)
                step_idx = total_moves
                self._pause()
            elif cmd == "a":
                self._println("")
                self._println(self.theme.section_title(f"DAFTAR LENGKAP {total_moves} LANGKAH SOLUSI"))
                for i, mv in enumerate(result.moves, start=1):
                    desc = describe_move_effect(result.path[i - 1], result.path[i], mv)
                    self._println(f"    {i:>2}. {desc}")
                self._pause()
            else:
                self._println(self.theme.warning("  Tombol tidak dikenali."))

    # -----------------------------------------------------------------
    # Menu 7: Pengukuran Waktu & Memori (Benchmark UAS)
    # -----------------------------------------------------------------
    def _menu_benchmark(self) -> None:
        self._print_header("7. Uji Kecepatan Waktu & Memori (Benchmark UAS)")
        cfg = self.service.config
        self._println("  Pengukuran resmi dijalankan di proses terpisah tanpa gangguan tampilan/animasi.")
        if cfg.is_temporary_dev_default:
            self._println(self.theme.warning(f"  [INFO] {cfg.dev_default_note}"))
        self._println(
            f"  Pengaturan: Perangkat={self.service.active_device_id} | "
            f"Pemanasan={cfg.warmup_runs}x | Ulang Waktu={cfg.time_runs}x | Ulang Memori={cfg.memory_runs}x"
        )
        self._println("")
        self._println("  Pilih pengujian yang ingin dijalankan:")
        self._println("    1. Ukur WAKTU eksekusi BFS       — hanya soal yang sedang aktif")
        self._println("    2. Ukur MEMORI alokasi BFS       — hanya soal yang sedang aktif")
        self._println("    3. Ukur WAKTU eksekusi BFS       — semua 7 soal benchmark standar (0 s.d. 16 langkah)")
        self._println("    4. Ukur MEMORI alokasi BFS       — semua 7 soal benchmark standar (0 s.d. 16 langkah)")
        self._println("    0. Kembali ke Beranda")

        choice = self._ask("\n  Pilihan Anda [0-4]: ").strip()
        if choice == "0" or choice == "":
            return

        if choice in ("1", "2"):
            mode = MODE_TIME if choice == "1" else MODE_MEMORY
            cases = [
                PuzzleCase(
                    id=self.current_case_id,
                    name=self.current_case_name,
                    state=self.current_state_raw,
                    purpose="Soal aktif",
                    expected_status="SOLVED",
                    expected_solution_length=None,
                    optimality_proof="",
                )
            ]
        elif choice in ("3", "4"):
            mode = MODE_TIME if choice == "3" else MODE_MEMORY
            cases = list(self.service.get_benchmark_default_cases())
        else:
            self._println(self.theme.error("  Pilihan tidak valid."))
            self._pause()
            return

        mode_label = "WAKTU (perf_counter_ns)" if mode == MODE_TIME else "MEMORI (tracemalloc)"
        self._println(f"\n  Memulai pengukuran {mode_label} pada {len(cases)} soal...")
        self._println(self.theme.muted("  (Tekan Ctrl+C jika ingin membatalkan.)"))

        def on_progress(done: int, total: int, msg: str) -> None:
            pct = int((done / total) * 100) if total > 0 else 0
            bar = self.theme.progress_bar(done, total, bar_width=14)
            self._println(f"  {bar} {pct:>3}% | {msg}")

        try:
            report = self.service.run_benchmark(
                cases=cases,
                mode=mode,
                progress_callback=on_progress,
            )
        except KeyboardInterrupt:
            self._println(self.theme.warning("\n  Pengukuran dibatalkan oleh pengguna."))
            self._pause()
            return
        except (ConfigurationError, RuntimeError) as exc:
            self._println(self.theme.error(f"\n  [GAGAL] {exc}"))
            self._pause()
            return

        self.last_benchmark = report
        self.render_benchmark_report(report)

        exp = self._ask("  Simpan hasil pengukuran ini ke file CSV sekarang? [y/t, default y]: ").strip().lower()
        if exp in ("", "y", "ya"):
            csv_path = self.service.export_benchmark_report(report)
            self._println(self.theme.success(f"  File CSV tersimpan di: {csv_path}"))
        self._pause()

    def render_benchmark_report(self, report: ExperimentSuiteReport) -> None:
        """Menampilkan tabel ringkasan hasil benchmark yang rapi dan mudah dibaca."""
        self._println("")
        self._println(self.theme.rule(heavy=True))
        mode_title = "WAKTU INTI BFS (ms)" if report.mode == MODE_TIME else "PUNCAK MEMORI PYTHON (MiB)"
        self._println(
            f"  HASIL PENGUKURAN FORMAL — {mode_title}"
        )
        self._println(
            self.theme.muted(
                f"  Run ID: {report.run_id} | Perangkat: {report.device_id} | "
                f"Proses Terisolasi: {'Ya' if report.isolated_process else 'Tidak'}"
            )
        )
        self._println(self.theme.rule())

        for cr in report.case_reports:
            s = cr.summary
            sol_str = f"{s['solution_length']} langkah" if s["solution_length"] is not None else "NA"
            self._println(f"  {self.theme.bold(cr.case_id)} — {cr.case_name}")
            self._println(
                f"    Status: {s['status_counts']} (SOLVED {s['solved_runs']}/{s['total_runs']}) | Solusi: {sol_str}"
            )
            self._println(
                f"    Metrik: discovered={s['discovered']:,} | checked={s['checked']:,} | "
                f"expanded={s['expanded']:,} | generated={s['generated']:,} | max_frontier={s['max_frontier']:,}"
            )
            if report.mode == MODE_TIME:
                if s.get("solved_median_ms") is not None:
                    self._println(
                        "    Waktu Inti BFS (SOLVED): "
                        + self.theme.success(f"Median = {s['solved_median_ms']:.4f} ms")
                        + f"  (Min = {s['solved_min_ms']:.4f} ms | Maks = {s['solved_max_ms']:.4f} ms)"
                    )
                else:
                    self._println("    Waktu Inti BFS (SOLVED): NA")
            else:
                if s.get("solved_median_mib") is not None:
                    budget = s.get("memory_evaluation_budget_mib")
                    ok_budget = s.get("within_memory_evaluation_budget")
                    budget_str = ""
                    if budget is not None and ok_budget is not None:
                        budget_str = (
                            f" | Anggaran {budget} MiB: "
                            + ("Di bawah anggaran" if ok_budget else "Melebihi anggaran")
                        )
                    self._println(
                        "    Memori Python (SOLVED) : "
                        + self.theme.success(f"Median = {s['solved_median_mib']:.4f} MiB")
                        + f" ({int(s['solved_median_bytes']):,} byte) | Maks = {s['solved_max_mib']:.4f} MiB{budget_str}"
                    )
                else:
                    self._println("    Memori Python (SOLVED) : NA")
            self._println(self.theme.rule())

    # -----------------------------------------------------------------
    # Menu 8 & Menu 9: Ekspor CSV dan Pengaturan
    # -----------------------------------------------------------------
    def _menu_export(self) -> None:
        self._print_header("8. Simpan Hasil ke File Tabel CSV")
        self._println(f"  Lokasi penyimpanan : {self.service.results_dir}")
        self._println(
            f"  Data siap disimpan : Penyelesaian Terakhir = {'Tersedia' if self.last_result else 'Belum ada'} | "
            f"Benchmark Terakhir = {'Tersedia' if self.last_benchmark else 'Belum ada'}"
        )
        self._println("")
        self._println("    1. Simpan hasil penyelesaian puzzle terakhir (1 baris CSV)")
        self._println("    2. Simpan seluruh data mentah benchmark terakhir (semua pengulangan)")
        self._println("    0. Kembali ke Beranda")

        choice = self._ask("\n  Pilihan Anda [0-2]: ").strip()
        if choice == "0" or choice == "":
            return
        elif choice == "1":
            if self.last_result is None:
                self._println(self.theme.warning("  Jalankan Menu 4 terlebih dahulu sebelum mengekspor."))
            else:
                path = self.service.export_search_result(self.last_result)
                self._println(self.theme.success(f"  Berhasil disimpan di: {path}"))
        elif choice == "2":
            if self.last_benchmark is None:
                self._println(self.theme.warning("  Jalankan Menu 7 terlebih dahulu sebelum mengekspor."))
            else:
                path = self.service.export_benchmark_report(self.last_benchmark)
                self._println(self.theme.success(f"  Berhasil disimpan di: {path}"))
        else:
            self._println(self.theme.error("  Pilihan tidak valid."))
        self._pause()

    def _menu_settings(self) -> None:
        while True:
            self._print_header("9. Pengaturan Batas Pencarian & Label Perangkat")
            limits = self.service.get_limits()
            self._println(
                f"  - Batas Waktu Maksimum (max_seconds) : "
                f"{f'{limits.max_seconds:g} detik' if limits.max_seconds is not None else 'Tanpa batas'}"
            )
            self._println(
                f"  - Batas Posisi Unik (max_states)     : "
                f"{f'{limits.max_states:,} state' if limits.max_states is not None else 'Tanpa batas'}"
            )
            self._println(f"  - Label Perangkat (Device ID)        : {self.service.active_device_id}")
            self._println(
                self.theme.muted(
                    "    (Gunakan LOCAL_DEV saat latihan; gunakan L1, L2, L3, L4, atau A1 saat uji perangkat kelompok.)"
                )
            )
            self._println("")
            self._println("    1. Ubah batas waktu pencarian (detik)")
            self._println("    2. Ubah batas maksimum jumlah posisi (state)")
            self._println("    3. Ubah label perangkat (Device ID)")
            self._println("    4. Kembalikan semua ke pengaturan awal")
            self._println("    0. Kembali ke Beranda")

            choice = self._ask("\n  Pilihan pengaturan [0-4]: ").strip()
            if choice == "0" or choice == "":
                return
            elif choice == "1":
                raw = self._ask(
                    "  Ketik batas detik (angka positif, atau 'none' jika tanpa batas): "
                ).strip()
                try:
                    new_sec: Optional[float] = (
                        None if raw.lower() in ("none", "null", "") else float(raw)
                    )
                    self.service.update_limits(new_sec, limits.max_states)
                    self._println(self.theme.success("  Batas waktu berhasil disimpan."))
                except (ValueError, ConfigurationError) as exc:
                    self._println(self.theme.error(f"  [KESALAHAN KONFIGURASI] {exc}"))
                self._pause()
            elif choice == "2":
                raw = self._ask(
                    "  Ketik batas jumlah state (angka bulat >= 1, atau 'none' jika tanpa batas): "
                ).strip()
                try:
                    if raw.lower() in ("none", "null", ""):
                        new_states: Optional[int] = None
                    else:
                        if raw.lower() in ("true", "false") or "." in raw:
                            raise ConfigurationError("max_states harus bilangan bulat minimal 1.")
                        new_states = int(raw)
                    self.service.update_limits(limits.max_seconds, new_states)
                    self._println(self.theme.success("  Batas jumlah state berhasil disimpan."))
                except (ValueError, ConfigurationError) as exc:
                    self._println(self.theme.error(f"  [KESALAHAN KONFIGURASI] {exc}"))
                self._pause()
            elif choice == "3":
                raw = self._ask("  Ketik Device ID (contoh: LOCAL_DEV, L1, L2, L3, L4, A1): ").strip()
                try:
                    self.service.set_device_id(raw)
                    self._println(
                        self.theme.success(f"  Label perangkat diubah ke: {self.service.active_device_id}")
                    )
                except ConfigurationError as exc:
                    self._println(self.theme.error(f"  [KESALAHAN KONFIGURASI] {exc}"))
                self._pause()
            elif choice == "4":
                self.service.reset_limits_to_default()
                self.service.set_device_id(self.service.config.default_device_id)
                self._println(self.theme.success("  Pengaturan berhasil dikembalikan ke nilai awal."))
                self._pause()
            else:
                self._println(self.theme.error("  Pilihan tidak valid."))
                self._pause()
