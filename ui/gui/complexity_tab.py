"""Tab 6 GUI Desktop: Perhitungan Kompleksitas Teoritis BFS (Big-O, Ω, Θ, Time & Space).

Fitur utama:
1. Fleksibel terhadap input pengguna:
   - Mode Papan Input (otomatis dari papan 8-Puzzle aktif di Tab 1 atau input manual).
   - Mode Parameter Teoritis Bebas (dimensi n x n, branching factor b, kedalaman d,
     estimasi byte/state, dan anggaran evaluasi memori MiB).
2. Menampilkan kelima aspek kompleksitas secara jelas:
   - Big-O (batas atas / worst-case)
   - Big-Ω (batas bawah / best-case)
   - Big-Θ (batas ketat / tight bound)
   - Time Complexity (evaluasi numerik deret geometri S(b,d), V+E, V+2E, dan aktual)
   - Space Complexity (estimasi b^d, V, byte/KiB/MiB/GiB vs anggaran evaluasi)
3. Tabel rincian per komponen kode nyata, tabel simulasi pertumbuhan kedalaman,
   grafik batang logaritmik dinamis, serta laporan penurunan matematis lengkap.
"""

from __future__ import annotations

import math
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable, Dict, List, Optional, Tuple

from domain.puzzle import count_inversions, is_solvable, manhattan_distance
from domain.search_models import SearchResult, SearchStatus
from services.application import ApplicationService
from services.complexity import (
    TheoreticalComplexityReport,
    average_branching_factor,
    compute_theoretical_complexity,
    format_big_number,
    format_bytes_human,
    geometric_sum_exact,
    puzzle_graph_stats,
    safe_power,
)
from ui.gui.theme import COLORS

GetBoardFn = Callable[[], Tuple[str, Optional[SearchResult]]]


class ComplexityTab(ttk.Frame):
    """Tab GUI fleksibel untuk perhitungan kompleksitas teoritis & empiris BFS."""

    def __init__(
        self,
        parent: tk.Widget,
        *,
        service: ApplicationService,
        fonts: Dict[str, Tuple[str, int, str]],
        get_active_board: Optional[GetBoardFn] = None,
    ) -> None:
        super().__init__(parent, style="App.TFrame", padding=10)
        self.service = service
        self.fonts = fonts
        self._get_active_board = get_active_board
        self._last_report: Optional[TheoreticalComplexityReport] = None
        self._last_board_result: Optional[SearchResult] = None
        self._last_board_state: Optional[Tuple[int, ...]] = None

        default_budget = self.service.config.memory_evaluation_budget_mib or 256.0
        self._default_budget_mib = float(default_budget)

        # Variabel input fleksibel
        self.mode_var = tk.StringVar(value="board")
        self.board_text_var = tk.StringVar(value="1 2 3 4 5 6 0 7 8")
        self.dim_var = tk.StringVar(value="3")
        self.b_var = tk.StringVar(value="2.6667")
        self.d_var = tk.StringVar(value="2")
        self.bytes_var = tk.StringVar(value="222")
        self.budget_var = tk.StringVar(value=f"{self._default_budget_mib:g}")
        self.auto_sync_var = tk.BooleanVar(value=True)

        # Variabel ringkasan 5 kartu kompleksitas
        self.card_vars: Dict[str, tk.StringVar] = {
            "bigo_time": tk.StringVar(value="-"),
            "bigo_space": tk.StringVar(value="-"),
            "omega_time": tk.StringVar(value="-"),
            "omega_space": tk.StringVar(value="-"),
            "theta_time": tk.StringVar(value="-"),
            "theta_space": tk.StringVar(value="-"),
            "time_num": tk.StringVar(value="-"),
            "time_sub": tk.StringVar(value="-"),
            "space_num": tk.StringVar(value="-"),
            "space_sub": tk.StringVar(value="-"),
        }
        self.status_banner_var = tk.StringVar(
            value="Pilih mode input lalu klik 'Hitung Kompleksitas' untuk melihat penurunan lengkap."
        )

        self._build_ui()
        self.recalculate(run_bfs_if_board=False)

    # ------------------------------------------------------------------
    # Penyusunan Antarmuka Tab 6
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # --- BARIS 0: Panel Input Fleksibel ---
        input_card = ttk.Frame(self, style="Card.TFrame", padding=10)
        input_card.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        input_card.columnconfigure(0, weight=3)
        input_card.columnconfigure(1, weight=4)

        # Kiri: Pilih Mode & Preset
        mode_col = ttk.Frame(input_card, style="PlainCard.TFrame")
        mode_col.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        mode_col.columnconfigure(1, weight=1)

        ttk.Label(
            mode_col,
            text="1. Sumber Input Fleksibel",
            style="CardHeading.TLabel",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))

        rb_frame = ttk.Frame(mode_col, style="PlainCard.TFrame")
        rb_frame.grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 4))
        ttk.Radiobutton(
            rb_frame,
            text="Dari Papan 8-Puzzle",
            variable=self.mode_var,
            value="board",
            command=self._on_mode_changed,
        ).pack(side="left", padx=(0, 12))
        ttk.Radiobutton(
            rb_frame,
            text="Parameter Teoritis Bebas",
            variable=self.mode_var,
            value="manual",
            command=self._on_mode_changed,
        ).pack(side="left")

        ttk.Label(mode_col, text="Papan (9 angka):", style="CardBody.TLabel").grid(
            row=2, column=0, sticky="w", pady=2
        )
        self.entry_board = ttk.Entry(
            mode_col,
            textvariable=self.board_text_var,
            font=self.fonts["mono"],
        )
        self.entry_board.grid(row=2, column=1, sticky="ew", padx=(6, 0), pady=2)

        preset_row = ttk.Frame(mode_col, style="PlainCard.TFrame")
        preset_row.grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 2))
        ttk.Label(preset_row, text="Preset cepat:", style="CardMuted.TLabel").pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(
            preset_row,
            text="2×2 (3-Puzzle)",
            style="Secondary.TButton",
            command=lambda: self._apply_preset(dim=2, d=6),
        ).pack(side="left", padx=2)
        ttk.Button(
            preset_row,
            text="3×3 (8-Puzzle)",
            style="Secondary.TButton",
            command=lambda: self._apply_preset(dim=3, d=16),
        ).pack(side="left", padx=2)
        ttk.Button(
            preset_row,
            text="4×4 (15-Puzzle)",
            style="Secondary.TButton",
            command=lambda: self._apply_preset(dim=4, d=20),
        ).pack(side="left", padx=2)

        # Kanan: Parameter Numerik & Tombol Aksi
        param_col = ttk.Frame(input_card, style="PlainCard.TFrame")
        param_col.grid(row=0, column=1, sticky="nsew")
        for c in range(6):
            param_col.columnconfigure(c, weight=1 if c in (1, 3, 5) else 0)

        ttk.Label(
            param_col,
            text="2. Parameter Kompleksitas (Ubah Sesuai Kebutuhan)",
            style="CardHeading.TLabel",
        ).grid(row=0, column=0, columnspan=6, sticky="w", pady=(0, 4))

        ttk.Label(param_col, text="Dimensi n×n:", style="CardBody.TLabel").grid(
            row=1, column=0, sticky="w", pady=2
        )
        self.entry_dim = ttk.Entry(param_col, textvariable=self.dim_var, width=6, justify="center")
        self.entry_dim.grid(row=1, column=1, sticky="ew", padx=(4, 10), pady=2)

        ttk.Label(param_col, text="Branching b:", style="CardBody.TLabel").grid(
            row=1, column=2, sticky="w", pady=2
        )
        self.entry_b = ttk.Entry(param_col, textvariable=self.b_var, width=8, justify="center")
        self.entry_b.grid(row=1, column=3, sticky="ew", padx=(4, 10), pady=2)

        ttk.Label(param_col, text="Kedalaman d:", style="CardBody.TLabel").grid(
            row=1, column=4, sticky="w", pady=2
        )
        self.entry_d = ttk.Entry(param_col, textvariable=self.d_var, width=6, justify="center")
        self.entry_d.grid(row=1, column=5, sticky="ew", padx=(4, 0), pady=2)

        ttk.Label(param_col, text="Byte/state:", style="CardBody.TLabel").grid(
            row=2, column=0, sticky="w", pady=2
        )
        self.entry_bytes = ttk.Entry(param_col, textvariable=self.bytes_var, width=7, justify="center")
        self.entry_bytes.grid(row=2, column=1, sticky="ew", padx=(4, 10), pady=2)

        ttk.Label(param_col, text="Anggaran (MiB):", style="CardBody.TLabel").grid(
            row=2, column=2, sticky="w", pady=2
        )
        self.entry_budget = ttk.Entry(param_col, textvariable=self.budget_var, width=8, justify="center")
        self.entry_budget.grid(row=2, column=3, sticky="ew", padx=(4, 10), pady=2)

        ttk.Checkbutton(
            param_col,
            text="Auto-b dari n",
            variable=self.auto_sync_var,
        ).grid(row=2, column=4, columnspan=2, sticky="w", padx=(4, 0))

        btn_bar = ttk.Frame(param_col, style="PlainCard.TFrame")
        btn_bar.grid(row=3, column=0, columnspan=6, sticky="ew", pady=(6, 0))

        ttk.Button(
            btn_bar,
            text="Hitung Kompleksitas",
            style="Primary.TButton",
            command=lambda: self.recalculate(run_bfs_if_board=False),
        ).pack(side="left", padx=(0, 6))

        ttk.Button(
            btn_bar,
            text="Hitung + Jalankan BFS Nyata",
            style="Teal.TButton",
            command=lambda: self.recalculate(run_bfs_if_board=True),
        ).pack(side="left", padx=(0, 6))

        ttk.Button(
            btn_bar,
            text="Ambil Papan dari Tab 1",
            style="Secondary.TButton",
            command=self.sync_from_main_tab,
        ).pack(side="left", padx=(0, 6))

        ttk.Button(
            btn_bar,
            text="Set b Rata-rata (4 - 4/n)",
            style="Secondary.TButton",
            command=self._fill_avg_branching,
        ).pack(side="left")

        # Status banner ringkas
        self.status_banner = tk.Label(
            input_card,
            textvariable=self.status_banner_var,
            bg=COLORS["status_info_bg"],
            fg=COLORS["status_info_fg"],
            font=self.fonts["small"],
            justify="left",
            anchor="w",
            padx=8,
            pady=5,
        )
        self.status_banner.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))

        # --- BARIS 1: 5 Kartu Ringkasan (Big-O, Ω, Θ, Time, Space) ---
        cards_row = ttk.Frame(self, style="App.TFrame")
        cards_row.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        for i in range(5):
            cards_row.columnconfigure(i, weight=1)

        card_specs = [
            (
                "Big-O (Worst-Case)",
                COLORS["status_err_fg"],
                COLORS["status_err_bg"],
                "bigo_time",
                "bigo_space",
            ),
            (
                "Big-Ω (Best-Case)",
                COLORS["status_ok_fg"],
                COLORS["status_ok_bg"],
                "omega_time",
                "omega_space",
            ),
            (
                "Big-Θ (Tight Bound)",
                COLORS["accent_primary"],
                COLORS["bg_subtle"],
                "theta_time",
                "theta_space",
            ),
            (
                "Time Complexity",
                COLORS["status_info_fg"],
                COLORS["status_info_bg"],
                "time_num",
                "time_sub",
            ),
            (
                "Space Complexity",
                COLORS["accent_teal"],
                "#CCFBF1",
                "space_num",
                "space_sub",
            ),
        ]

        for idx, (title, fg, bg, v1_key, v2_key) in enumerate(card_specs):
            pad_l = 0 if idx == 0 else 4
            pad_r = 0 if idx == 4 else 4
            frame = tk.Frame(
                cards_row,
                bg=COLORS["bg_card"],
                highlightthickness=1,
                highlightbackground=COLORS["border"],
            )
            frame.grid(row=0, column=idx, sticky="nsew", padx=(pad_l, pad_r))

            tk.Label(
                frame,
                text=title,
                bg=bg,
                fg=fg,
                font=self.fonts["body_bold"],
                anchor="w",
                padx=8,
                pady=4,
            ).pack(fill="x")
            tk.Label(
                frame,
                textvariable=self.card_vars[v1_key],
                bg=COLORS["bg_card"],
                fg=COLORS["text_primary"],
                font=self.fonts["small"],
                anchor="w",
                justify="left",
                wraplength=205,
                padx=8,
                pady=4,
            ).pack(fill="x")
            tk.Label(
                frame,
                textvariable=self.card_vars[v2_key],
                bg=COLORS["bg_card"],
                fg=COLORS["text_secondary"],
                font=self.fonts["small"],
                anchor="w",
                justify="left",
                wraplength=205,
                padx=8,
                pady=4,
            ).pack(fill="x", pady=(0, 4))

        # --- BARIS 2: Area Detail (Sub-notebook: Komponen, Tabel Pertumbuhan, Penurunan) ---
        sub_nb = ttk.Notebook(self)
        sub_nb.grid(row=2, column=0, sticky="nsew")

        tab_comp = ttk.Frame(sub_nb, style="App.TFrame", padding=6)
        tab_growth = ttk.Frame(sub_nb, style="App.TFrame", padding=6)
        tab_report = ttk.Frame(sub_nb, style="App.TFrame", padding=6)

        sub_nb.add(tab_comp, text="  Rincian per Komponen & Asimtotik  ")
        sub_nb.add(tab_growth, text="  Simulasi Pertumbuhan & Grafik (d)  ")
        sub_nb.add(tab_report, text="  Laporan Penurunan Lengkap  ")

        # Sub-tab 1: Tabel komponen
        tab_comp.columnconfigure(0, weight=1)
        tab_comp.rowconfigure(0, weight=1)
        comp_cols = ("component", "operation", "big_o", "big_omega", "big_theta", "space", "note")
        self.comp_tree = ttk.Treeview(tab_comp, columns=comp_cols, show="headings")
        comp_headers = {
            "component": ("File Proyek", 145),
            "operation": ("Fungsi / Operasi", 185),
            "big_o": ("Big-O", 130),
            "big_omega": ("Big-Ω", 90),
            "big_theta": ("Big-Θ", 145),
            "space": ("Space", 95),
            "note": ("Penjelasan", 260),
        }
        for cid, (lbl, w) in comp_headers.items():
            self.comp_tree.heading(cid, text=lbl)
            self.comp_tree.column(cid, width=w, anchor="w")
        comp_scroll = ttk.Scrollbar(tab_comp, orient="vertical", command=self.comp_tree.yview)
        self.comp_tree.configure(yscrollcommand=comp_scroll.set)
        self.comp_tree.grid(row=0, column=0, sticky="nsew")
        comp_scroll.grid(row=0, column=1, sticky="ns")

        # Sub-tab 2: Tabel pertumbuhan + Grafik batang logaritmik
        tab_growth.columnconfigure(0, weight=3)
        tab_growth.columnconfigure(1, weight=2)
        tab_growth.rowconfigure(0, weight=1)

        growth_left = ttk.Frame(tab_growth, style="Card.TFrame", padding=6)
        growth_left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        growth_left.columnconfigure(0, weight=1)
        growth_left.rowconfigure(0, weight=1)

        g_cols = ("d", "bd", "sum_d", "capped_v", "mem", "budget_ok")
        self.growth_tree = ttk.Treeview(growth_left, columns=g_cols, show="headings")
        g_headers = {
            "d": ("d", 42),
            "bd": ("b^d (Level d)", 115),
            "sum_d": ("S(b,d) Total", 120),
            "capped_v": ("Dibatasi V", 110),
            "mem": ("Est. Memori", 110),
            "budget_ok": ("vs Anggaran", 95),
        }
        for cid, (lbl, w) in g_headers.items():
            self.growth_tree.heading(cid, text=lbl)
            self.growth_tree.column(cid, width=w, anchor="center")
        g_scroll = ttk.Scrollbar(growth_left, orient="vertical", command=self.growth_tree.yview)
        self.growth_tree.configure(yscrollcommand=g_scroll.set)
        self.growth_tree.grid(row=0, column=0, sticky="nsew")
        g_scroll.grid(row=0, column=1, sticky="ns")

        growth_right = ttk.Frame(tab_growth, style="Card.TFrame", padding=8)
        growth_right.grid(row=0, column=1, sticky="nsew")
        growth_right.columnconfigure(0, weight=1)
        growth_right.rowconfigure(1, weight=1)

        ttk.Label(
            growth_right,
            text="Grafik Skala Log10: Pertumbuhan S(b, d)",
            style="CardHeading.TLabel",
        ).grid(row=0, column=0, sticky="w", pady=(0, 4))

        self.chart_canvas = tk.Canvas(
            growth_right,
            bg="#F8FAFC",
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            height=220,
        )
        self.chart_canvas.grid(row=1, column=0, sticky="nsew")
        self.chart_canvas.bind("<Configure>", lambda _e: self._redraw_chart())

        # Sub-tab 3: Teks laporan penurunan lengkap
        tab_report.columnconfigure(0, weight=1)
        tab_report.rowconfigure(0, weight=1)
        self.report_text = tk.Text(
            tab_report,
            wrap="word",
            font=self.fonts["mono"],
            bg=COLORS["bg_card"],
            fg=COLORS["text_primary"],
            relief="flat",
            padx=12,
            pady=10,
            state="disabled",
        )
        r_scroll = ttk.Scrollbar(tab_report, orient="vertical", command=self.report_text.yview)
        self.report_text.configure(yscrollcommand=r_scroll.set)
        self.report_text.grid(row=0, column=0, sticky="nsew")
        r_scroll.grid(row=0, column=1, sticky="ns")

    # ------------------------------------------------------------------
    # Event & Sinkronisasi
    # ------------------------------------------------------------------
    def _on_mode_changed(self) -> None:
        is_board = self.mode_var.get() == "board"
        self.entry_board.configure(state="normal" if is_board else "disabled")
        if is_board:
            self.dim_var.set("3")
        self.recalculate(run_bfs_if_board=False)

    def _apply_preset(self, *, dim: int, d: int) -> None:
        self.mode_var.set("manual")
        self.entry_board.configure(state="disabled")
        self.dim_var.set(str(dim))
        self.b_var.set(f"{average_branching_factor(dim):.4f}")
        self.d_var.set(str(d))
        self.recalculate(run_bfs_if_board=False)

    def _fill_avg_branching(self) -> None:
        try:
            dim = int(self.dim_var.get().strip())
            self.b_var.set(f"{average_branching_factor(dim):.4f}")
            self.recalculate(run_bfs_if_board=False)
        except Exception as exc:  # noqa: BLE001
            messagebox.showwarning("Input Dimensi", str(exc), parent=self)

    def sync_from_main_tab(self, *, silent: bool = False) -> None:
        """Mengambil papan aktif dan hasil BFS terakhir (jika ada) dari Tab 1."""
        if self._get_active_board is None:
            return
        raw_text, last_res = self._get_active_board()
        if raw_text.strip():
            self.board_text_var.set(raw_text.strip())
        self._last_board_result = last_res
        self.mode_var.set("board")
        self.entry_board.configure(state="normal")
        self.dim_var.set("3")
        if last_res is not None and last_res.bfs_executed and last_res.metrics.solution_length is not None:
            self.d_var.set(str(last_res.metrics.solution_length))
            if last_res.metrics.peak_bytes and last_res.metrics.discovered > 0:
                est_c = max(1, int(round(last_res.metrics.peak_bytes / last_res.metrics.discovered)))
                self.bytes_var.set(str(est_c))
        if not silent:
            self.recalculate(run_bfs_if_board=False)
        else:
            self.recalculate(run_bfs_if_board=False)

    # ------------------------------------------------------------------
    # Perhitungan Utama & Render
    # ------------------------------------------------------------------
    def _parse_numeric_params(self) -> Tuple[int, Optional[float], int, int, float]:
        dim_raw = self.dim_var.get().strip()
        b_raw = self.b_var.get().strip().replace(",", ".")
        d_raw = self.d_var.get().strip()
        bytes_raw = self.bytes_var.get().strip()
        budget_raw = self.budget_var.get().strip().replace(",", ".")

        dim = int(dim_raw)
        if dim < 2 or dim > 10:
            raise ValueError("Dimensi papan (n) harus antara 2 sampai 10.")

        if self.auto_sync_var.get() and self.mode_var.get() == "board":
            b_val: Optional[float] = average_branching_factor(dim)
            self.b_var.set(f"{b_val:.4f}")
        elif self.auto_sync_var.get() and not b_raw:
            b_val = average_branching_factor(dim)
            self.b_var.set(f"{b_val:.4f}")
        else:
            b_val = float(b_raw)

        d_val = int(d_raw)
        bytes_val = int(bytes_raw)
        budget_val = float(budget_raw)
        return dim, b_val, d_val, bytes_val, budget_val

    def recalculate(self, *, run_bfs_if_board: bool = False) -> None:
        """Menghitung ulang seluruh kompleksitas teoritis sesuai input saat ini."""
        try:
            dim, b_val, d_val, bytes_val, budget_val = self._parse_numeric_params()
        except ValueError as exc:
            messagebox.showerror("Input Parameter Tidak Valid", str(exc), parent=self)
            return

        start_state: Optional[Tuple[int, ...]] = None
        goal_state = self.service.config.goal_state
        actual_result: Optional[SearchResult] = None
        mode_label = f"Parameter Teoritis ({dim}×{dim})"

        if self.mode_var.get() == "board":
            dim = 3
            self.dim_var.set("3")
            val = self.service.parse_and_validate_text(self.board_text_var.get())
            if not val.is_valid or val.state is None:
                invalid_res = SearchResult(
                    status=SearchStatus.INVALID_INPUT,
                    status_reason=val.error_message or "Input papan tidak valid.",
                    start_state=None,
                    goal_state=goal_state,
                    path=(),
                    moves=(),
                    metrics=self.service.solve_puzzle([]).metrics,
                    limits=self.service.get_limits(),
                    bfs_executed=False,
                    case_id="COMPLEXITY_TAB",
                )
                actual_result = invalid_res
                mode_label = "Papan 8-Puzzle (INVALID_INPUT)"
                self.status_banner.configure(
                    bg=COLORS["status_err_bg"],
                    fg=COLORS["status_err_fg"],
                )
                self.status_banner_var.set(
                    f"[INPUT SALAH] {val.error_message} — BFS tidak dijalankan."
                )
            else:
                start_state = val.state
                inv = count_inversions(start_state)
                solvable = is_solvable(start_state, goal_state)
                if not solvable:
                    actual_result = self.service.solve_puzzle(start_state, case_id="COMPLEXITY_TAB")
                    mode_label = "Papan 8-Puzzle (UNSOLVABLE)"
                    self.status_banner.configure(
                        bg=COLORS["status_warn_bg"],
                        fg=COLORS["status_warn_fg"],
                    )
                    self.status_banner_var.set(
                        f"Inversi = {inv} (ganjil) -> UNSOLVABLE. "
                        "Hanya pra-cek inversi Θ(k²) = 28 pasangan yang dijalankan; BFS tidak dieksekusi."
                    )
                else:
                    if run_bfs_if_board:
                        actual_result = self.service.solve_puzzle(
                            start_state, case_id="COMPLEXITY_TAB"
                        )
                        self._last_board_result = actual_result
                        self._last_board_state = start_state
                        if actual_result.metrics.solution_length is not None:
                            d_val = actual_result.metrics.solution_length
                            self.d_var.set(str(d_val))
                    elif (
                        self._last_board_result is not None
                        and self._last_board_result.start_state == start_state
                    ):
                        actual_result = self._last_board_result
                        if actual_result.metrics.solution_length is not None:
                            d_val = actual_result.metrics.solution_length
                            self.d_var.set(str(d_val))
                    else:
                        h_val = manhattan_distance(start_state, goal_state)
                        d_val = h_val
                        self.d_var.set(str(d_val))

                    mode_label = "Papan 8-Puzzle 3×3"
                    self.status_banner.configure(
                        bg=COLORS["status_ok_bg"],
                        fg=COLORS["status_ok_fg"],
                    )
                    if actual_result is not None and actual_result.bfs_executed:
                        self.status_banner_var.set(
                            f"Papan valid (inversi={inv}, genap). "
                            f"Data BFS nyata aktif: d={d_val}, discovered={actual_result.metrics.discovered:,}, "
                            f"max_frontier={actual_result.metrics.max_frontier:,}."
                        )
                    else:
                        self.status_banner_var.set(
                            f"Papan valid (inversi={inv}, genap). "
                            f"Menggunakan batas bawah Manhattan d={d_val}. "
                            "Klik 'Hitung + Jalankan BFS Nyata' untuk perbandingan empiris."
                        )
        else:
            self.status_banner.configure(
                bg=COLORS["status_info_bg"],
                fg=COLORS["status_info_fg"],
            )
            self.status_banner_var.set(
                f"Mode Parameter Teoritis Bebas: papan {dim}×{dim}, "
                f"b={b_val:.4f}, d={d_val}, {bytes_val:,} B/state, anggaran={budget_val:g} MiB."
            )

        try:
            report = compute_theoretical_complexity(
                board_dim=dim,
                branching_factor=b_val,
                depth=d_val,
                bytes_per_state=bytes_val,
                memory_budget_mib=budget_val,
                start_state=start_state,
                goal_state=goal_state,
                actual_result=actual_result,
                mode_label=mode_label,
            )
        except ValueError as exc:
            messagebox.showerror("Kesalahan Perhitungan", str(exc), parent=self)
            return

        self._last_report = report
        self._render_report(report)

    def _render_report(self, report: TheoreticalComplexityReport) -> None:
        stats = report.graph_stats

        # 5 kartu ringkasan
        self.card_vars["bigo_time"].set(f"Waktu : {report.big_o_time}")
        self.card_vars["bigo_space"].set(f"Ruang : {report.big_o_space}")
        self.card_vars["omega_time"].set(f"Waktu : {report.big_omega_time}")
        self.card_vars["omega_space"].set(f"Ruang : {report.big_omega_space}")
        self.card_vars["theta_time"].set(f"Waktu : {report.big_theta_time}")
        self.card_vars["theta_space"].set(f"Ruang : {report.big_theta_space}")

        if report.actual_result is not None and not report.actual_result.bfs_executed:
            self.card_vars["time_num"].set(
                f"Pra-cek saja: ≤ {report.inversion_pairs_max} pasang (BFS tidak jalan)"
            )
            self.card_vars["time_sub"].set(
                f"Validasi input O({report.validation_ops_k}) + inversi Θ(k²)"
            )
            self.card_vars["space_num"].set(f"O({report.validation_ops_k}) — konstan")
            self.card_vars["space_sub"].set("Antrean & records tidak dialokasikan")
        else:
            self.card_vars["time_num"].set(
                f"S(b,d) ≈ {format_big_number(report.nodes_up_to_d_sum)} simpul"
            )
            self.card_vars["time_sub"].set(
                f"V + E = {format_big_number(stats['v_plus_e'])}\n"
                f"V + 2E = {format_big_number(stats['v_plus_2e'])}"
            )
            budget_tag = "≤ Anggaran ✓" if report.within_budget_depth else "> Anggaran ⚠"
            self.card_vars["space_num"].set(
                f"b^d ≈ {format_big_number(report.nodes_at_depth_bd)} | "
                f"{format_bytes_human(report.space_bytes_depth_est)}"
            )
            self.card_vars["space_sub"].set(
                f"Graf V: {format_bytes_human(report.space_bytes_graph_v_est)}\n"
                f"({budget_tag}: {report.memory_budget_mib:g} MiB)"
            )

        # Tabel per komponen
        for item in self.comp_tree.get_children():
            self.comp_tree.delete(item)
        for row in report.component_rows:
            self.comp_tree.insert(
                "",
                "end",
                values=(
                    row.component,
                    row.operation,
                    row.big_o,
                    row.big_omega,
                    row.big_theta,
                    row.space,
                    row.note,
                ),
            )

        # Tabel simulasi pertumbuhan
        for item in self.growth_tree.get_children():
            self.growth_tree.delete(item)

        max_d = max(report.depth + 2, 10)
        max_d = min(max_d, 31 if report.board_dim == 3 else 24)
        if report.depth > max_d:
            depths_to_show = list(range(0, 11)) + [report.depth]
        else:
            depths_to_show = list(range(0, max_d + 1))

        reachable_v = stats["reachable_v"]
        budget_bytes = report.memory_budget_mib * 1_048_576.0
        for d in depths_to_show:
            bd = safe_power(report.branching_factor, d)
            sum_d = geometric_sum_exact(report.branching_factor, d)
            capped = min(sum_d, reachable_v) if reachable_v != float("inf") else sum_d
            est_b = capped * float(report.bytes_per_state)
            ok_txt = "OK ✓" if est_b <= budget_bytes else "MELEBIHI ⚠"
            marker = f"★ {d}" if d == report.depth else str(d)
            self.growth_tree.insert(
                "",
                "end",
                values=(
                    marker,
                    format_big_number(bd),
                    format_big_number(sum_d),
                    format_big_number(capped),
                    format_bytes_human(est_b),
                    ok_txt,
                ),
            )

        # Laporan penurunan teks lengkap
        self.report_text.configure(state="normal")
        self.report_text.delete("1.0", "end")
        self.report_text.insert("1.0", report.explanation_text)
        self.report_text.configure(state="disabled")

        self._redraw_chart()

    def _redraw_chart(self) -> None:
        """Menggambar grafik batang skala log10 dinamis untuk pertumbuhan S(b, d)."""
        canvas = self.chart_canvas
        canvas.delete("all")
        if self._last_report is None:
            return

        report = self._last_report
        w = max(240, canvas.winfo_width())
        h = max(160, canvas.winfo_height())
        pad_l, pad_r, pad_t, pad_b = 46, 16, 22, 34

        max_d = min(max(report.depth + 2, 10), 20)
        depths = list(range(0, max_d + 1))
        vals: List[float] = []
        for d in depths:
            s = geometric_sum_exact(report.branching_factor, d)
            vals.append(math.log10(s) if s >= 1.0 and s != float("inf") else 0.0)

        max_log = max(vals) if vals else 1.0
        if max_log < 1.0:
            max_log = 1.0

        # Sumbu
        canvas.create_line(pad_l, pad_t, pad_l, h - pad_b, fill="#94A3B8", width=1.5)
        canvas.create_line(pad_l, h - pad_b, w - pad_r, h - pad_b, fill="#94A3B8", width=1.5)

        # Grid horizontal
        for step in range(0, 5):
            y_val = (max_log * step) / 4.0
            y = (h - pad_b) - ((y_val / max_log) * (h - pad_t - pad_b))
            canvas.create_line(pad_l, y, w - pad_r, y, fill="#E2E8F0", dash=(3, 3))
            canvas.create_text(
                pad_l - 6,
                y,
                text=f"10^{y_val:.1f}",
                anchor="e",
                fill=COLORS["text_muted"],
                font=("Consolas", 7),
            )

        # Batang
        chart_w = w - pad_l - pad_r
        bar_step = chart_w / max(1, len(depths))
        bar_w = max(4.0, bar_step * 0.68)

        for idx, (d, lg) in enumerate(zip(depths, vals)):
            x_center = pad_l + (idx + 0.5) * bar_step
            bar_h = (lg / max_log) * (h - pad_t - pad_b)
            x1 = x_center - bar_w / 2.0
            x2 = x_center + bar_w / 2.0
            y1 = (h - pad_b) - bar_h
            y2 = h - pad_b
            color = COLORS["accent_primary"] if d == report.depth else "#93C5FD"
            outline = "#312E81" if d == report.depth else "#3B82F6"
            canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline=outline)
            if len(depths) <= 14 or idx % 2 == 0 or d == report.depth:
                canvas.create_text(
                    x_center,
                    h - pad_b + 12,
                    text=str(d),
                    fill=COLORS["text_primary"] if d == report.depth else COLORS["text_muted"],
                    font=("Consolas", 7, "bold" if d == report.depth else "normal"),
                )

        # Garis batas log10(V_reachable) jika muat di rentang grafik
        rv = report.graph_stats["reachable_v"]
        if 1.0 <= rv < float("inf"):
            rv_log = math.log10(rv)
            if rv_log <= max_log * 1.05:
                y_rv = (h - pad_b) - ((min(rv_log, max_log) / max_log) * (h - pad_t - pad_b))
                canvas.create_line(
                    pad_l, y_rv, w - pad_r, y_rv, fill=COLORS["status_err_fg"], dash=(5, 3), width=1.5
                )
                canvas.create_text(
                    w - pad_r - 2,
                    max(pad_t + 8, y_rv - 8),
                    text=f"Batas V={format_big_number(rv)}",
                    anchor="e",
                    fill=COLORS["status_err_fg"],
                    font=("Consolas", 7, "bold"),
                )

        canvas.create_text(
            w / 2.0,
            h - 8,
            text=f"Kedalaman d (★ disorot: d = {report.depth})",
            fill=COLORS["text_secondary"],
            font=self.fonts["small"],
        )
