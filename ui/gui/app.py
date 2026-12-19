"""Antarmuka GUI desktop Tkinter/ttk untuk Laboratorium BFS — 8-Puzzle.

Arsitektur GUI:
- Memanggil ApplicationService dan BreadthFirstSearchSolver yang sama dengan CLI.
- Pekerjaan berat (BFS, simulasi, benchmark) berjalan pada thread worker atau
  subprocess worker terisolasi agar thread utama Tkinter tidak pernah membeku.
- Komunikasi worker -> UI menggunakan ThreadSafeMailbox berbasis FIFOQueue buatan
  sendiri + threading.Lock (terpisah dari antrean frontier BFS) dan diambil secara
  periodik melalui root.after() tanpa time.sleep() di UI.
- Setiap pekerjaan memiliki job_id unik agar hasil lama diabaikan jika pengguna
  membatalkan, mereset, atau mengganti input.
"""

from __future__ import annotations

import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Dict, List, Optional, Tuple

from domain.fifo_queue import FIFOQueue

from domain.puzzle import (
    BOARD_SIZE,
    GOAL_STATE,
    count_inversions,
    describe_move_effect,
    find_moved_tile,
    format_move_id,
    format_state_inline,
    is_solvable,
    scramble_from_goal,
)
from domain.search_models import (
    BFSStepEvent,
    ConfigurationError,
    STATUS_LABELS_ID,
    SearchLimits,
    SearchResult,
    SearchStatus,
)
from services.application import ApplicationService
from services.experiment import ExperimentSuiteReport, PuzzleCase
from services.measurement import MODE_MEMORY, MODE_TIME
from ui.gui.board import PuzzleBoardCanvas
from ui.gui.complexity_tab import ComplexityTab
from ui.gui.theme import COLORS, apply_ttk_theme, get_fonts
from ui.gui.tree_tab import BFSTreeTab


class _ThreadSafeMailbox:
    """Kotak pesan thread-safe berbasis FIFOQueue buatan sendiri dan threading.Lock."""

    __slots__ = ("_queue", "_lock")

    def __init__(self) -> None:
        self._queue: FIFOQueue[Dict[str, Any]] = FIFOQueue()
        self._lock = threading.Lock()

    def put(self, message: Dict[str, Any]) -> None:
        with self._lock:
            self._queue.append(message)

    def try_get(self) -> Optional[Dict[str, Any]]:
        with self._lock:
            if not self._queue:
                return None
            return self._queue.popleft()


class BFSDesktopApp:
    """Aplikasi GUI desktop Laboratorium BFS — 8-Puzzle."""

    def __init__(self, root: tk.Tk, service: ApplicationService) -> None:
        self.root = root
        self.service = service
        self.fonts = get_fonts()
        self.style = apply_ttk_theme(root)

        self.root.title("Laboratorium BFS — 8-Puzzle")
        self.root.geometry("1180x685")
        self.root.minsize(960, 600)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # Antrean komunikasi thread worker -> thread utama Tkinter (BERBEDA dari frontier BFS).
        self.worker_message_queue: _ThreadSafeMailbox = _ThreadSafeMailbox()
        self._active_job_id: int = 0
        self._job_running: bool = False
        self._active_job_kind: Optional[str] = None
        self._cancel_event: threading.Event = threading.Event()
        self._poll_after_id: Optional[str] = None
        self._playback_after_id: Optional[str] = None
        self._closing: bool = False

        # State aplikasi & hasil aktif
        self._cases: Tuple[PuzzleCase, ...] = self.service.get_cases()
        self._case_map: Dict[str, PuzzleCase] = {c.id: c for c in self._cases}
        self._syncing_input: bool = False

        self._current_case_id: str = "C02_STEP2"
        self._last_result: Optional[SearchResult] = None
        self._last_result_snapshot_state: Optional[Tuple[int, ...]] = None
        self._playback_index: int = 0
        self._is_playing: bool = False

        self._last_sim_result: Optional[SearchResult] = None
        self._sim_index: int = 0

        self._last_benchmark_report: Optional[ExperimentSuiteReport] = None
        self._bench_case_vars: Dict[str, tk.BooleanVar] = {}
        self._scramble_counter: int = 1

        self._build_layout()
        self._load_initial_case()
        self._schedule_queue_poll()

    # ------------------------------------------------------------------
    # Penyusunan layout utama & 4 tab
    # ------------------------------------------------------------------
    def _build_layout(self) -> None:
        outer = ttk.Frame(self.root, style="App.TFrame", padding=(14, 10))
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(1, weight=1)

        # Header atas
        header = ttk.Frame(outer, style="App.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        header.columnconfigure(0, weight=1)

        ttk.Label(
            header,
            text="🧩 Puzzle 8-Angka Pintar (BFS) — Kelompok 1",
            style="Title.TLabel",
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            header,
            text=(
                "Alur Cepat:  ① Pilih Kasus / Susun Papan  ➜  ② Klik 'Cari Solusi BFS'  ➜  ③ Putar Animasi Langkah"
            ),
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        self.header_status_var = tk.StringVar(value="Siap menjalankan eksperimen.")
        ttk.Label(
            header,
            textvariable=self.header_status_var,
            style="Subtitle.TLabel",
        ).grid(row=0, column=1, rowspan=2, sticky="e", padx=(0, 12))

        self.btn_close_gui = ttk.Button(
            header,
            text="Tutup GUI",
            style="Danger.TButton",
            command=self._on_close,
        )
        self.btn_close_gui.grid(row=0, column=2, rowspan=2, sticky="e")

        # Notebook navigasi 4 tab
        self.notebook = ttk.Notebook(outer)
        self.notebook.grid(row=1, column=0, sticky="nsew")

        self.tab_solve = ttk.Frame(self.notebook, style="App.TFrame", padding=10)
        self.tab_sim = ttk.Frame(self.notebook, style="App.TFrame", padding=10)
        self.tab_bench = ttk.Frame(self.notebook, style="App.TFrame", padding=10)
        self.tab_guide = ttk.Frame(self.notebook, style="App.TFrame", padding=10)
        self.tab_tree = BFSTreeTab(self.notebook, fonts=self.fonts)
        self.tab_complexity = ComplexityTab(
            self.notebook,
            service=self.service,
            fonts=self.fonts,
            get_active_board=lambda: (self.text_state_var.get(), self._last_result),
        )

        self.notebook.add(self.tab_solve, text="  1. Selesaikan Puzzle  ")
        self.notebook.add(self.tab_sim, text="  2. Cara Kerja BFS (Simulasi)  ")
        self.notebook.add(self.tab_bench, text="  3. Uji Waktu & Memori (UAS)  ")
        self.notebook.add(self.tab_guide, text="  4. Panduan Mudah  ")
        self.notebook.add(self.tab_tree, text="  5. Pohon Pencarian BFS (FIFO)  ")
        self.notebook.add(self.tab_complexity, text="  6. Kompleksitas Teoritis  ")
        self.notebook.bind("<<NotebookTabChanged>>", self._on_notebook_tab_changed)

        self._build_solve_tab()
        self._build_simulation_tab()
        self._build_benchmark_tab()
        self._build_guide_tab()

    def _on_notebook_tab_changed(self, _event: Any = None) -> None:
        selected = str(self.notebook.select())
        if selected == str(self.tab_tree):
            val = self.service.parse_and_validate_text(self.text_state_var.get())
            if val.is_valid and val.state is not None:
                self.tab_tree.set_start_state(val.state)
        elif selected == str(self.tab_complexity):
            self.tab_complexity.sync_from_main_tab(silent=True)

    # ------------------------------------------------------------------
    # TAB 1: PENYELESAIAN
    # ------------------------------------------------------------------
    def _build_solve_tab(self) -> None:
        self.tab_solve.columnconfigure(0, weight=3)
        self.tab_solve.columnconfigure(1, weight=4)
        self.tab_solve.columnconfigure(2, weight=4)
        self.tab_solve.rowconfigure(0, weight=1)

        # --- Kolom Kiri: Area Input & Konfigurasi Ringkas ---
        left_card = ttk.Frame(self.tab_solve, style="Card.TFrame", padding=10)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        left_card.columnconfigure(0, weight=1)

        ttk.Label(left_card, text="1. Pilih atau Buat Soal", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 6)
        )

        ttk.Label(left_card, text="Pilih contoh soal siap pakai:", style="CardBody.TLabel").grid(
            row=1, column=0, sticky="w"
        )
        self.case_combo_var = tk.StringVar()
        case_labels = [f"{c.id} — {c.name}" for c in self._cases] + [
            "MANUAL — Buat Soal Sendiri (Input Custom)"
        ]
        self.case_combo = ttk.Combobox(
            left_card,
            textvariable=self.case_combo_var,
            values=case_labels,
            state="readonly",
        )
        self.case_combo.grid(row=2, column=0, sticky="ew", pady=(3, 8))
        self.case_combo.bind("<<ComboboxSelected>>", self._on_case_selected)

        ttk.Label(
            left_card,
            text="Input grid 3x3 (angka 0 = ruang kosong):",
            style="CardBody.TLabel",
        ).grid(row=3, column=0, sticky="w")

        grid_frame = ttk.Frame(left_card, style="PlainCard.TFrame")
        grid_frame.grid(row=4, column=0, pady=(4, 6))
        self.grid_vars: List[tk.StringVar] = []
        self.grid_entries: List[ttk.Entry] = []
        for idx in range(9):
            r, c = divmod(idx, 3)
            var = tk.StringVar()
            entry = ttk.Entry(
                grid_frame,
                textvariable=var,
                width=4,
                justify="center",
                font=self.fonts["heading"],
            )
            entry.grid(row=r, column=c, padx=3, pady=3)
            var.trace_add("write", lambda *_args: self._on_grid_edited())
            self.grid_vars.append(var)
            self.grid_entries.append(entry)

        ttk.Label(
            left_card,
            text="Atau ketik 9 angka (spasi / rapat / '_' = kosong):",
            style="CardMuted.TLabel",
        ).grid(row=5, column=0, sticky="w")
        self.text_state_var = tk.StringVar()
        self.text_state_entry = ttk.Entry(
            left_card,
            textvariable=self.text_state_var,
            font=self.fonts["mono"],
        )
        self.text_state_entry.grid(row=6, column=0, sticky="ew", pady=(3, 6))
        self.text_state_var.trace_add("write", lambda *_args: self._on_text_edited())

        input_btn_row = ttk.Frame(left_card, style="PlainCard.TFrame")
        input_btn_row.grid(row=7, column=0, sticky="ew", pady=(0, 6))
        input_btn_row.columnconfigure(0, weight=1)
        input_btn_row.columnconfigure(1, weight=1)
        input_btn_row.columnconfigure(2, weight=1)
        self.btn_validate = ttk.Button(
            input_btn_row,
            text="Cek Input",
            style="Secondary.TButton",
            command=self._on_validate_clicked,
        )
        self.btn_validate.grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self.btn_scramble = ttk.Button(
            input_btn_row,
            text="Acak Soal",
            style="Teal.TButton",
            command=self._on_scramble_clicked,
        )
        self.btn_scramble.grid(row=0, column=1, sticky="ew", padx=3)
        self.btn_restore = ttk.Button(
            input_btn_row,
            text="Reset Soal",
            style="Secondary.TButton",
            command=self._on_restore_example_clicked,
        )
        self.btn_restore.grid(row=0, column=2, sticky="ew", padx=(3, 0))

        self.validation_label = tk.Label(
            left_card,
            text="Belum divalidasi.",
            bg=COLORS["bg_subtle"],
            fg=COLORS["text_secondary"],
            font=self.fonts["small"],
            justify="left",
            wraplength=260,
            anchor="w",
            padx=8,
            pady=6,
        )
        self.validation_label.grid(row=8, column=0, sticky="ew", pady=(0, 8))

        # Baris bawah kiri: Batas pencarian + Mini papan Goal Tetap berdampingan
        bottom_left = ttk.Frame(left_card, style="PlainCard.TFrame")
        bottom_left.grid(row=9, column=0, sticky="ew", pady=(4, 0))
        bottom_left.columnconfigure(0, weight=1)

        limits_frame = ttk.Frame(bottom_left, style="PlainCard.TFrame")
        limits_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        limits_frame.columnconfigure(1, weight=1)

        ttk.Label(limits_frame, text="Batas waktu (dtk):", style="CardMuted.TLabel").grid(
            row=0, column=0, sticky="w", pady=2
        )
        self.max_sec_var = tk.StringVar(
            value=""
            if self.service.get_limits().max_seconds is None
            else f"{self.service.get_limits().max_seconds:g}"
        )
        ttk.Entry(limits_frame, textvariable=self.max_sec_var, width=9).grid(
            row=0, column=1, sticky="ew", padx=(4, 0), pady=2
        )

        ttk.Label(limits_frame, text="Batas state:", style="CardMuted.TLabel").grid(
            row=1, column=0, sticky="w", pady=2
        )
        self.max_states_var = tk.StringVar(
            value=""
            if self.service.get_limits().max_states is None
            else str(self.service.get_limits().max_states)
        )
        ttk.Entry(limits_frame, textvariable=self.max_states_var, width=9).grid(
            row=1, column=1, sticky="ew", padx=(4, 0), pady=2
        )
        ttk.Label(
            limits_frame,
            text="Kosong = tanpa batas.",
            style="CardMuted.TLabel",
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(2, 0))

        goal_box = ttk.Frame(bottom_left, style="PlainCard.TFrame")
        goal_box.grid(row=0, column=1, sticky="ne")
        ttk.Label(
            goal_box,
            text="Goal Tetap:",
            style="CardMuted.TLabel",
        ).pack(anchor="w")
        self.goal_mini_board = PuzzleBoardCanvas(
            goal_box, cell_size=28, gap=3, padding=4, compact=True
        )
        self.goal_mini_board.pack(anchor="w", pady=(2, 0))
        self.goal_mini_board.render_state(GOAL_STATE, is_goal_highlight=True)

        # --- Kolom Tengah: Papan Utama, Kontrol & Pemutar Solusi ---
        center_card = ttk.Frame(self.tab_solve, style="Card.TFrame", padding=10)
        center_card.grid(row=0, column=1, sticky="nsew", padx=4)
        center_card.columnconfigure(0, weight=1)

        ttk.Label(center_card, text="2. Papan 8-Puzzle & Pemutar Solusi", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w"
        )

        self.board_stage_var = tk.StringVar(
            value="Papan Awal (Tips: klik ubin di samping 0 untuk menggeser manual)"
        )
        ttk.Label(
            center_card,
            textvariable=self.board_stage_var,
            style="CardMuted.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(2, 6))

        self.main_board = PuzzleBoardCanvas(
            center_card,
            cell_size=72,
            gap=6,
            padding=8,
            compact=False,
            on_tile_click=self._on_board_tile_clicked,
        )
        self.main_board.grid(row=2, column=0, pady=(2, 6))

        self.move_desc_var = tk.StringVar(
            value="Klik 'Jalankan BFS' untuk mencari jalur solusi optimal."
        )
        tk.Label(
            center_card,
            textvariable=self.move_desc_var,
            bg=COLORS["bg_subtle"],
            fg=COLORS["text_primary"],
            font=self.fonts["body"],
            wraplength=330,
            justify="center",
            padx=8,
            pady=6,
        ).grid(row=3, column=0, sticky="ew", pady=(0, 8))

        # Progress bar indeterminate untuk pencarian BFS
        self.solve_progress = ttk.Progressbar(
            center_card,
            mode="indeterminate",
            style="Accent.Horizontal.TProgressbar",
        )
        self.solve_progress.grid(row=4, column=0, sticky="ew", pady=(0, 8))

        # Tombol kontrol utama
        ctrl_frame = ttk.Frame(center_card, style="PlainCard.TFrame")
        ctrl_frame.grid(row=5, column=0, sticky="ew", pady=(0, 8))
        for col_i in range(3):
            ctrl_frame.columnconfigure(col_i, weight=1)

        self.btn_run_bfs = ttk.Button(
            ctrl_frame,
            text="Jalankan BFS",
            style="Primary.TButton",
            command=self._on_run_bfs_clicked,
        )
        self.btn_run_bfs.grid(row=0, column=0, sticky="ew", padx=(0, 4), pady=2)

        self.btn_cancel_bfs = ttk.Button(
            ctrl_frame,
            text="Batalkan",
            style="Danger.TButton",
            command=self._on_cancel_clicked,
            state="disabled",
        )
        self.btn_cancel_bfs.grid(row=0, column=1, sticky="ew", padx=4, pady=2)

        self.btn_reset = ttk.Button(
            ctrl_frame,
            text="Reset",
            style="Secondary.TButton",
            command=self._on_reset_clicked,
        )
        self.btn_reset.grid(row=0, column=2, sticky="ew", padx=(4, 0), pady=2)

        self.btn_view_solution = ttk.Button(
            ctrl_frame,
            text="Lihat Solusi",
            style="Teal.TButton",
            command=self._on_view_solution_clicked,
            state="disabled",
        )
        self.btn_view_solution.grid(row=1, column=0, sticky="ew", padx=(0, 4), pady=2)

        self.btn_open_sim = ttk.Button(
            ctrl_frame,
            text="Simulasi BFS",
            style="Secondary.TButton",
            command=self._on_jump_to_sim_clicked,
        )
        self.btn_open_sim.grid(row=1, column=1, sticky="ew", padx=4, pady=2)

        self.btn_export_solve = ttk.Button(
            ctrl_frame,
            text="Ekspor CSV",
            style="Secondary.TButton",
            command=self._on_export_solve_clicked,
            state="disabled",
        )
        self.btn_export_solve.grid(row=1, column=2, sticky="ew", padx=(4, 0), pady=2)

        # Pemutar langkah solusi
        ttk.Separator(center_card, orient="horizontal").grid(
            row=6, column=0, sticky="ew", pady=6
        )
        ttk.Label(
            center_card,
            text="Pemutar Langkah Solusi (dari path BFS nyata):",
            style="CardBody.TLabel",
        ).grid(row=7, column=0, sticky="w")

        self.step_indicator_var = tk.StringVar(value="Langkah ke-0 dari 0")
        ttk.Label(
            center_card,
            textvariable=self.step_indicator_var,
            style="MetricValue.TLabel",
        ).grid(row=8, column=0, sticky="w", pady=(2, 4))

        play_bar = ttk.Frame(center_card, style="PlainCard.TFrame")
        play_bar.grid(row=9, column=0, sticky="ew", pady=(0, 6))
        for i in range(4):
            play_bar.columnconfigure(i, weight=1)

        self.btn_step_start = ttk.Button(
            play_bar, text="<< Awal", style="Secondary.TButton",
            command=self._playback_to_start, state="disabled",
        )
        self.btn_step_start.grid(row=0, column=0, sticky="ew", padx=(0, 3))

        self.btn_step_prev = ttk.Button(
            play_bar, text="< Seb.", style="Secondary.TButton",
            command=self._playback_prev, state="disabled",
        )
        self.btn_step_prev.grid(row=0, column=1, sticky="ew", padx=3)

        self.btn_play_pause = ttk.Button(
            play_bar, text="Putar", style="Teal.TButton",
            command=self._playback_toggle, state="disabled",
        )
        self.btn_play_pause.grid(row=0, column=2, sticky="ew", padx=3)

        self.btn_step_next = ttk.Button(
            play_bar, text="Ber. >", style="Secondary.TButton",
            command=self._playback_next, state="disabled",
        )
        self.btn_step_next.grid(row=0, column=3, sticky="ew", padx=(3, 0))

        speed_row = ttk.Frame(center_card, style="PlainCard.TFrame")
        speed_row.grid(row=10, column=0, sticky="ew")
        ttk.Label(speed_row, text="Jeda putar (ms):", style="CardMuted.TLabel").pack(side="left")
        self.speed_var = tk.IntVar(value=650)
        self.speed_label_var = tk.StringVar(value="650 ms")
        speed_scale = ttk.Scale(
            speed_row,
            from_=150,
            to=1500,
            orient="horizontal",
            variable=self.speed_var,
            command=lambda val: self.speed_label_var.set(f"{int(float(val))} ms"),
        )
        speed_scale.pack(side="left", fill="x", expand=True, padx=8)
        ttk.Label(speed_row, textvariable=self.speed_label_var, style="CardMuted.TLabel").pack(
            side="right"
        )

        # --- Kolom Kanan: Area Hasil & Metrik ---
        right_card = ttk.Frame(self.tab_solve, style="Card.TFrame", padding=12)
        right_card.grid(row=0, column=2, sticky="nsew", padx=(8, 0))
        right_card.columnconfigure(0, weight=1)
        right_card.rowconfigure(4, weight=1)

        ttk.Label(right_card, text="3. Ringkasan Hasil & Metrik", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 6)
        )

        self.status_badge_lbl = tk.Label(
            right_card,
            text="BELUM DIJALANKAN",
            bg=COLORS["bg_subtle"],
            fg=COLORS["text_secondary"],
            font=self.fonts["body_bold"],
            padx=10,
            pady=6,
            anchor="w",
        )
        self.status_badge_lbl.grid(row=1, column=0, sticky="ew", pady=(0, 4))

        self.status_reason_lbl = tk.Label(
            right_card,
            text="Pilih kasus atau masukkan state lalu tekan 'Jalankan BFS'.",
            bg=COLORS["bg_card"],
            fg=COLORS["text_secondary"],
            font=self.fonts["small"],
            justify="left",
            wraplength=320,
            anchor="w",
        )
        self.status_reason_lbl.grid(row=2, column=0, sticky="ew", pady=(0, 8))

        # Tabel metrik kunci
        metrics_box = ttk.Frame(right_card, style="PlainCard.TFrame")
        metrics_box.grid(row=3, column=0, sticky="ew")
        metrics_box.columnconfigure(1, weight=1)

        self.metric_vars: Dict[str, tk.StringVar] = {}
        metric_specs = [
            ("solution_length", "Langkah Terpendek (solution_length)"),
            ("discovered", "Posisi Ditemukan (discovered)"),
            ("checked", "Posisi Diperiksa (checked)"),
            ("expanded", "Posisi Dikembangkan (expanded)"),
            ("generated", "Cabang Dicoba (generated)"),
            ("max_frontier", "Antrean Terpadat (max_frontier)"),
            ("elapsed", "Waktu Inti BFS (elapsed_ns)"),
            ("total_req", "Waktu Total Permintaan"),
            ("memory", "Puncak Memori Python (tracemalloc)"),
            ("mode", "Mode Eksekusi"),
        ]
        for r_idx, (key, label) in enumerate(metric_specs):
            ttk.Label(metrics_box, text=label + ":", style="CardMuted.TLabel").grid(
                row=r_idx, column=0, sticky="w", pady=3
            )
            var = tk.StringVar(value="-")
            self.metric_vars[key] = var
            ttk.Label(metrics_box, textvariable=var, style="CardBody.TLabel").grid(
                row=r_idx, column=1, sticky="e", pady=3
            )

        # Daftar urutan gerakan solusi
        moves_card = ttk.Frame(right_card, style="PlainCard.TFrame")
        moves_card.grid(row=4, column=0, sticky="nsew", pady=(10, 0))
        moves_card.columnconfigure(0, weight=1)
        moves_card.rowconfigure(1, weight=1)

        ttk.Label(
            moves_card,
            text="Daftar Gerakan Solusi (perpindahan ruang kosong 0):",
            style="CardBody.TLabel",
        ).grid(row=0, column=0, sticky="w", pady=(0, 4))

        self.moves_text = tk.Text(
            moves_card,
            height=6,
            width=36,
            wrap="word",
            font=self.fonts["small"],
            bg=COLORS["bg_subtle"],
            fg=COLORS["text_primary"],
            relief="flat",
            padx=8,
            pady=6,
            state="disabled",
        )
        self.moves_text.grid(row=1, column=0, sticky="nsew")

    # ------------------------------------------------------------------
    # TAB 2: SIMULASI BFS
    # ------------------------------------------------------------------
    def _build_simulation_tab(self) -> None:
        self.tab_sim.columnconfigure(0, weight=1)
        self.tab_sim.rowconfigure(2, weight=1)

        # Banner penjelasan perbedaan urutan pencarian vs jalur solusi
        banner = tk.Label(
            self.tab_sim,
            text=(
                "PERBEDAAN PENTING — Urutan Pencarian BFS vs Jalur Solusi: "
                "Tab ini menampilkan proses pencarian BFS lapis demi lapis (setiap state yang dikeluarkan "
                "dari antrean FIFO via popleft()). Jalur solusi pada tab Penyelesaian hanya memuat "
                "rantai parent optimal dari Goal kembali ke State Awal, sehingga jauh lebih pendek."
            ),
            bg=COLORS["status_info_bg"],
            fg=COLORS["status_info_fg"],
            font=self.fonts["body"],
            justify="left",
            wraplength=1040,
            anchor="w",
            padx=10,
            pady=8,
        )
        banner.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        # Kontrol simulasi
        top_bar = ttk.Frame(self.tab_sim, style="Card.TFrame", padding=10)
        top_bar.grid(row=1, column=0, sticky="ew", pady=(0, 8))

        self.btn_run_sim = ttk.Button(
            top_bar,
            text="Jalankan Simulasi BFS (Kasus Aktif)",
            style="Primary.TButton",
            command=self._on_run_simulation_clicked,
        )
        self.btn_run_sim.pack(side="left", padx=(0, 6))

        self.btn_sim_prev = ttk.Button(
            top_bar,
            text="< Langkah Sebelumnya",
            style="Secondary.TButton",
            command=self._sim_prev,
            state="disabled",
        )
        self.btn_sim_prev.pack(side="left", padx=4)

        self.btn_sim_next = ttk.Button(
            top_bar,
            text="Langkah Berikutnya >",
            style="Secondary.TButton",
            command=self._sim_next,
            state="disabled",
        )
        self.btn_sim_next.pack(side="left", padx=4)

        ttk.Label(top_bar, text="Lompat ke:", style="CardMuted.TLabel").pack(
            side="left", padx=(12, 4)
        )
        self.sim_jump_var = tk.StringVar(value="1")
        ttk.Entry(top_bar, textvariable=self.sim_jump_var, width=6).pack(side="left")
        self.btn_sim_jump = ttk.Button(
            top_bar,
            text="Pergi",
            style="Secondary.TButton",
            command=self._sim_jump,
            state="disabled",
        )
        self.btn_sim_jump.pack(side="left", padx=4)

        self.sim_info_var = tk.StringVar(value="Belum ada log simulasi.")
        ttk.Label(top_bar, textvariable=self.sim_info_var, style="CardBody.TLabel").pack(
            side="right"
        )

        # Konten utama simulasi (2 kolom)
        sim_body = ttk.Frame(self.tab_sim, style="App.TFrame")
        sim_body.grid(row=2, column=0, sticky="nsew")
        sim_body.columnconfigure(0, weight=2)
        sim_body.columnconfigure(1, weight=5)
        sim_body.rowconfigure(0, weight=1)

        # Kiri: Papan dequeue + penghitung berjalan
        sim_left = ttk.Frame(sim_body, style="Card.TFrame", padding=12)
        sim_left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        ttk.Label(
            sim_left,
            text="State Diambil dari Antrean (popleft)",
            style="CardHeading.TLabel",
        ).pack(anchor="w")
        self.sim_depth_var = tk.StringVar(value="Kedalaman (depth): -")
        ttk.Label(sim_left, textvariable=self.sim_depth_var, style="MetricValue.TLabel").pack(
            anchor="w", pady=(2, 8)
        )

        self.sim_board = PuzzleBoardCanvas(
            sim_left, cell_size=64, gap=6, padding=8, compact=False
        )
        self.sim_board.pack(pady=(0, 10))

        self.sim_counters_var = tk.StringVar(
            value="discovered: -\nchecked: -\nexpanded: -\ngenerated: -\nmax_frontier: -"
        )
        tk.Label(
            sim_left,
            textvariable=self.sim_counters_var,
            bg=COLORS["bg_subtle"],
            fg=COLORS["text_primary"],
            font=self.fonts["mono"],
            justify="left",
            anchor="w",
            padx=10,
            pady=8,
        ).pack(fill="x")

        self.sim_trunc_var = tk.StringVar(value="")
        tk.Label(
            sim_left,
            textvariable=self.sim_trunc_var,
            bg=COLORS["bg_card"],
            fg=COLORS["status_warn_fg"],
            font=self.fonts["small"],
            wraplength=240,
            justify="left",
        ).pack(fill="x", pady=(8, 0))

        # Kanan: Tabel Kandidat Tetangga + Cuplikan Antrean FIFO
        sim_right = ttk.Frame(sim_body, style="Card.TFrame", padding=12)
        sim_right.grid(row=0, column=1, sticky="nsew")
        sim_right.columnconfigure(0, weight=1)
        sim_right.rowconfigure(1, weight=1)
        sim_right.rowconfigure(3, weight=1)

        ttk.Label(
            sim_right,
            text="Kandidat Tetangga (urutan wajib: UP, DOWN, LEFT, RIGHT):",
            style="CardHeading.TLabel",
        ).grid(row=0, column=0, sticky="w", pady=(0, 4))

        self.sim_cand_tree = ttk.Treeview(
            sim_right,
            columns=("move", "state", "depth", "outcome"),
            show="headings",
            height=5,
        )
        self.sim_cand_tree.heading("move", text="Arah Ruang Kosong")
        self.sim_cand_tree.heading("state", text="State Kandidat")
        self.sim_cand_tree.heading("depth", text="Kedalaman")
        self.sim_cand_tree.heading("outcome", text="Keputusan BFS")
        self.sim_cand_tree.column("move", width=130, anchor="w")
        self.sim_cand_tree.column("state", width=170, anchor="center")
        self.sim_cand_tree.column("depth", width=80, anchor="center")
        self.sim_cand_tree.column("outcome", width=210, anchor="w")
        self.sim_cand_tree.grid(row=1, column=0, sticky="nsew", pady=(0, 10))

        self.sim_frontier_title_var = tk.StringVar(
            value="Cuplikan Antrean FIFO (frontier) setelah langkah ini:"
        )
        ttk.Label(
            sim_right,
            textvariable=self.sim_frontier_title_var,
            style="CardHeading.TLabel",
        ).grid(row=2, column=0, sticky="w", pady=(0, 4))

        self.sim_frontier_text = tk.Text(
            sim_right,
            height=8,
            font=self.fonts["mono"],
            bg=COLORS["bg_subtle"],
            fg=COLORS["text_primary"],
            relief="flat",
            padx=8,
            pady=6,
            state="disabled",
        )
        self.sim_frontier_text.grid(row=3, column=0, sticky="nsew")

    # ------------------------------------------------------------------
    # TAB 3: BENCHMARK (PENGUKURAN FORMAL TERISOLASI)
    # ------------------------------------------------------------------
    def _build_benchmark_tab(self) -> None:
        self.tab_bench.columnconfigure(0, weight=1)
        self.tab_bench.rowconfigure(2, weight=1)

        info_banner = tk.Label(
            self.tab_bench,
            text=(
                "ISOLASI PENGUKURAN FORMAL: Benchmark dijalankan dalam proses worker Python terpisah "
                "tanpa GUI (python -m services.benchmark_worker). Waktu startup proses, komunikasi, dan "
                "rendering GUI tidak masuk waktu inti BFS. Anggaran memori bersifat evaluasi hasil, "
                "bukan batas RAM keras sistem operasi."
            ),
            bg=COLORS["status_info_bg"],
            fg=COLORS["status_info_fg"],
            font=self.fonts["small"],
            justify="left",
            wraplength=1040,
            anchor="w",
            padx=10,
            pady=7,
        )
        info_banner.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        # Panel konfigurasi benchmark
        cfg_card = ttk.Frame(self.tab_bench, style="Card.TFrame", padding=12)
        cfg_card.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        cfg_card.columnconfigure(0, weight=2)
        cfg_card.columnconfigure(1, weight=3)

        # Kiri: Parameter pengukuran
        left_p = ttk.Frame(cfg_card, style="PlainCard.TFrame")
        left_p.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        ttk.Label(left_p, text="Konfigurasi Sesi Pengukuran", style="CardHeading.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 6)
        )

        ttk.Label(left_p, text="Mode pengukuran:", style="CardBody.TLabel").grid(
            row=1, column=0, sticky="w", pady=3
        )
        self.bench_mode_var = tk.StringVar(value=MODE_TIME)
        mode_frame = ttk.Frame(left_p, style="PlainCard.TFrame")
        mode_frame.grid(row=1, column=1, sticky="w", pady=3)
        ttk.Radiobutton(
            mode_frame,
            text="Waktu (perf_counter_ns, tracemalloc OFF)",
            variable=self.bench_mode_var,
            value=MODE_TIME,
            command=lambda: self.bench_reps_var.set(str(self.service.config.time_runs)),
        ).pack(anchor="w")
        ttk.Radiobutton(
            mode_frame,
            text="Memori (tracemalloc terpisah)",
            variable=self.bench_mode_var,
            value=MODE_MEMORY,
            command=lambda: self.bench_reps_var.set(str(self.service.config.memory_runs)),
        ).pack(anchor="w")

        ttk.Label(left_p, text="Device ID:", style="CardBody.TLabel").grid(
            row=2, column=0, sticky="w", pady=3
        )
        self.bench_device_var = tk.StringVar(value=self.service.active_device_id)
        ttk.Combobox(
            left_p,
            textvariable=self.bench_device_var,
            values=["LOCAL_DEV", "L1", "L2", "L3", "L4", "A1"],
            width=16,
        ).grid(row=2, column=1, sticky="w", pady=3)

        ttk.Label(left_p, text="Warm-up (mode waktu):", style="CardBody.TLabel").grid(
            row=3, column=0, sticky="w", pady=3
        )
        self.bench_warmup_var = tk.StringVar(value=str(self.service.config.warmup_runs))
        ttk.Entry(left_p, textvariable=self.bench_warmup_var, width=8).grid(
            row=3, column=1, sticky="w", pady=3
        )

        ttk.Label(left_p, text="Pengulangan terukur:", style="CardBody.TLabel").grid(
            row=4, column=0, sticky="w", pady=3
        )
        self.bench_reps_var = tk.StringVar(value=str(self.service.config.time_runs))
        ttk.Entry(left_p, textvariable=self.bench_reps_var, width=8).grid(
            row=4, column=1, sticky="w", pady=3
        )

        dev_note = (
            "Default pengembangan sementara aktif (config/experiment.json)."
            if self.service.config.is_temporary_dev_default
            else f"Versi konfigurasi: {self.service.config.config_version}"
        )
        ttk.Label(left_p, text=dev_note, style="CardMuted.TLabel").grid(
            row=5, column=0, columnspan=2, sticky="w", pady=(4, 0)
        )

        # Kanan: Pilihan kasus & tombol aksi
        right_p = ttk.Frame(cfg_card, style="PlainCard.TFrame")
        right_p.grid(row=0, column=1, sticky="nsew")
        right_p.columnconfigure(0, weight=1)

        ttk.Label(right_p, text="Pilih Kasus Pengukuran:", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 4)
        )

        checks_frame = ttk.Frame(right_p, style="PlainCard.TFrame")
        checks_frame.grid(row=1, column=0, sticky="ew")
        for idx, case in enumerate(self._cases):
            var = tk.BooleanVar(value=case.benchmark_default)
            self._bench_case_vars[case.id] = var
            cb = ttk.Checkbutton(
                checks_frame,
                text=f"{case.id} — {case.name}",
                variable=var,
            )
            cb.grid(row=idx // 2, column=idx % 2, sticky="w", padx=(0, 12), pady=1)

        btn_row = ttk.Frame(right_p, style="PlainCard.TFrame")
        btn_row.grid(row=2, column=0, sticky="ew", pady=(8, 4))

        self.btn_run_bench = ttk.Button(
            btn_row,
            text="Jalankan Benchmark Terisolasi",
            style="Primary.TButton",
            command=self._on_run_benchmark_clicked,
        )
        self.btn_run_bench.pack(side="left", padx=(0, 6))

        self.btn_cancel_bench = ttk.Button(
            btn_row,
            text="Batalkan",
            style="Danger.TButton",
            command=self._on_cancel_clicked,
            state="disabled",
        )
        self.btn_cancel_bench.pack(side="left", padx=4)

        self.btn_export_bench = ttk.Button(
            btn_row,
            text="Ekspor CSV Benchmark",
            style="Teal.TButton",
            command=self._on_export_benchmark_clicked,
            state="disabled",
        )
        self.btn_export_bench.pack(side="left", padx=4)

        self.bench_progress_var = tk.DoubleVar(value=0.0)
        self.bench_progress = ttk.Progressbar(
            right_p,
            mode="determinate",
            maximum=100.0,
            variable=self.bench_progress_var,
            style="Accent.Horizontal.TProgressbar",
        )
        self.bench_progress.grid(row=3, column=0, sticky="ew", pady=(4, 2))

        self.bench_status_var = tk.StringVar(
            value="Belum ada benchmark dijalankan. Progres dihitung berdasarkan kasus yang benar-benar selesai."
        )
        ttk.Label(right_p, textvariable=self.bench_status_var, style="CardMuted.TLabel").grid(
            row=4, column=0, sticky="w"
        )

        # Tabel hasil benchmark
        res_card = ttk.Frame(self.tab_bench, style="Card.TFrame", padding=10)
        res_card.grid(row=2, column=0, sticky="nsew")
        res_card.columnconfigure(0, weight=1)
        res_card.rowconfigure(0, weight=1)

        cols = (
            "case_id",
            "status",
            "solved",
            "sol_len",
            "discovered",
            "checked",
            "max_frontier",
            "median_metric",
            "range_metric",
        )
        self.bench_tree = ttk.Treeview(res_card, columns=cols, show="headings")
        headers = {
            "case_id": ("Kasus", 110),
            "status": ("Status", 130),
            "solved": ("SOLVED/Total", 95),
            "sol_len": ("Langkah", 70),
            "discovered": ("discovered", 85),
            "checked": ("checked", 80),
            "max_frontier": ("max_frontier", 90),
            "median_metric": ("Median (ms / MiB)", 150),
            "range_metric": ("Min — Maks & Catatan", 220),
        }
        for cid, (title, width) in headers.items():
            self.bench_tree.heading(cid, text=title)
            self.bench_tree.column(cid, width=width, anchor="center")
        self.bench_tree.column("case_id", anchor="w")
        self.bench_tree.column("range_metric", anchor="w")

        scroll_y = ttk.Scrollbar(res_card, orient="vertical", command=self.bench_tree.yview)
        self.bench_tree.configure(yscrollcommand=scroll_y.set)
        self.bench_tree.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")

    # ------------------------------------------------------------------
    # TAB 4: PANDUAN
    # ------------------------------------------------------------------
    def _build_guide_tab(self) -> None:
        self.tab_guide.columnconfigure(0, weight=1)
        self.tab_guide.rowconfigure(0, weight=1)

        card = ttk.Frame(self.tab_guide, style="Card.TFrame", padding=12)
        card.grid(row=0, column=0, sticky="nsew")
        card.columnconfigure(0, weight=1)
        card.rowconfigure(0, weight=1)

        guide_text = tk.Text(
            card,
            wrap="word",
            font=self.fonts["body"],
            bg=COLORS["bg_card"],
            fg=COLORS["text_primary"],
            relief="flat",
            padx=12,
            pady=10,
        )
        scroll = ttk.Scrollbar(card, orient="vertical", command=guide_text.yview)
        guide_text.configure(yscrollcommand=scroll.set)
        guide_text.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

        content = (
            "PANDUAN RINGKAS — LABORATORIUM BFS 8-PUZZLE\n"
            "======================================================================\n\n"
            "1. MODEL 8-PUZZLE DAN ARAH GERAKAN\n"
            "   - Papan berukuran 3x3 berisi angka 0 sampai 8 (masing-masing tepat 1 kali).\n"
            "   - Angka 0 melambangkan ruang kosong.\n"
            "   - Goal tetap: (1, 2, 3, 4, 5, 6, 7, 8, 0).\n"
            "   - Urutan pemeriksaan tetangga wajib: UP (Atas), DOWN (Bawah), LEFT (Kiri), RIGHT (Kanan).\n"
            "   - Arah gerakan selalu merujuk pada perpindahan RUANG KOSONG (0). Misalnya,\n"
            "     'Kanan (RIGHT)' berarti ruang kosong berpindah ke kanan dan bertukar tempat\n"
            "     dengan angka di sebelah kanannya.\n\n"
            "2. DEFINISI METRIK YANG KONSISTEN\n"
            "   - discovered      : Jumlah state unik di records/markList (termasuk state awal).\n"
            "   - checked         : Jumlah state yang di-dequeue dan diperiksa (termasuk goal).\n"
            "   - expanded        : Jumlah state bukan goal yang mulai dikembangkan.\n"
            "   - generated       : Jumlah seluruh kandidat tetangga legal (termasuk duplikat\n"
            "                       dan kandidat yang ditolak batas state).\n"
            "   - max_frontier    : Ukuran maksimum antrean FIFO selama pencarian.\n"
            "   - solution_length : Jumlah perpindahan solusi = len(moves) = len(path) - 1.\n"
            "                       Bukan sama dengan checked!\n\n"
            "3. KASUS ACUAN UTAMA (C02_STEP2: 1 2 3 4 5 6 0 7 8)\n"
            "   Dengan urutan UP, DOWN, LEFT, RIGHT dan goal test saat dequeue:\n"
            "   - Status          : SOLVED\n"
            "   - Panjang solusi  : 2 langkah (Kanan/RIGHT, Kanan/RIGHT)\n"
            "   - discovered=14, checked=7, expanded=6, generated=18, max_frontier=8.\n\n"
            "4. PEMISAHAN TIGA MODE EKSEKUSI\n"
            "   - Mode Demonstrasi : Tab Penyelesaian & Simulasi BFS (boleh memakai pemutar,\n"
            "     sorotan, dan observer log).\n"
            "   - Mode Waktu Formal: Tab Benchmark -> Waktu. Dijalankan pada proses worker\n"
            "     terpisah tanpa GUI dengan perf_counter_ns() dan tracemalloc NONAKTIF.\n"
            "   - Mode Memori Formal: Tab Benchmark -> Memori. Sesi terpisah dengan tracemalloc\n"
            "     pada proses worker terisolasi. Mengukur puncak alokasi Python, bukan total\n"
            "     RAM seluruh aplikasi.\n\n"
            "5. ARTI STATUS PENCARIAN\n"
            "   - SOLVED        : Goal ditemukan dengan jumlah langkah minimum.\n"
            "   - INVALID_INPUT : Input ditolak sebelum BFS (metrik 0, waktu NA).\n"
            "   - UNSOLVABLE    : Inversi ganjil (ditolak sebelum BFS) atau antrean habis.\n"
            "   - TIME_LIMIT    : Batas waktu kooperatif tercapai (bukan bukti unsolvable).\n"
            "   - STATE_LIMIT   : Batas state unik tercapai saat hendak menambah state baru.\n"
            "   - CANCELLED     : Pencarian dibatalkan oleh pengguna.\n\n"
            "6. DOKUMENTASI LENGKAP\n"
            "   Lihat docs/MULAI_DI_SINI.md, docs/PANDUAN_TAHAP_3.md, dan docs/PANDUAN_DEMO.md\n"
            "   pada folder proyek untuk panduan 14 langkah bertahap dan bahan presentasi.\n"
        )
        guide_text.insert("1.0", content)
        guide_text.configure(state="disabled")

    # ------------------------------------------------------------------
    # Sinkronisasi Input & Validasi
    # ------------------------------------------------------------------
    def _load_initial_case(self) -> None:
        default_idx = 0
        for idx, case in enumerate(self._cases):
            if case.id == "C02_STEP2":
                default_idx = idx
                break
        self.case_combo.current(default_idx)
        self._apply_case(self._cases[default_idx])

    def _apply_case(self, case: PuzzleCase) -> None:
        self._current_case_id = case.id
        self._set_input_values(case.state)
        self._clear_solve_result_for_input_change()
        self._validate_and_preview_current_input()

    def _set_input_values(self, raw_state: Tuple[Any, ...]) -> None:
        self._syncing_input = True
        try:
            for idx in range(9):
                val = str(raw_state[idx]) if idx < len(raw_state) else ""
                self.grid_vars[idx].set(val)
            self.text_state_var.set(" ".join(str(x) for x in raw_state))
        finally:
            self._syncing_input = False

    def _on_case_selected(self, _event: Any = None) -> None:
        idx = self.case_combo.current()
        if 0 <= idx < len(self._cases):
            self._apply_case(self._cases[idx])
        elif idx == len(self._cases):
            self._activate_manual_input_mode()

    def _activate_manual_input_mode(self) -> None:
        """Mengaktifkan mode input manual agar pengguna dapat menyusun soal sendiri."""
        self._syncing_input = True
        try:
            for var in self.grid_vars:
                var.set("")
            self.text_state_var.set("")
            self._current_case_id = "MANUAL"
        finally:
            self._syncing_input = False
        self._clear_solve_result_for_input_change()
        self.validation_label.configure(
            text="Mode input manual: isi 9 angka (0-8) pada grid 3x3 atau kolom teks di bawah.",
            bg=COLORS["bg_subtle"],
            fg=COLORS["text_secondary"],
        )
        self.header_status_var.set("Mode input manual aktif.")
        self.grid_entries[0].focus_set()

    def _on_grid_edited(self) -> None:
        if self._syncing_input:
            return
        self._syncing_input = True
        try:
            tokens = [v.get().strip() for v in self.grid_vars]
            self.text_state_var.set(" ".join(tokens))
            self._current_case_id = "MANUAL"
            self.case_combo.current(len(self._cases))
        finally:
            self._syncing_input = False
        self._clear_solve_result_for_input_change()

    def _on_text_edited(self) -> None:
        if self._syncing_input:
            return
        self._syncing_input = True
        try:
            raw_txt = self.text_state_var.get().strip()
            if len(raw_txt) == 9 and all(("0" <= ch <= "9") or ch == "_" for ch in raw_txt):
                parts = ["0" if ch == "_" else ch for ch in raw_txt]
            else:
                parts = [
                    "0" if tok == "_" else tok
                    for tok in raw_txt.replace(",", " ").replace(";", " ").split()
                ]
            for idx in range(9):
                self.grid_vars[idx].set(parts[idx] if idx < len(parts) else "")
            self._current_case_id = "MANUAL"
            self.case_combo.current(len(self._cases))
        finally:
            self._syncing_input = False
        self._clear_solve_result_for_input_change()
        val = self.service.parse_and_validate_text(self.text_state_var.get())
        if val.is_valid and val.state is not None:
            self._validate_and_preview_current_input()

    def _clear_solve_result_for_input_change(self) -> None:
        """Memastikan hasil lama tidak pernah dianggap milik input baru."""
        self._stop_playback()
        self._last_result = None
        self._last_result_snapshot_state = None
        self._playback_index = 0
        self.btn_view_solution.configure(state="disabled")
        self.btn_export_solve.configure(state="disabled")
        self._set_playback_controls_enabled(False)
        self.step_indicator_var.set("Langkah ke-0 dari 0")
        self.board_stage_var.set("Menampilkan: Papan Awal (belum dijalankan)")
        self.move_desc_var.set("Input berubah. Klik 'Jalankan BFS' untuk menghitung hasil terbaru.")
        self.status_badge_lbl.configure(
            text="MENUNGGU EKSEKUSI",
            bg=COLORS["bg_subtle"],
            fg=COLORS["text_secondary"],
        )
        self.status_reason_lbl.configure(
            text="Hasil lama dibersihkan agar selalu sinkron dengan papan input saat ini."
        )
        for var in self.metric_vars.values():
            var.set("-")
        self._set_moves_text("")

    def _validate_and_preview_current_input(self) -> Optional[Tuple[int, ...]]:
        text = self.text_state_var.get()
        val = self.service.parse_and_validate_text(text)
        if not val.is_valid or val.state is None:
            self.validation_label.configure(
                text=f"[INPUT SALAH] {val.error_message}",
                bg=COLORS["status_err_bg"],
                fg=COLORS["status_err_fg"],
            )
            return None

        state = val.state
        inv = count_inversions(state)
        solvable = is_solvable(state, self.service.config.goal_state)
        if solvable:
            self.validation_label.configure(
                text=f"[VALID] State valid. Inversi = {inv} (genap -> dapat diselesaikan).",
                bg=COLORS["status_ok_bg"],
                fg=COLORS["status_ok_fg"],
            )
        else:
            self.validation_label.configure(
                text=f"[VALID TETAPI UNSOLVABLE] Inversi = {inv} (ganjil -> BFS tidak akan dijalankan).",
                bg=COLORS["status_warn_bg"],
                fg=COLORS["status_warn_fg"],
            )
        self.main_board.render_state(
            state, is_goal_highlight=(state == self.service.config.goal_state)
        )
        return state

    def _on_validate_clicked(self) -> None:
        self._validate_and_preview_current_input()

    def _on_scramble_clicked(self) -> None:
        if self._job_running:
            return
        seed = 20261200 + self._scramble_counter
        self._scramble_counter += 1
        scrambled = scramble_from_goal(steps=10, seed=seed, goal=self.service.config.goal_state)
        self._current_case_id = "ACAK"
        self._set_input_values(scrambled)
        self._clear_solve_result_for_input_change()
        self._validate_and_preview_current_input()
        self.move_desc_var.set(
            "Soal acak valid berhasil dibuat! Klik 'Jalankan BFS' atau geser ubin di papan."
        )

    def _on_board_tile_clicked(self, clicked_idx: int) -> None:
        """Memungkinkan pengguna mengklik ubin di sebelah kotak kosong untuk menggesernya."""
        if self._job_running or self._is_playing:
            return
        val = self.service.parse_and_validate_text(self.text_state_var.get())
        if not val.is_valid or val.state is None:
            return
        prev_state = val.state
        zero_idx = prev_state.index(0)
        if clicked_idx == zero_idx:
            return
        zr, zc = zero_idx // BOARD_SIZE, zero_idx % BOARD_SIZE
        cr, cc = clicked_idx // BOARD_SIZE, clicked_idx % BOARD_SIZE
        if abs(zr - cr) + abs(zc - cc) != 1:
            return

        tiles = list(prev_state)
        moved_tile = tiles[clicked_idx]
        tiles[zero_idx], tiles[clicked_idx] = tiles[clicked_idx], tiles[zero_idx]
        next_state = tuple(tiles)

        self._current_case_id = "MANUAL"
        self._set_input_values(next_state)
        self._clear_solve_result_for_input_change()

        inv = count_inversions(next_state)
        self.validation_label.configure(
            text=f"[VALID] Ubin {moved_tile} digeser manual. Inversi = {inv} (genap -> dapat diselesaikan).",
            bg=COLORS["status_ok_bg"],
            fg=COLORS["status_ok_fg"],
        )
        self.board_stage_var.set("Papan Soal Buatan Anda (klik ubin lain atau tekan Jalankan BFS)")
        self.move_desc_var.set(
            f"Anda menggeser ubin [{moved_tile}] ke kotak kosong. Klik 'Jalankan BFS' untuk solusi!"
        )
        self.main_board.animate_transition(
            prev_state,
            next_state,
            highlight_tile=moved_tile,
            is_goal_highlight=(next_state == self.service.config.goal_state),
        )

    def _on_restore_example_clicked(self) -> None:
        idx = self.case_combo.current()
        if 0 <= idx < len(self._cases):
            self._apply_case(self._cases[idx])
        else:
            self._load_initial_case()

    def _parse_limits_from_ui(self) -> SearchLimits:
        sec_raw = self.max_sec_var.get().strip()
        st_raw = self.max_states_var.get().strip()

        if sec_raw == "" or sec_raw.lower() in ("none", "null"):
            max_sec: Optional[float] = None
        else:
            try:
                max_sec = float(sec_raw)
            except ValueError as exc:
                raise ConfigurationError(
                    f"Batas waktu '{sec_raw}' bukan angka valid."
                ) from exc

        if st_raw == "" or st_raw.lower() in ("none", "null"):
            max_st: Optional[int] = None
        else:
            if "." in st_raw or st_raw.lower() in ("true", "false"):
                raise ConfigurationError(
                    f"Batas state '{st_raw}' harus bilangan bulat minimal 1."
                )
            try:
                max_st = int(st_raw)
            except ValueError as exc:
                raise ConfigurationError(
                    f"Batas state '{st_raw}' bukan bilangan bulat valid."
                ) from exc

        return SearchLimits(max_seconds=max_sec, max_states=max_st)

    # ------------------------------------------------------------------
    # Kontrol Eksekusi Worker (Non-Blocking & Thread-Safe)
    # ------------------------------------------------------------------
    def _set_busy_state(self, busy: bool, kind: Optional[str] = None) -> None:
        self._job_running = busy
        self._active_job_kind = kind if busy else None

        state_idle = "disabled" if busy else "normal"
        state_busy = "normal" if busy else "disabled"

        self.btn_run_bfs.configure(state=state_idle)
        self.btn_run_sim.configure(state=state_idle)
        self.btn_run_bench.configure(state=state_idle)
        self.btn_validate.configure(state=state_idle)
        self.btn_scramble.configure(state=state_idle)
        self.btn_restore.configure(state=state_idle)
        self.btn_cancel_bfs.configure(state=state_busy)
        self.btn_cancel_bench.configure(state=state_busy)

        if busy and kind in ("solve", "simulate"):
            self.solve_progress.start(12)
        else:
            self.solve_progress.stop()

    def _on_run_bfs_clicked(self) -> None:
        if self._job_running:
            return

        try:
            limits = self._parse_limits_from_ui()
            self.service.update_limits(limits.max_seconds, limits.max_states)
        except ConfigurationError as exc:
            messagebox.showerror("Kesalahan Konfigurasi", str(exc), parent=self.root)
            return

        # Snapshot input saat tombol ditekan!
        raw_text = self.text_state_var.get()
        val = self.service.parse_and_validate_text(raw_text)
        snapshot_case_id = self._current_case_id

        if not val.is_valid or val.state is None:
            # Tetap tampilkan status INVALID_INPUT secara terstruktur tanpa crash
            self._validate_and_preview_current_input()
            invalid_res = self.service.solve_puzzle([], limits=limits, case_id=snapshot_case_id)
            invalid_res = SearchResult(
                status=SearchStatus.INVALID_INPUT,
                status_reason=val.error_message or invalid_res.status_reason,
                start_state=None,
                goal_state=invalid_res.goal_state,
                path=(),
                moves=(),
                metrics=invalid_res.metrics,
                limits=limits,
                bfs_executed=False,
                measurement_mode="demo",
                total_request_ns=invalid_res.total_request_ns,
                case_id=snapshot_case_id,
            )
            self._display_solve_result(invalid_res)
            return

        snapshot_state = val.state
        self._validate_and_preview_current_input()
        self._stop_playback()

        self._active_job_id += 1
        job_id = self._active_job_id
        self._cancel_event = threading.Event()
        cancel_ev = self._cancel_event

        self._set_busy_state(True, kind="solve")
        self.header_status_var.set("Menjalankan pencarian BFS...")
        self.move_desc_var.set("Sedang mencari solusi dengan BFS (GUI tetap responsif)...")

        def worker() -> None:
            try:
                res = self.service.solve_puzzle(
                    snapshot_state,
                    limits=limits,
                    case_id=snapshot_case_id,
                    should_cancel=cancel_ev.is_set,
                )
                self.worker_message_queue.put(
                    {"type": "solve_done", "job_id": job_id, "result": res}
                )
            except Exception as exc:  # noqa: BLE001
                self.worker_message_queue.put(
                    {"type": "error", "job_id": job_id, "message": str(exc)}
                )

        threading.Thread(target=worker, daemon=True).start()

    def _on_jump_to_sim_clicked(self) -> None:
        self.notebook.select(self.tab_sim)
        if not self._job_running:
            self._on_run_simulation_clicked()

    def _on_run_simulation_clicked(self) -> None:
        if self._job_running:
            return

        try:
            limits = self._parse_limits_from_ui()
        except ConfigurationError as exc:
            messagebox.showerror("Kesalahan Konfigurasi", str(exc), parent=self.root)
            return

        val = self.service.parse_and_validate_text(self.text_state_var.get())
        if not val.is_valid or val.state is None:
            messagebox.showwarning(
                "Input Tidak Valid",
                val.error_message or "Perbaiki input puzzle terlebih dahulu.",
                parent=self.root,
            )
            return

        snapshot_state = val.state
        snapshot_case_id = self._current_case_id

        self._active_job_id += 1
        job_id = self._active_job_id
        self._cancel_event = threading.Event()
        cancel_ev = self._cancel_event

        self._set_busy_state(True, kind="simulate")
        self.header_status_var.set("Merekam simulasi BFS...")
        self.sim_info_var.set("Menjalankan simulasi BFS...")

        def worker() -> None:
            try:
                sim_res = self.service.simulate_bfs(
                    snapshot_state,
                    limits=limits,
                    case_id=snapshot_case_id,
                    should_cancel=cancel_ev.is_set,
                )
                self.worker_message_queue.put(
                    {"type": "sim_done", "job_id": job_id, "result": sim_res}
                )
            except Exception as exc:  # noqa: BLE001
                self.worker_message_queue.put(
                    {"type": "error", "job_id": job_id, "message": str(exc)}
                )

        threading.Thread(target=worker, daemon=True).start()

    def _on_run_benchmark_clicked(self) -> None:
        if self._job_running:
            return

        try:
            limits = self._parse_limits_from_ui()
            warmup = int(self.bench_warmup_var.get().strip())
            reps = int(self.bench_reps_var.get().strip())
            device_id = self.bench_device_var.get().strip()
            self.service.set_device_id(device_id)
        except (ValueError, ConfigurationError) as exc:
            messagebox.showerror("Kesalahan Konfigurasi Benchmark", str(exc), parent=self.root)
            return

        selected_cases = [
            c for c in self._cases if self._bench_case_vars.get(c.id, tk.BooleanVar()).get()
        ]
        if not selected_cases:
            messagebox.showwarning(
                "Tidak Ada Kasus Dipilih",
                "Pilih minimal satu kasus pengujian pada daftar centang.",
                parent=self.root,
            )
            return

        mode = self.bench_mode_var.get()
        self._active_job_id += 1
        job_id = self._active_job_id
        self._cancel_event = threading.Event()
        cancel_ev = self._cancel_event

        self._set_busy_state(True, kind="benchmark")
        self.btn_export_bench.configure(state="disabled")
        self.bench_progress_var.set(0.0)
        self.bench_status_var.set(
            f"Memulai benchmark '{mode}' terisolasi pada {len(selected_cases)} kasus..."
        )
        self.header_status_var.set(f"Benchmark ({mode}) berjalan di worker terisolasi...")

        def on_progress(done: int, total: int, msg: str) -> None:
            pct = (done / total) * 100.0 if total > 0 else 0.0
            self.worker_message_queue.put(
                {
                    "type": "bench_progress",
                    "job_id": job_id,
                    "percent": pct,
                    "message": f"[{done}/{total} | {pct:.0f}%] {msg}",
                }
            )

        def worker() -> None:
            try:
                report = self.service.run_benchmark(
                    cases=selected_cases,
                    mode=mode,
                    limits=limits,
                    device_id=device_id,
                    warmup_runs=warmup,
                    repetitions=reps,
                    isolated_worker=True,
                    should_cancel=cancel_ev.is_set,
                    progress_callback=on_progress,
                )
                self.worker_message_queue.put(
                    {"type": "bench_done", "job_id": job_id, "report": report}
                )
            except Exception as exc:  # noqa: BLE001
                self.worker_message_queue.put(
                    {"type": "error", "job_id": job_id, "message": str(exc)}
                )

        threading.Thread(target=worker, daemon=True).start()

    def _on_cancel_clicked(self) -> None:
        if not self._job_running:
            return
        self._cancel_event.set()
        self.header_status_var.set("Mengirim permintaan pembatalan...")

    def _on_reset_clicked(self) -> None:
        if self._job_running:
            self._cancel_event.set()
            self._active_job_id += 1
            self._set_busy_state(False)
        self._stop_playback()
        self._clear_solve_result_for_input_change()
        self._validate_and_preview_current_input()
        self.header_status_var.set("Tampilan dan hasil telah direset.")

    # ------------------------------------------------------------------
    # Pengambilan Pesan Worker pada Thread Utama (after)
    # ------------------------------------------------------------------
    def _schedule_queue_poll(self) -> None:
        if self._closing:
            return
        self._poll_worker_messages()
        self._poll_after_id = self.root.after(45, self._schedule_queue_poll)

    def _poll_worker_messages(self) -> None:
        while True:
            msg = self.worker_message_queue.try_get()
            if msg is None:
                break

            # Abaikan pesan dari job lama yang sudah diganti/direset.
            if msg.get("job_id") != self._active_job_id:
                continue

            msg_type = msg.get("type")
            if msg_type == "solve_done":
                self._set_busy_state(False)
                self._display_solve_result(msg["result"])
            elif msg_type == "sim_done":
                self._set_busy_state(False)
                self._display_simulation_result(msg["result"])
            elif msg_type == "bench_progress":
                self.bench_progress_var.set(msg["percent"])
                self.bench_status_var.set(msg["message"])
            elif msg_type == "bench_done":
                self._set_busy_state(False)
                self._display_benchmark_report(msg["report"])
            elif msg_type == "error":
                self._set_busy_state(False)
                self.header_status_var.set("Terjadi kesalahan saat eksekusi.")
                messagebox.showerror("Kesalahan Eksekusi", msg["message"], parent=self.root)

    # ------------------------------------------------------------------
    # Tampilan Hasil Solve & Pemutar Langkah
    # ------------------------------------------------------------------
    def _display_solve_result(self, result: SearchResult) -> None:
        self._last_result = result
        self._last_result_snapshot_state = result.start_state
        self._playback_index = 0
        self._stop_playback()

        label = STATUS_LABELS_ID.get(result.status, result.status.value)
        if result.status == SearchStatus.SOLVED:
            bg, fg = COLORS["status_ok_bg"], COLORS["status_ok_fg"]
        elif result.status in (
            SearchStatus.TIME_LIMIT,
            SearchStatus.STATE_LIMIT,
            SearchStatus.CANCELLED,
        ):
            bg, fg = COLORS["status_warn_bg"], COLORS["status_warn_fg"]
        else:
            bg, fg = COLORS["status_err_bg"], COLORS["status_err_fg"]

        self.status_badge_lbl.configure(text=label, bg=bg, fg=fg)
        self.status_reason_lbl.configure(text=result.status_reason)

        m = result.metrics
        self.metric_vars["solution_length"].set(
            str(m.solution_length) if m.solution_length is not None else "NA"
        )
        self.metric_vars["discovered"].set(f"{m.discovered:,}")
        self.metric_vars["checked"].set(f"{m.checked:,}")
        self.metric_vars["expanded"].set(f"{m.expanded:,}")
        self.metric_vars["generated"].set(f"{m.generated:,}")
        self.metric_vars["max_frontier"].set(f"{m.max_frontier:,}")

        if not result.bfs_executed:
            self.metric_vars["elapsed"].set("NA (BFS tidak dijalankan)")
        elif m.elapsed_ms is not None and m.elapsed_ns is not None:
            self.metric_vars["elapsed"].set(f"{m.elapsed_ms:.4f} ms ({m.elapsed_ns:,} ns)")
        else:
            self.metric_vars["elapsed"].set("NA")

        if result.total_request_ms is not None:
            self.metric_vars["total_req"].set(f"{result.total_request_ms:.4f} ms")
        else:
            self.metric_vars["total_req"].set("NA")

        self.metric_vars["memory"].set("NA (gunakan tab Benchmark -> Memori)")
        self.metric_vars["mode"].set("Demonstrasi / Interaktif")

        self.btn_export_solve.configure(state="normal")
        self.header_status_var.set(f"Selesai: {result.status.value}")

        if result.status == SearchStatus.SOLVED:
            lines = [
                f"{idx}. {describe_move_effect(result.path[idx - 1], result.path[idx], mv)}"
                for idx, mv in enumerate(result.moves, start=1)
            ]
            if not lines:
                lines = ["State awal sudah merupakan goal (0 langkah perpindahan)."]
            self._set_moves_text("\n".join(lines))
            self.btn_view_solution.configure(state="normal")
            self._set_playback_controls_enabled(len(result.moves) > 0)
            self._render_playback_step(0)
        else:
            self._set_moves_text("Tidak ada jalur solusi (status bukan SOLVED).")
            self.btn_view_solution.configure(state="disabled")
            self._set_playback_controls_enabled(False)
            self.step_indicator_var.set("Langkah ke-0 dari 0")
            self.move_desc_var.set(result.status_reason)

    def _set_moves_text(self, text: str) -> None:
        self.moves_text.configure(state="normal")
        self.moves_text.delete("1.0", "end")
        self.moves_text.insert("1.0", text)
        self.moves_text.configure(state="disabled")

    def _set_playback_controls_enabled(self, enabled: bool) -> None:
        st = "normal" if enabled else "disabled"
        self.btn_step_start.configure(state=st)
        self.btn_step_prev.configure(state=st)
        self.btn_play_pause.configure(state=st)
        self.btn_step_next.configure(state=st)

    def _render_playback_step(
        self,
        step_idx: int,
        *,
        animate_from_idx: Optional[int] = None,
    ) -> None:
        if self._last_result is None or self._last_result.status != SearchStatus.SOLVED:
            return
        path = self._last_result.path
        moves = self._last_result.moves
        total = len(moves)
        step_idx = max(0, min(step_idx, total))
        self._playback_index = step_idx

        current_state = path[step_idx]
        moved_tile: Optional[int] = None
        if step_idx > 0:
            moved_tile = find_moved_tile(path[step_idx - 1], current_state)

        is_goal = step_idx == total
        if (
            animate_from_idx is not None
            and 0 <= animate_from_idx <= total
            and abs(step_idx - animate_from_idx) == 1
        ):
            prev_st = path[animate_from_idx]
            anim_tile = find_moved_tile(prev_st, current_state)
            self.main_board.animate_transition(
                prev_st,
                current_state,
                highlight_tile=anim_tile,
                is_goal_highlight=is_goal,
            )
        else:
            self.main_board.render_state(
                current_state,
                highlight_tile=moved_tile,
                is_goal_highlight=is_goal,
            )
        self.step_indicator_var.set(f"Langkah ke-{step_idx} dari {total}")

        if step_idx == 0 and total == 0:
            self.board_stage_var.set("Menampilkan: State Awal = Goal Tercapai")
            self.move_desc_var.set("State awal sudah sama dengan Goal (0 perpindahan).")
        elif step_idx == 0:
            self.board_stage_var.set("Menampilkan: Keadaan Awal (Langkah 0)")
            self.move_desc_var.set(
                f"Solusi optimal terdiri dari {total} langkah. Tekan 'Berikutnya' atau 'Putar'."
            )
        else:
            mv = moves[step_idx - 1]
            stage = "Goal Tercapai" if is_goal else f"Keadaan Langkah ke-{step_idx}"
            self.board_stage_var.set(f"Menampilkan: {stage}")
            self.move_desc_var.set(describe_move_effect(path[step_idx - 1], current_state, mv))

    def _on_view_solution_clicked(self) -> None:
        if self._last_result is None or self._last_result.status != SearchStatus.SOLVED:
            return
        if len(self._last_result.moves) == 0:
            self._render_playback_step(0)
            return
        self._render_playback_step(0)
        if not self._is_playing:
            self._playback_toggle()

    def _playback_to_start(self) -> None:
        self._stop_playback()
        self._render_playback_step(0)

    def _playback_prev(self) -> None:
        self._stop_playback()
        old_idx = self._playback_index
        self._render_playback_step(old_idx - 1, animate_from_idx=old_idx)

    def _playback_next(self) -> None:
        self._stop_playback()
        old_idx = self._playback_index
        self._render_playback_step(old_idx + 1, animate_from_idx=old_idx)

    def _playback_toggle(self) -> None:
        if self._last_result is None or self._last_result.status != SearchStatus.SOLVED:
            return
        if self._is_playing:
            self._stop_playback()
            return
        if self._playback_index >= len(self._last_result.moves):
            self._render_playback_step(0)
        self._is_playing = True
        self.btn_play_pause.configure(text="Jeda")
        self._schedule_next_playback_frame()

    def _schedule_next_playback_frame(self) -> None:
        if not self._is_playing or self._closing:
            return
        delay_ms = max(150, int(self.speed_var.get()))
        self._playback_after_id = self.root.after(delay_ms, self._advance_playback_frame)

    def _advance_playback_frame(self) -> None:
        self._playback_after_id = None
        if not self._is_playing or self._last_result is None:
            return
        total = len(self._last_result.moves)
        if self._playback_index < total:
            old_idx = self._playback_index
            self._render_playback_step(old_idx + 1, animate_from_idx=old_idx)
            if self._playback_index < total:
                self._schedule_next_playback_frame()
            else:
                self._stop_playback()
        else:
            self._stop_playback()

    def _stop_playback(self) -> None:
        self._is_playing = False
        if self._playback_after_id is not None:
            try:
                self.root.after_cancel(self._playback_after_id)
            except tk.TclError:
                pass
            self._playback_after_id = None
        self.btn_play_pause.configure(text="Putar")

    # ------------------------------------------------------------------
    # Tampilan Simulasi BFS
    # ------------------------------------------------------------------
    def _display_simulation_result(self, sim_result: SearchResult) -> None:
        self._last_sim_result = sim_result
        self._sim_index = 0
        self.header_status_var.set(f"Simulasi BFS selesai ({sim_result.status.value}).")

        if not sim_result.bfs_executed or not sim_result.simulation_events:
            self.sim_info_var.set(f"BFS tidak dijalankan ({sim_result.status.value}).")
            self.sim_depth_var.set(sim_result.status_reason)
            self.btn_sim_prev.configure(state="disabled")
            self.btn_sim_next.configure(state="disabled")
            self.btn_sim_jump.configure(state="disabled")
            return

        if sim_result.simulation_truncated:
            self.sim_trunc_var.set(
                f"Catatan: Log dibatasi {len(sim_result.simulation_events)} langkah pertama "
                f"dari total {sim_result.simulation_total_steps:,} langkah dequeue BFS."
            )
        else:
            self.sim_trunc_var.set(
                f"Seluruh {len(sim_result.simulation_events)} langkah dequeue BFS terekam penuh."
            )

        self.btn_sim_prev.configure(state="normal")
        self.btn_sim_next.configure(state="normal")
        self.btn_sim_jump.configure(state="normal")
        self._render_sim_step(0)

    def _render_sim_step(self, idx: int) -> None:
        if self._last_sim_result is None or not self._last_sim_result.simulation_events:
            return
        events = self._last_sim_result.simulation_events
        idx = max(0, min(idx, len(events) - 1))
        self._sim_index = idx
        ev: BFSStepEvent = events[idx]

        self.sim_info_var.set(
            f"Langkah dequeue ke-{ev.step_number} dari {len(events)} terekam"
        )
        self.sim_jump_var.set(str(ev.step_number))
        goal_tag = " — GOAL DITEMUKAN SAAT DEQUEUE!" if ev.is_goal else ""
        self.sim_depth_var.set(f"Kedalaman (depth) = {ev.depth}{goal_tag}")
        self.sim_board.render_state(ev.current_state, is_goal_highlight=ev.is_goal)

        self.sim_counters_var.set(
            f"discovered   : {ev.discovered:,}\n"
            f"checked      : {ev.checked:,}\n"
            f"expanded     : {ev.expanded:,}\n"
            f"generated    : {ev.generated:,}\n"
            f"max_frontier : {ev.max_frontier:,}"
        )

        for item in self.sim_cand_tree.get_children():
            self.sim_cand_tree.delete(item)

        if ev.is_goal:
            self.sim_cand_tree.insert(
                "",
                "end",
                values=(
                    "-",
                    format_state_inline(ev.current_state),
                    str(ev.depth),
                    "GOAL: tidak dikembangkan lagi",
                ),
            )
        else:
            outcome_map = {
                "NEW": "BARU -> Catat parent & masuk antrean",
                "DUPLICATE": "DUPLIKAT -> Sudah di records, diabaikan",
                "REJECTED_STATE_LIMIT": "DITOLAK -> Batas max_states tercapai",
            }
            for cand in ev.candidates:
                self.sim_cand_tree.insert(
                    "",
                    "end",
                    values=(
                        format_move_id(cand.move),
                        format_state_inline(cand.state),
                        str(cand.depth),
                        outcome_map.get(cand.outcome, cand.outcome),
                    ),
                )

        self.sim_frontier_title_var.set(
            f"Cuplikan Antrean FIFO (frontier) setelah langkah ini "
            f"(ukuran antrean = {ev.frontier_size_after:,}):"
        )
        frontier_lines: List[str] = []
        if not ev.frontier_preview:
            frontier_lines.append("(antrean kosong)")
        else:
            for pos, st in enumerate(ev.frontier_preview, start=1):
                frontier_lines.append(f"{pos:>2}. [{format_state_inline(st)}]")
            if ev.frontier_size_after > len(ev.frontier_preview):
                rem = ev.frontier_size_after - len(ev.frontier_preview)
                frontier_lines.append(f"... dan {rem:,} state lainnya di antrean FIFO.")

        self.sim_frontier_text.configure(state="normal")
        self.sim_frontier_text.delete("1.0", "end")
        self.sim_frontier_text.insert("1.0", "\n".join(frontier_lines))
        self.sim_frontier_text.configure(state="disabled")

    def _sim_prev(self) -> None:
        self._render_sim_step(self._sim_index - 1)

    def _sim_next(self) -> None:
        self._render_sim_step(self._sim_index + 1)

    def _sim_jump(self) -> None:
        if self._last_sim_result is None or not self._last_sim_result.simulation_events:
            return
        raw = self.sim_jump_var.get().strip()
        if not raw.isdigit():
            messagebox.showwarning("Input Lompat", "Masukkan nomor langkah bulat positif.", parent=self.root)
            return
        self._render_sim_step(int(raw) - 1)

    # ------------------------------------------------------------------
    # Tampilan Benchmark & Ekspor CSV
    # ------------------------------------------------------------------
    def _display_benchmark_report(self, report: ExperimentSuiteReport) -> None:
        self._last_benchmark_report = report
        for row in self.bench_tree.get_children():
            self.bench_tree.delete(row)

        for cr in report.case_reports:
            s = cr.summary
            statuses = ", ".join(f"{k}:{v}" for k, v in s["status_counts"].items())
            sol_len = str(s["solution_length"]) if s["solution_length"] is not None else "NA"

            if report.mode == MODE_TIME:
                if s.get("solved_median_ms") is not None:
                    med = f"{s['solved_median_ms']:.4f} ms"
                    rng = f"{s['solved_min_ms']:.4f} — {s['solved_max_ms']:.4f} ms (khusus SOLVED)"
                else:
                    med = "NA"
                    rng = "Tidak ada run SOLVED"
            else:
                if s.get("solved_median_mib") is not None:
                    med = f"{s['solved_median_mib']:.4f} MiB"
                    budget = s.get("memory_evaluation_budget_mib")
                    ok_b = s.get("within_memory_evaluation_budget")
                    b_txt = (
                        f" | Anggaran eval {budget} MiB: {'OK' if ok_b else 'LEBIH'}"
                        if budget is not None and ok_b is not None
                        else ""
                    )
                    rng = f"{s['solved_min_mib']:.4f} — {s['solved_max_mib']:.4f} MiB{b_txt}"
                else:
                    med = "NA"
                    rng = "Tidak ada run SOLVED"

            self.bench_tree.insert(
                "",
                "end",
                values=(
                    cr.case_id,
                    statuses,
                    f"{s['solved_runs']}/{s['total_runs']}",
                    sol_len,
                    f"{s['discovered']:,}",
                    f"{s['checked']:,}",
                    f"{s['max_frontier']:,}",
                    med,
                    rng,
                ),
            )

        if report.cancelled:
            self.bench_status_var.set(
                f"Benchmark dibatalkan pengguna setelah {len(report.case_reports)} kasus selesai."
            )
            self.header_status_var.set("Benchmark dibatalkan pengguna.")
        else:
            self.bench_progress_var.set(100.0)
            self.bench_status_var.set(
                f"Benchmark ({report.mode}) selesai | Run ID: {report.run_id} | "
                f"Device: {report.device_id} | Worker terisolasi: Ya"
            )
            self.header_status_var.set(f"Benchmark ({report.mode}) selesai.")

        if report.case_reports:
            self.btn_export_bench.configure(state="normal")

    def _on_export_solve_clicked(self) -> None:
        if self._last_result is None:
            return
        try:
            path = self.service.export_search_result(self._last_result)
            messagebox.showinfo(
                "Ekspor CSV Berhasil",
                f"File hasil berhasil disimpan di:\n{path}",
                parent=self.root,
            )
        except OSError as exc:
            messagebox.showerror("Gagal Mengekspor CSV", str(exc), parent=self.root)

    def _on_export_benchmark_clicked(self) -> None:
        if self._last_benchmark_report is None:
            return
        try:
            path = self.service.export_benchmark_report(self._last_benchmark_report)
            messagebox.showinfo(
                "Ekspor CSV Benchmark Berhasil",
                f"Seluruh hasil mentah pengulangan berhasil disimpan di:\n{path}",
                parent=self.root,
            )
        except OSError as exc:
            messagebox.showerror("Gagal Mengekspor CSV", str(exc), parent=self.root)

    # ------------------------------------------------------------------
    # Penutupan Aman
    # ------------------------------------------------------------------
    def _on_close(self) -> None:
        self._closing = True
        self._cancel_event.set()
        self._stop_playback()
        self.tab_tree.cleanup()
        self.main_board.cancel_animation()
        self.sim_board.cancel_animation()
        self.goal_mini_board.cancel_animation()
        if self._poll_after_id is not None:
            try:
                self.root.after_cancel(self._poll_after_id)
            except tk.TclError:
                pass
            self._poll_after_id = None
        self.root.destroy()


def launch_gui(service: Optional[ApplicationService] = None) -> int:
    """Membuka jendela utama GUI desktop Tkinter."""
    app_service = service if service is not None else ApplicationService()
    root = tk.Tk()
    BFSDesktopApp(root, app_service)
    root.mainloop()
    return 0
