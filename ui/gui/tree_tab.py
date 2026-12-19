"""Tab 5 GUI Desktop: Visualisasi Pohon Pencarian BFS (FIFO) pada 8-Puzzle 3x3.

Menampilkan pohon pencarian BFS vertikal (Level 0 -> Level Goal) secara interaktif
dan dinamis menyesuaikan papan input yang dimasukkan pengguna, lengkap dengan kurva
Bezier, animasi sapuan antrean FIFO, highlight jalur solusi, toggle mode ringkas &
node visited, zoom/fit-to-screen, panel detail g(n)/h(n)/f(n), serta perbandingan cabang.
"""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk
from typing import Callable, Dict, List, Optional, Set, Tuple

from domain.fifo_queue import FIFOQueue
from domain.puzzle import (
    GOAL_STATE,
    MOVE_LABELS_ID,
    find_moved_tile,
    generate_neighbors,
    is_solvable,
)

DEFAULT_DEMO_STATE: Tuple[int, ...] = (4, 3, 1, 5, 0, 2, 7, 8, 6)

# ---------------------------------------------------------------------------
# Palet warna clean light educational UI (selaras dengan referensi visual)
# ---------------------------------------------------------------------------
TREE_COLORS = {
    "bg_page": "#F4F6F9",
    "bg_card": "#FFFFFF",
    "bg_canvas": "#F8FAFC",
    "bg_subtle": "#F1F5F9",
    "border": "#CBD5E1",
    "border_soft": "#E2E8F0",
    "text_primary": "#1E293B",
    "text_secondary": "#475569",
    "text_muted": "#64748B",
    # Biru lembut (Akar L0, ubin 0, tombol utama)
    "blue_bg": "#EFF6FF",
    "blue_border": "#3B82F6",
    "blue_soft": "#DBEAFE",
    "blue_text": "#1D4ED8",
    # Hijau emerald (Antrean FIFO, jalur solusi, GOAL)
    "green_bg": "#ECFDF5",
    "green_border": "#10B981",
    "green_soft": "#D1FAE5",
    "green_text": "#047857",
    "goal_bg": "#DCFCE7",
    "goal_border": "#16A34A",
    # Merah muda (Node dibuang / visited)
    "red_bg": "#FEF2F2",
    "red_border": "#EF4444",
    "red_soft": "#FEE2E2",
    "red_text": "#B91C1C",
    # Kuning/amber (Peringatan cabang lambat)
    "amber_bg": "#FFFBEB",
    "amber_border": "#F59E0B",
    "amber_text": "#B45309",
    # Abu-abu (Cabang BFS lain)
    "gray_bg": "#F8FAFC",
    "gray_border": "#94A3B8",
    "gray_text": "#475569",
    # Highlight aktif saat sapuan FIFO / terpilih
    "select_ring": "#2563EB",
    "active_fifo_bg": "#FEF9C3",
    "active_fifo_border": "#EAB308",
}


@dataclass(frozen=True)
class TreeNodeSpec:
    """Spesifikasi lengkap satu node pada pohon pencarian BFS 8-puzzle."""

    node_id: str
    bfs_label: str
    title: str
    level: int
    board: Tuple[int, ...]
    move_desc: str
    parent_id: Optional[str]
    kind: str  # 'root', 'optimal', 'goal', 'branch', 'visited', 'compare'
    badge_text: str
    analysis: str
    parent_note: str
    col_x: float
    row_y: float
    is_compact_target: bool = False


@dataclass(frozen=True)
class FifoSweepStep:
    """Satu langkah animasi sapuan FIFO dari L0 hingga ekspansi Level 1."""

    active_id: Optional[str]
    expanded_ids: Tuple[str, ...]
    queue_ids: Tuple[str, ...]
    status_text: str
    queue_caption: str


@dataclass(frozen=True)
class CompareCardInfo:
    """Informasi kartu perbandingan dua cabang pada sidebar kanan."""

    heading: str
    badge: str
    left_title: str
    left_board: Tuple[int, ...]
    left_lines: Tuple[str, str, str]
    left_node_id: str
    right_title: str
    right_board: Tuple[int, ...]
    right_lines: Tuple[str, str, str]
    right_node_id: str
    math_note: str


@dataclass(frozen=True)
class TreeDataset:
    """Paket lengkap dataset pohon BFS untuk satu papan awal."""

    start_state: Tuple[int, ...]
    nodes: Dict[str, TreeNodeSpec]
    edges: List[Tuple[str, str]]
    fifo_steps: List[FifoSweepStep]
    optimal_path_ids: Tuple[str, ...]
    optimal_edge_set: Set[Tuple[str, str]]
    level_rows: List[Tuple[str, float]]
    group_boxes: List[Tuple[float, float, float, float, str, str, str, str]]
    canvas_w: float
    canvas_h: float
    solution_depth: Optional[int]
    solvable: bool
    default_selected_id: str
    compare_info: CompareCardInfo


def compute_manhattan_details(board: Tuple[int, ...]) -> Tuple[int, List[Tuple[int, int]]]:
    """Menghitung total jarak Manhattan h(n) dan rincian per ubin 1..8."""
    goal_pos = {val: (idx // 3, idx % 3) for idx, val in enumerate(GOAL_STATE) if val != 0}
    total = 0
    pos_by_tile: Dict[int, int] = {}
    for idx, val in enumerate(board):
        if val != 0:
            r, c = idx // 3, idx % 3
            gr, gc = goal_pos[val]
            dist = abs(r - gr) + abs(c - gc)
            total += dist
            pos_by_tile[val] = dist
    per_tile = [(tile, pos_by_tile[tile]) for tile in range(1, 9)]
    return total, per_tile


def format_board_inline(board: Tuple[int, ...]) -> str:
    """Mengubah tuple papan 9 angka menjadi format '4 3 1 / 5 0 2 / 7 8 6'."""
    r0 = " ".join(str(x) for x in board[0:3])
    r1 = " ".join(str(x) for x in board[3:6])
    r2 = " ".join(str(x) for x in board[6:9])
    return f"{r0} / {r1} / {r2}"


def _build_default_demo_dataset() -> TreeDataset:
    """Dataset terverifikasi khusus untuk papan contoh 4 3 1 / 5 0 2 / 7 8 6 (Level 0 -> 10)."""
    y_l0 = 105.0
    y_l1 = 305.0
    y_l2 = 520.0
    y_l3_9 = 795.0
    y_l10 = 1045.0

    nodes_list: List[TreeNodeSpec] = [
        TreeNodeSpec(
            node_id="L0",
            bfs_label="#0",
            title="L0 • Papan Awal",
            level=0,
            board=DEFAULT_DEMO_STATE,
            move_desc="Papan Awal",
            parent_id=None,
            kind="root",
            badge_text="Akar (Level 0)",
            parent_note="Ini adalah posisi awal (akar pohon BFS), belum memiliki parent.",
            analysis=(
                "Ubin kosong (0) berada di tengah papan, sehingga memiliki 4 arah gerak legal: "
                "Atas (#1), Bawah (#2), Kiri (#3), dan Kanan (#4). Keempatnya masuk ke antrean FIFO secara berurutan."
            ),
            col_x=1048.0,
            row_y=y_l0,
        ),
        TreeNodeSpec(
            node_id="#1",
            bfs_label="#1",
            title="#1 Atas",
            level=1,
            board=(4, 0, 1, 5, 3, 2, 7, 8, 6),
            move_desc="Tukar 3",
            parent_id="L0",
            kind="optimal",
            badge_text="Jalur Solusi Terpendek",
            parent_note="dari L0 • Papan Awal lewat gerakan Atas (tukar ubin 3).",
            analysis=(
                "Kartu pertama yang keluar (DEQUEUE) dari antrean FIFO pada Level 1. "
                "Meskipun h(n) naik sementara dari 8 menjadi 9, langkah ini membuka jalur optimal menuju #6 Kanan."
            ),
            col_x=346.0,
            row_y=y_l1,
        ),
        TreeNodeSpec(
            node_id="#2",
            bfs_label="#2",
            title="#2 Bawah",
            level=1,
            board=(4, 3, 1, 5, 8, 2, 7, 0, 6),
            move_desc="Tukar 8",
            parent_id="L0",
            kind="branch",
            badge_text="Cabang BFS Lain",
            parent_note="dari L0 • Papan Awal lewat gerakan Bawah (tukar ubin 8).",
            analysis=(
                "Masuk antrean FIFO urutan #2. Menggeser ubin 8 ke atas menjauhkannya dari baris bawah GOAL, "
                "sehingga cabang ini tidak secepat jalur #1 → #6."
            ),
            col_x=814.0,
            row_y=y_l1,
        ),
        TreeNodeSpec(
            node_id="#3",
            bfs_label="#3",
            title="#3 Kiri",
            level=1,
            board=(4, 3, 1, 0, 5, 2, 7, 8, 6),
            move_desc="Tukar 5",
            parent_id="L0",
            kind="branch",
            badge_text="Cabang BFS Lain",
            parent_note="dari L0 • Papan Awal lewat gerakan Kiri (tukar ubin 5).",
            analysis=(
                "Masuk antrean FIFO urutan #3. Meski nilai h(n)=7 tampak lebih kecil di awal, "
                "konfigurasi papan ini memerlukan langkah lebih panjang daripada 10 langkah untuk mencapai GOAL."
            ),
            col_x=1282.0,
            row_y=y_l1,
        ),
        TreeNodeSpec(
            node_id="#4",
            bfs_label="#4",
            title="#4 Kanan",
            level=1,
            board=(4, 3, 1, 5, 2, 0, 7, 8, 6),
            move_desc="Tukar 2",
            parent_id="L0",
            kind="branch",
            badge_text="Cabang BFS Lain",
            parent_note="dari L0 • Papan Awal lewat gerakan Kanan (tukar ubin 2).",
            analysis=(
                "Masuk antrean FIFO urutan #4 (belakang antrean Level 1). "
                "Diekspansi paling akhir di Level 1 setelah #1, #2, dan #3."
            ),
            col_x=1750.0,
            row_y=y_l1,
        ),
        TreeNodeSpec(
            node_id="V1",
            bfs_label="visited",
            title="Dibuang: visited",
            level=2,
            board=DEFAULT_DEMO_STATE,
            move_desc="Bawah • balik L0",
            parent_id="#1",
            kind="visited",
            badge_text="Node Dibuang (Visited)",
            parent_note="dari #1 Atas lewat gerakan Bawah (kembali ke L0).",
            analysis="Papan ini identik dengan L0 yang sudah tercatat dalam himpunan visited.",
            col_x=190.0,
            row_y=y_l2,
        ),
        TreeNodeSpec(
            node_id="#5",
            bfs_label="#5",
            title="#5 Kiri",
            level=2,
            board=(0, 4, 1, 5, 3, 2, 7, 8, 6),
            move_desc="Tukar 4",
            parent_id="#1",
            kind="compare",
            badge_text="Cabang Lambat (≥12 langkah)",
            parent_note="dari #1 Atas lewat gerakan Kiri (tukar ubin 4).",
            analysis=(
                "Menggeser ubin 4 ke kanan menjauhkannya dari kolom kiri GOAL sehingga batas bawah f(n)=2+10=12. "
                "Satu-satunya gerak baru legal dari #5 adalah #13 Bawah yang membuat f=14."
            ),
            col_x=346.0,
            row_y=y_l2,
        ),
        TreeNodeSpec(
            node_id="#6",
            bfs_label="#6",
            title="#6 Kanan",
            level=2,
            board=(4, 1, 0, 5, 3, 2, 7, 8, 6),
            move_desc="Tukar 1",
            parent_id="#1",
            kind="optimal",
            badge_text="Jalur Solusi Terpendek",
            parent_note="dari #1 Atas lewat gerakan Kanan (tukar ubin 1).",
            analysis=(
                "Jalur solusi optimal! Memiliki g=2 dan h=8 → f=10. Dari sini setiap langkah L3 → L10 "
                "selalu menurunkan Manhattan Distance tepat 1 hingga GOAL di Level 10."
            ),
            col_x=502.0,
            row_y=y_l2,
        ),
        TreeNodeSpec(
            node_id="V2",
            bfs_label="visited",
            title="Dibuang: visited",
            level=2,
            board=DEFAULT_DEMO_STATE,
            move_desc="Atas • balik L0",
            parent_id="#2",
            kind="visited",
            badge_text="Node Dibuang (Visited)",
            parent_note="dari #2 Bawah lewat gerakan Atas (kembali ke L0).",
            analysis="Papan identik dengan L0 yang sudah ada di visited, sehingga langsung dibuang.",
            col_x=658.0,
            row_y=y_l2,
        ),
        TreeNodeSpec(
            node_id="#7",
            bfs_label="#7",
            title="#7 Kiri",
            level=2,
            board=(4, 3, 1, 5, 8, 2, 0, 7, 6),
            move_desc="Tukar 7",
            parent_id="#2",
            kind="branch",
            badge_text="Cabang BFS Lain",
            parent_note="dari #2 Bawah lewat gerakan Kiri (tukar ubin 7).",
            analysis="Cabang BFS hasil ekspansi #2 ke Kiri. Memiliki g=2, h=10 → f=12.",
            col_x=814.0,
            row_y=y_l2,
            is_compact_target=True,
        ),
        TreeNodeSpec(
            node_id="#8",
            bfs_label="#8",
            title="#8 Kanan",
            level=2,
            board=(4, 3, 1, 5, 8, 2, 7, 6, 0),
            move_desc="Tukar 6",
            parent_id="#2",
            kind="branch",
            badge_text="Cabang BFS Lain",
            parent_note="dari #2 Bawah lewat gerakan Kanan (tukar ubin 6).",
            analysis="Cabang BFS hasil ekspansi #2 ke Kanan. Memiliki g=2, h=10 → f=12.",
            col_x=970.0,
            row_y=y_l2,
            is_compact_target=True,
        ),
        TreeNodeSpec(
            node_id="#9",
            bfs_label="#9",
            title="#9 Atas",
            level=2,
            board=(0, 3, 1, 4, 5, 2, 7, 8, 6),
            move_desc="Tukar 3",
            parent_id="#3",
            kind="branch",
            badge_text="Cabang BFS Lain",
            parent_note="dari #3 Kiri lewat gerakan Atas (tukar ubin 3).",
            analysis="Cabang BFS hasil ekspansi #3 ke Atas. Ubin 4 dan 5 sejajar baik, tetapi ubin 1,2,3 terputar.",
            col_x=1126.0,
            row_y=y_l2,
            is_compact_target=True,
        ),
        TreeNodeSpec(
            node_id="#10",
            bfs_label="#10",
            title="#10 Bawah",
            level=2,
            board=(4, 3, 1, 7, 5, 2, 0, 8, 6),
            move_desc="Tukar 7",
            parent_id="#3",
            kind="branch",
            badge_text="Cabang BFS Lain",
            parent_note="dari #3 Kiri lewat gerakan Bawah (tukar ubin 7).",
            analysis="Cabang BFS hasil ekspansi #3 ke Bawah. Memiliki g=2, h=8 → f=10 namun perlu memutar ubin atas.",
            col_x=1282.0,
            row_y=y_l2,
            is_compact_target=True,
        ),
        TreeNodeSpec(
            node_id="V3",
            bfs_label="visited",
            title="Dibuang: visited",
            level=2,
            board=DEFAULT_DEMO_STATE,
            move_desc="Kanan • balik L0",
            parent_id="#3",
            kind="visited",
            badge_text="Node Dibuang (Visited)",
            parent_note="dari #3 Kiri lewat gerakan Kanan (kembali ke L0).",
            analysis="Papan identik dengan L0 yang sudah tercatat di visited, sehingga dibuang.",
            col_x=1438.0,
            row_y=y_l2,
        ),
        TreeNodeSpec(
            node_id="#11",
            bfs_label="#11",
            title="#11 Atas",
            level=2,
            board=(4, 3, 0, 5, 2, 1, 7, 8, 6),
            move_desc="Tukar 1",
            parent_id="#4",
            kind="branch",
            badge_text="Cabang BFS Lain",
            parent_note="dari #4 Kanan lewat gerakan Atas (tukar ubin 1).",
            analysis="Cabang BFS hasil ekspansi #4 ke Atas. Memiliki g=2, h=8 → f=10.",
            col_x=1594.0,
            row_y=y_l2,
            is_compact_target=True,
        ),
        TreeNodeSpec(
            node_id="#12",
            bfs_label="#12",
            title="#12 Bawah",
            level=2,
            board=(4, 3, 1, 5, 2, 6, 7, 8, 0),
            move_desc="Tukar 6",
            parent_id="#4",
            kind="branch",
            badge_text="Cabang BFS Lain",
            parent_note="dari #4 Kanan lewat gerakan Bawah (tukar ubin 6).",
            analysis="Cabang BFS hasil ekspansi #4 ke Bawah. Memiliki h=4 sehingga f=6, namun terbentur paritas langkah.",
            col_x=1750.0,
            row_y=y_l2,
            is_compact_target=True,
        ),
        TreeNodeSpec(
            node_id="V4",
            bfs_label="visited",
            title="Dibuang: visited",
            level=2,
            board=DEFAULT_DEMO_STATE,
            move_desc="Kiri • balik L0",
            parent_id="#4",
            kind="visited",
            badge_text="Node Dibuang (Visited)",
            parent_note="dari #4 Kanan lewat gerakan Kiri (kembali ke L0).",
            analysis="Papan identik dengan L0 yang sudah tercatat di visited, sehingga dibuang.",
            col_x=1906.0,
            row_y=y_l2,
        ),
        TreeNodeSpec(
            node_id="#13",
            bfs_label="#13",
            title="#13 Bawah (#5)",
            level=3,
            board=(5, 4, 1, 0, 3, 2, 7, 8, 6),
            move_desc="Tukar 5",
            parent_id="#5",
            kind="compare",
            badge_text="Minimal ≥14 langkah",
            parent_note="dari #5 Kiri lewat gerakan Bawah (tukar ubin 5).",
            analysis=(
                "Satu-satunya anak baru dari #5 Kiri (arah Kanan kembali ke #1 yang sudah visited). "
                "Nilai h(n) naik menjadi 11 sehingga f = 3 + 11 = 14 (minimal ≥14 langkah)."
            ),
            col_x=346.0,
            row_y=y_l3_9,
        ),
        TreeNodeSpec(
            node_id="L3",
            bfs_label="#14",
            title="L3 Bawah",
            level=3,
            board=(4, 1, 2, 5, 3, 0, 7, 8, 6),
            move_desc="Tukar 2",
            parent_id="#6",
            kind="optimal",
            badge_text="Jalur Solusi Terpendek",
            parent_note="dari #6 Kanan lewat gerakan Bawah (tukar ubin 2).",
            analysis="Langkah ke-3 jalur optimal. Manhattan turun dari 8 → 7 sementara f(n) tetap 10.",
            col_x=580.0,
            row_y=y_l3_9,
        ),
        TreeNodeSpec(
            node_id="L4",
            bfs_label="#24",
            title="L4 Kiri",
            level=4,
            board=(4, 1, 2, 5, 0, 3, 7, 8, 6),
            move_desc="Tukar 3",
            parent_id="L3",
            kind="optimal",
            badge_text="Jalur Solusi Terpendek",
            parent_note="dari L3 Bawah lewat gerakan Kiri (tukar ubin 3).",
            analysis="Langkah ke-4 jalur optimal. Manhattan turun dari 7 → 6, f(n)=10 konstan.",
            col_x=755.0,
            row_y=y_l3_9,
        ),
        TreeNodeSpec(
            node_id="L5",
            bfs_label="#44",
            title="L5 Kiri",
            level=5,
            board=(4, 1, 2, 0, 5, 3, 7, 8, 6),
            move_desc="Tukar 5",
            parent_id="L4",
            kind="optimal",
            badge_text="Jalur Solusi Terpendek",
            parent_note="dari L4 Kiri lewat gerakan Kiri (tukar ubin 5).",
            analysis="Langkah ke-5 jalur optimal. Ubin 5 tepat di tengah (posisi tujuan), h turun 6 → 5.",
            col_x=930.0,
            row_y=y_l3_9,
        ),
        TreeNodeSpec(
            node_id="L6",
            bfs_label="#83",
            title="L6 Atas",
            level=6,
            board=(0, 1, 2, 4, 5, 3, 7, 8, 6),
            move_desc="Tukar 4",
            parent_id="L5",
            kind="optimal",
            badge_text="Jalur Solusi Terpendek",
            parent_note="dari L5 Kiri lewat gerakan Atas (tukar ubin 4).",
            analysis="Langkah ke-6 jalur optimal. Ubin 4 menempati posisi tujuannya, h turun 5 → 4.",
            col_x=1105.0,
            row_y=y_l3_9,
        ),
        TreeNodeSpec(
            node_id="L7",
            bfs_label="#145",
            title="L7 Kanan",
            level=7,
            board=(1, 0, 2, 4, 5, 3, 7, 8, 6),
            move_desc="Tukar 1",
            parent_id="L6",
            kind="optimal",
            badge_text="Jalur Solusi Terpendek",
            parent_note="dari L6 Atas lewat gerakan Kanan (tukar ubin 1).",
            analysis="Langkah ke-7 jalur optimal. Ubin 1 menempati pojok kiri atas tujuan, h turun 4 → 3.",
            col_x=1280.0,
            row_y=y_l3_9,
        ),
        TreeNodeSpec(
            node_id="L8",
            bfs_label="#234",
            title="L8 Kanan",
            level=8,
            board=(1, 2, 0, 4, 5, 3, 7, 8, 6),
            move_desc="Tukar 2",
            parent_id="L7",
            kind="optimal",
            badge_text="Jalur Solusi Terpendek",
            parent_note="dari L7 Kanan lewat gerakan Kanan (tukar ubin 2).",
            analysis="Langkah ke-8 jalur optimal. Ubin 2 menempati posisi atas tengah tujuan, h turun 3 → 2.",
            col_x=1455.0,
            row_y=y_l3_9,
        ),
        TreeNodeSpec(
            node_id="L9",
            bfs_label="#387",
            title="L9 Bawah",
            level=9,
            board=(1, 2, 3, 4, 5, 0, 7, 8, 6),
            move_desc="Tukar 3",
            parent_id="L8",
            kind="optimal",
            badge_text="Jalur Solusi Terpendek",
            parent_note="dari L8 Kanan lewat gerakan Bawah (tukar ubin 3).",
            analysis="Langkah ke-9 jalur optimal. Baris atas 1-2-3 sudah lengkap! Tinggal 1 langkah ke GOAL.",
            col_x=1630.0,
            row_y=y_l3_9,
        ),
        TreeNodeSpec(
            node_id="L10",
            bfs_label="#632",
            title="★ L10 — GOAL",
            level=10,
            board=GOAL_STATE,
            move_desc="Bawah, tukar 6",
            parent_id="L9",
            kind="goal",
            badge_text="GOAL (Level 10)",
            parent_note="dari L9 Bawah lewat gerakan Bawah (tukar ubin 6).",
            analysis=(
                "GOAL tercapai pada kedalaman 10 (10 langkah optimal, 11 papan)! "
                "Pada BFS penuh, GOAL di-enqueue pada #632 (putaran ke-388) dan di-dequeue pada putaran ke-633."
            ),
            col_x=1630.0,
            row_y=y_l10,
        ),
    ]

    node_map = {n.node_id: n for n in nodes_list}
    edges = [(n.parent_id, n.node_id) for n in nodes_list if n.parent_id is not None]
    opt_ids = ("L0", "#1", "#6", "L3", "L4", "L5", "L6", "L7", "L8", "L9", "L10")
    opt_edges = {(opt_ids[i], opt_ids[i + 1]) for i in range(len(opt_ids) - 1)}

    fifo_steps: List[FifoSweepStep] = [
        FifoSweepStep(
            active_id=None,
            expanded_ids=(),
            queue_ids=("L0",),
            status_text="Sapuan FIFO: Siap (L0 di antrean)",
            queue_caption="Antrean FIFO dimulai dari satu kartu: L0 (Papan Awal).",
        ),
        FifoSweepStep(
            active_id="L0",
            expanded_ids=("L0", "#1", "#2", "#3", "#4"),
            queue_ids=("#1", "#2", "#3", "#4"),
            status_text="Sapuan FIFO: L0 keluar → #1..#4 masuk",
            queue_caption="L0 keluar dari DEPAN antrean; anak-anaknya (#1 Atas, #2 Bawah, #3 Kiri, #4 Kanan) masuk dari BELAKANG.",
        ),
        FifoSweepStep(
            active_id="#1",
            expanded_ids=("L0", "#1", "#2", "#3", "#4", "V1", "#5", "#6"),
            queue_ids=("#2", "#3", "#4", "#5", "#6"),
            status_text="Sapuan FIFO: #1 keluar → #5, #6 masuk",
            queue_caption="#1 Atas keluar duluan (FIFO). Anak ke-Bawah kembali ke L0 (dibuang: visited); #5 dan #6 masuk di BELAKANG.",
        ),
        FifoSweepStep(
            active_id="#2",
            expanded_ids=("L0", "#1", "#2", "#3", "#4", "V1", "#5", "#6", "V2", "#7", "#8"),
            queue_ids=("#3", "#4", "#5", "#6", "#7", "#8"),
            status_text="Sapuan FIFO: #2 keluar → #7, #8 masuk",
            queue_caption="#2 Bawah keluar dari DEPAN. Gerak ke-Atas balik ke L0 (visited); #7 dan #8 masuk di BELAKANG.",
        ),
        FifoSweepStep(
            active_id="#3",
            expanded_ids=("L0", "#1", "#2", "#3", "#4", "V1", "#5", "#6", "V2", "#7", "#8", "#9", "#10", "V3"),
            queue_ids=("#4", "#5", "#6", "#7", "#8", "#9", "#10"),
            status_text="Sapuan FIFO: #3 keluar → #9, #10 masuk",
            queue_caption="#3 Kiri keluar dari DEPAN. Gerak ke-Kanan balik ke L0 (visited); #9 dan #10 masuk di BELAKANG.",
        ),
        FifoSweepStep(
            active_id="#4",
            expanded_ids=(
                "L0", "#1", "#2", "#3", "#4",
                "V1", "#5", "#6", "V2", "#7", "#8", "#9", "#10", "V3", "#11", "#12", "V4",
            ),
            queue_ids=("#5", "#6", "#7", "#8", "#9", "#10", "#11", "#12"),
            status_text="Sapuan FIFO: #4 keluar → #11, #12 masuk",
            queue_caption="#4 Kanan selesai diekspansi! Seluruh Level 2 (#5–#12) kini berada di antrean FIFO untuk putaran berikutnya.",
        ),
        FifoSweepStep(
            active_id="#5",
            expanded_ids=(
                "L0", "#1", "#2", "#3", "#4",
                "V1", "#5", "#6", "V2", "#7", "#8", "#9", "#10", "V3", "#11", "#12", "V4", "#13",
            ),
            queue_ids=("#6", "#7", "#8", "#9", "#10", "#11", "#12", "#13"),
            status_text="Sapuan FIFO: #5 keluar → #13 masuk",
            queue_caption="#5 Kiri menghasilkan #13 Bawah (f=14, kalah cepat). Giliran berikutnya di DEPAN adalah #6 Kanan!",
        ),
        FifoSweepStep(
            active_id="#6",
            expanded_ids=tuple(n.node_id for n in nodes_list),
            queue_ids=("#7", "#8", "#9", "#10", "#11", "#12", "#13", "L3"),
            status_text="Sapuan FIFO: #6 Kanan → Jalur Optimal L3..L10!",
            queue_caption="#6 Kanan membuka jalur solusi L3 → L4 → L5 → L6 → L7 → L8 → L9 → L10 (GOAL) dengan f(n) = 10 konstan!",
        ),
    ]

    compare_info = CompareCardInfo(
        heading="Kenapa #6 Kanan Optimal\n& #5 Kiri Tidak?",
        badge="Perbandingan Langsung",
        left_title="#5 Kiri (Cabang Lambat)",
        left_board=node_map["#5"].board,
        left_lines=("g = 2, h = 10", "f = 12 (≥12 langkah)", "Lanjut Bawah (#13):\ng=3, h=11 → f=14"),
        left_node_id="#5",
        right_title="#6 Kanan (Optimal ★)",
        right_board=node_map["#6"].board,
        right_lines=("g = 2, h = 8", "f = 10 (Tepat 10!)", "Lanjut L3 → L10:\nh turun 7 → 0 → GOAL!"),
        right_node_id="#6",
        math_note=(
            "Inti Matematis: Di #5 Kiri, menggeser ubin 4 ke kanan malah menjauhkannya dari tujuan, "
            "sehingga batas bawahnya langsung melonjak jadi f = 12. Satu-satunya gerak baru dari #5 "
            "adalah ke Bawah (#13, tukar 5), yang membuat g=3, h=11 → f=14 (minimal ≥14 langkah!). "
            "Sebaliknya, #6 Kanan menggeser ubin 1 mendekati pojok kiri atas sehingga f = 2 + 8 = 10 "
            "— dan setiap langkah L3 → L10 selalu menurunkan h tepat 1 hingga GOAL di Level 10."
        ),
    )

    level_rows = [
        ("LEVEL 0", y_l0),
        ("LEVEL 1", y_l1),
        ("LEVEL 2", y_l2),
        ("LEVEL 3 → 9", y_l3_9),
        ("LEVEL 10", y_l10),
    ]
    group_boxes = [
        (
            245.0, 675.0, 447.0, 915.0,
            "Pembanding Cabang #5",
            TREE_COLORS["amber_bg"], TREE_COLORS["amber_border"], TREE_COLORS["amber_text"],
        ),
        (
            488.0, 675.0, 1722.0, 915.0,
            "Jalur Solusi Terpendek dari #6 Kanan: L3 → L4 → L5 → L6 → L7 → L8 → L9 (h turun 7 → 1, f = 10 konstan)",
            TREE_COLORS["green_bg"], TREE_COLORS["green_border"], TREE_COLORS["green_text"],
        ),
    ]

    return TreeDataset(
        start_state=DEFAULT_DEMO_STATE,
        nodes=node_map,
        edges=edges,
        fifo_steps=fifo_steps,
        optimal_path_ids=opt_ids,
        optimal_edge_set=opt_edges,
        level_rows=level_rows,
        group_boxes=group_boxes,
        canvas_w=2020.0,
        canvas_h=1170.0,
        solution_depth=10,
        solvable=True,
        default_selected_id="#6",
        compare_info=compare_info,
    )


def _solve_bfs_for_tree(
    start_state: Tuple[int, ...], max_expansions: int = 45000
) -> Tuple[Optional[List[Tuple[str, Tuple[int, ...]]]], Dict[Tuple[int, ...], int]]:
    """Menjalankan BFS FIFO untuk memperoleh jalur optimal & nomor antrean BFS."""
    if start_state == GOAL_STATE:
        return [("Awal", start_state)], {start_state: 0}

    q: FIFOQueue[Tuple[int, ...]] = FIFOQueue()
    q.append(start_state)
    visited: Set[Tuple[int, ...]] = {start_state}
    parent_map: Dict[Tuple[int, ...], Optional[Tuple[int, ...]]] = {start_state: None}
    move_map: Dict[Tuple[int, ...], str] = {start_state: "Awal"}
    bfs_id_map: Dict[Tuple[int, ...], int] = {start_state: 0}
    next_id = 1
    expansions = 0

    while q and expansions < max_expansions:
        curr = q.popleft()
        expansions += 1
        for move, nxt in generate_neighbors(curr):
            if nxt in visited:
                continue
            visited.add(nxt)
            parent_map[nxt] = curr
            move_map[nxt] = move
            bfs_id_map[nxt] = next_id
            next_id += 1
            if nxt == GOAL_STATE:
                path: List[Tuple[str, Tuple[int, ...]]] = []
                cur: Optional[Tuple[int, ...]] = nxt
                while cur is not None:
                    path.append((move_map[cur], cur))
                    cur = parent_map[cur]
                path.reverse()
                return path, bfs_id_map
            q.append(nxt)
    return None, bfs_id_map


def build_dynamic_tree_dataset(start_state: Tuple[int, ...]) -> TreeDataset:
    """Membangun dataset pohon BFS yang menyesuaikan secara dinamis dengan input papan."""
    if start_state == DEFAULT_DEMO_STATE:
        return _build_default_demo_dataset()

    solvable_flag = is_solvable(start_state, GOAL_STATE)
    sol_path: Optional[List[Tuple[str, Tuple[int, ...]]]] = None
    bfs_id_map: Dict[Tuple[int, ...], int] = {start_state: 0}
    if solvable_flag:
        sol_path, bfs_id_map = _solve_bfs_for_tree(start_state)

    sol_states: Set[Tuple[int, ...]] = {st for _, st in sol_path} if sol_path else set()
    sol_depth: Optional[int] = (len(sol_path) - 1) if sol_path else None

    y_l0 = 105.0
    y_l1 = 305.0
    y_l2 = 520.0
    y_l3_9 = 795.0
    y_l10 = 1045.0

    # Bangun Level 0, Level 1, Level 2 secara BFS FIFO
    seen_before_l2: Set[Tuple[int, ...]] = {start_state}
    l1_specs: List[Tuple[str, str, Tuple[int, ...], int]] = []  # (id, move, state, bfs_num)
    bfs_counter = 1

    for move, nxt in generate_neighbors(start_state):
        if nxt not in seen_before_l2:
            seen_before_l2.add(nxt)
        nid = f"#{bfs_counter}"
        l1_specs.append((nid, move, nxt, bfs_counter))
        bfs_counter += 1

    # Level 2 anak per L1
    l2_by_parent: Dict[str, List[Tuple[str, str, Tuple[int, ...], bool, int]]] = {}
    all_l2_items: List[Tuple[str, str, str, Tuple[int, ...], bool, int]] = []
    visited_counter = 1
    for pid, pmove, pstate, _ in l1_specs:
        children: List[Tuple[str, str, Tuple[int, ...], bool, int]] = []
        if pstate != GOAL_STATE:
            for move, nxt in generate_neighbors(pstate):
                is_vis = nxt in seen_before_l2
                if is_vis:
                    cid = f"V{visited_counter}"
                    visited_counter += 1
                    children.append((cid, move, nxt, True, -1))
                    all_l2_items.append((pid, cid, move, nxt, True, -1))
                else:
                    seen_before_l2.add(nxt)
                    cid = f"#{bfs_counter}"
                    children.append((cid, move, nxt, False, bfs_counter))
                    all_l2_items.append((pid, cid, move, nxt, False, bfs_counter))
                    bfs_counter += 1
        l2_by_parent[pid] = children

    # Susun posisi X Level 2 (atau Level 1 jika tidak ada anak L2)
    spacing_x = 156.0
    l2_x_map: Dict[str, float] = {}
    l1_x_map: Dict[str, float] = {}

    if all_l2_items:
        cur_x = 195.0
        for _pid, cid, _mv, _st, _vis, _num in all_l2_items:
            l2_x_map[cid] = cur_x
            cur_x += spacing_x
        for pid, _mv, _st, _num in l1_specs:
            ch = l2_by_parent.get(pid, [])
            if ch:
                xs = [l2_x_map[c[0]] for c in ch]
                l1_x_map[pid] = (min(xs) + max(xs)) / 2.0
            else:
                l1_x_map[pid] = cur_x
                cur_x += spacing_x
        max_tree_x = cur_x + 40.0
    else:
        cur_x = 240.0
        for pid, _mv, _st, _num in l1_specs:
            l1_x_map[pid] = cur_x
            cur_x += 180.0
        max_tree_x = cur_x + 60.0

    l0_x = sum(l1_x_map.values()) / max(1, len(l1_x_map))

    nodes_list: List[TreeNodeSpec] = []
    # L0
    l0_is_goal = start_state == GOAL_STATE
    nodes_list.append(
        TreeNodeSpec(
            node_id="L0",
            bfs_label="#0",
            title="★ L0 — GOAL" if l0_is_goal else "L0 • Papan Awal",
            level=0,
            board=start_state,
            move_desc="Papan Awal = GOAL" if l0_is_goal else "Papan Awal",
            parent_id=None,
            kind="goal" if l0_is_goal else "root",
            badge_text="GOAL (Level 0)" if l0_is_goal else "Akar (Level 0)",
            parent_note="Ini adalah posisi awal yang dimasukkan pengguna (akar pohon BFS).",
            analysis=(
                "Papan awal sudah merupakan GOAL!"
                if l0_is_goal
                else (
                    f"Papan awal memiliki {len(l1_specs)} arah gerak legal (urutan Atas → Bawah → Kiri → Kanan)."
                    if solvable_flag
                    else "Papan ini memiliki jumlah inversi ganjil sehingga tidak dapat mencapai GOAL (Unsolvable)."
                )
            ),
            col_x=l0_x,
            row_y=y_l0,
        )
    )

    state_to_node_id: Dict[Tuple[int, ...], str] = {start_state: "L0"}

    # Level 1 nodes
    for pid, move, state, bfs_num in l1_specs:
        mv_id = MOVE_LABELS_ID.get(move, move)
        moved = find_moved_tile(start_state, state)
        is_goal = state == GOAL_STATE
        is_opt = state in sol_states
        kind = "goal" if is_goal else ("optimal" if is_opt else "branch")
        badge = "GOAL (Level 1)" if is_goal else ("Jalur Solusi Terpendek" if is_opt else "Cabang BFS Lain")
        nodes_list.append(
            TreeNodeSpec(
                node_id=pid,
                bfs_label=f"#{bfs_num}",
                title=f"★ {pid} — GOAL" if is_goal else f"{pid} {mv_id}",
                level=1,
                board=state,
                move_desc=f"Tukar {moved}",
                parent_id="L0",
                kind=kind,
                badge_text=badge,
                parent_note=f"dari L0 • Papan Awal lewat gerakan {mv_id} (tukar ubin {moved}).",
                analysis=(
                    "GOAL ditemukan pada Level 1 (1 langkah)!"
                    if is_goal
                    else (
                        "Berada pada jalur solusi terpendek BFS menuju GOAL."
                        if is_opt
                        else "Cabang BFS alternatif pada Level 1."
                    )
                ),
                col_x=l1_x_map[pid],
                row_y=y_l1,
            )
        )
        if state not in state_to_node_id:
            state_to_node_id[state] = pid

    # Level 2 nodes
    non_opt_siblings: List[str] = []
    opt_l2_id: Optional[str] = None
    for pid, cid, move, state, is_vis, bfs_num in all_l2_items:
        pnode = next(n for n in nodes_list if n.node_id == pid)
        mv_id = MOVE_LABELS_ID.get(move, move)
        if is_vis:
            nodes_list.append(
                TreeNodeSpec(
                    node_id=cid,
                    bfs_label="visited",
                    title="Dibuang: visited",
                    level=2,
                    board=state,
                    move_desc=f"{mv_id} • visited",
                    parent_id=pid,
                    kind="visited",
                    badge_text="Node Dibuang (Visited)",
                    parent_note=f"dari {pnode.title} lewat gerakan {mv_id} (papan sudah pernah dikunjungi).",
                    analysis="Papan ini sudah tercatat pada himpunan visited sehingga langsung dibuang BFS.",
                    col_x=l2_x_map[cid],
                    row_y=y_l2,
                )
            )
        else:
            moved = find_moved_tile(pnode.board, state)
            is_goal = state == GOAL_STATE
            is_opt = state in sol_states and (sol_depth is not None and sol_depth >= 2 and sol_path is not None and sol_path[2][1] == state)
            if is_opt:
                opt_l2_id = cid
            else:
                non_opt_siblings.append(cid)
            kind = "goal" if is_goal else ("optimal" if is_opt else "branch")
            badge = "GOAL (Level 2)" if is_goal else ("Jalur Solusi Terpendek" if is_opt else "Cabang BFS Lain")
            nodes_list.append(
                TreeNodeSpec(
                    node_id=cid,
                    bfs_label=f"#{bfs_num}",
                    title=f"★ {cid} — GOAL" if is_goal else f"{cid} {mv_id}",
                    level=2,
                    board=state,
                    move_desc=f"Tukar {moved}",
                    parent_id=pid,
                    kind=kind,
                    badge_text=badge,
                    parent_note=f"dari {pnode.title} lewat gerakan {mv_id} (tukar ubin {moved}).",
                    analysis=(
                        "GOAL ditemukan pada Level 2 (2 langkah optimal)!"
                        if is_goal
                        else (
                            "Node kunci pada Level 2 yang meneruskan jalur solusi terpendek menuju GOAL."
                            if is_opt
                            else "Cabang BFS lain pada Level 2."
                        )
                    ),
                    col_x=l2_x_map[cid],
                    row_y=y_l2,
                    is_compact_target=not is_opt and not is_goal,
                )
            )
            if state not in state_to_node_id:
                state_to_node_id[state] = cid

    # Level 3 .. GOAL jika kedalaman >= 3
    level_rows: List[Tuple[str, float]] = [
        ("LEVEL 0", y_l0),
        ("LEVEL 1", y_l1),
    ]
    if all_l2_items:
        level_rows.append(("LEVEL 2", y_l2))

    group_boxes: List[Tuple[float, float, float, float, str, str, str, str]] = []
    opt_ids_list: List[str] = ["L0"]
    if sol_path:
        for idx in range(1, min(3, len(sol_path))):
            st = sol_path[idx][1]
            if st in state_to_node_id:
                opt_ids_list.append(state_to_node_id[st])

    canvas_h = 660.0 if all_l2_items else 450.0
    max_chain_x = max_tree_x

    if sol_path is not None and sol_depth is not None and sol_depth >= 3 and opt_l2_id is not None:
        parent_chain_id = opt_l2_id
        if sol_depth == 3:
            # Langsung Level 3 = GOAL
            mv, st = sol_path[3]
            mv_id = MOVE_LABELS_ID.get(mv, mv)
            moved = find_moved_tile(sol_path[2][1], st)
            bfs_n = bfs_id_map.get(st, bfs_counter)
            gx = l2_x_map[opt_l2_id]
            nodes_list.append(
                TreeNodeSpec(
                    node_id="L3",
                    bfs_label=f"#{bfs_n}",
                    title="★ L3 — GOAL",
                    level=3,
                    board=st,
                    move_desc=f"{mv_id}, tukar {moved}",
                    parent_id=parent_chain_id,
                    kind="goal",
                    badge_text="GOAL (Level 3)",
                    parent_note=f"dari {opt_l2_id} lewat gerakan {mv_id} (tukar ubin {moved}).",
                    analysis="GOAL tercapai pada Level 3 (3 langkah optimal)!",
                    col_x=gx,
                    row_y=y_l3_9,
                )
            )
            opt_ids_list.append("L3")
            level_rows.append(("LEVEL 3", y_l3_9))
            canvas_h = 930.0
        else:
            # Rantai Level 3 .. d-1 di baris tengah, lalu Level d = GOAL di baris bawah
            chain_start_x = max(280.0, l2_x_map[opt_l2_id])
            chain_x = chain_start_x
            prev_st = sol_path[2][1]
            for lv in range(3, sol_depth):
                mv, st = sol_path[lv]
                mv_id = MOVE_LABELS_ID.get(mv, mv)
                moved = find_moved_tile(prev_st, st)
                nid = f"L{lv}"
                bfs_n = bfs_id_map.get(st, bfs_counter + lv)
                nodes_list.append(
                    TreeNodeSpec(
                        node_id=nid,
                        bfs_label=f"#{bfs_n}",
                        title=f"{nid} {mv_id}",
                        level=lv,
                        board=st,
                        move_desc=f"Tukar {moved}",
                        parent_id=parent_chain_id,
                        kind="optimal",
                        badge_text="Jalur Solusi Terpendek",
                        parent_note=f"dari {parent_chain_id} lewat gerakan {mv_id} (tukar ubin {moved}).",
                        analysis=f"Langkah ke-{lv} dari {sol_depth} langkah jalur solusi terpendek BFS.",
                        col_x=chain_x,
                        row_y=y_l3_9,
                    )
                )
                opt_ids_list.append(nid)
                parent_chain_id = nid
                prev_st = st
                chain_x += 175.0

            last_chain_x = chain_x - 175.0
            mv_g, st_g = sol_path[sol_depth]
            mv_g_id = MOVE_LABELS_ID.get(mv_g, mv_g)
            moved_g = find_moved_tile(prev_st, st_g)
            bfs_ng = bfs_id_map.get(st_g, bfs_counter + sol_depth)
            goal_nid = f"L{sol_depth}"
            nodes_list.append(
                TreeNodeSpec(
                    node_id=goal_nid,
                    bfs_label=f"#{bfs_ng}",
                    title=f"★ {goal_nid} — GOAL",
                    level=sol_depth,
                    board=st_g,
                    move_desc=f"{mv_g_id}, tukar {moved_g}",
                    parent_id=parent_chain_id,
                    kind="goal",
                    badge_text=f"GOAL (Level {sol_depth})",
                    parent_note=f"dari {parent_chain_id} lewat gerakan {mv_g_id} (tukar ubin {moved_g}).",
                    analysis=f"GOAL tercapai pada kedalaman {sol_depth} ({sol_depth} langkah optimal, {sol_depth + 1} papan)!",
                    col_x=last_chain_x,
                    row_y=y_l10,
                )
            )
            opt_ids_list.append(goal_nid)

            level_rows.append((f"LEVEL 3 → {sol_depth - 1}", y_l3_9))
            level_rows.append((f"LEVEL {sol_depth}", y_l10))
            group_boxes.append(
                (
                    chain_start_x - 90.0,
                    675.0,
                    last_chain_x + 92.0,
                    915.0,
                    f"Jalur Solusi Terpendek: L3 → L{sol_depth - 1} ({sol_depth} langkah optimal menuju GOAL)",
                    TREE_COLORS["green_bg"],
                    TREE_COLORS["green_border"],
                    TREE_COLORS["green_text"],
                )
            )
            max_chain_x = max(max_tree_x, last_chain_x + 140.0)
            canvas_h = 1170.0

    node_map = {n.node_id: n for n in nodes_list}
    edges = [(n.parent_id, n.node_id) for n in nodes_list if n.parent_id is not None]
    opt_ids = tuple(opt_ids_list)
    opt_edges = {(opt_ids[i], opt_ids[i + 1]) for i in range(len(opt_ids) - 1)}

    # Bangun animasi sapuan FIFO dinamis
    l1_ids = tuple(pid for pid, _, _, _ in l1_specs)
    fifo_steps: List[FifoSweepStep] = [
        FifoSweepStep(
            active_id=None,
            expanded_ids=(),
            queue_ids=("L0",),
            status_text="Sapuan FIFO: Siap (L0 di antrean)",
            queue_caption="Antrean FIFO dimulai dari satu kartu: L0 (Papan Awal).",
        )
    ]
    if l1_ids:
        expanded_so_far: List[str] = ["L0", *l1_ids]
        fifo_steps.append(
            FifoSweepStep(
                active_id="L0",
                expanded_ids=tuple(expanded_so_far),
                queue_ids=l1_ids,
                status_text=f"Sapuan FIFO: L0 keluar → {', '.join(l1_ids)} masuk",
                queue_caption=f"L0 keluar dari DEPAN; {len(l1_ids)} anak Level 1 masuk dari BELAKANG antrean FIFO.",
            )
        )
        queue_sim: List[str] = list(l1_ids)
        for pid, _mv, _st, _num in l1_specs:
            if queue_sim and queue_sim[0] == pid:
                queue_sim.pop(0)
            ch_list = l2_by_parent.get(pid, [])
            new_valid = [c[0] for c in ch_list if not c[3]]
            expanded_so_far.extend(c[0] for c in ch_list)
            queue_sim.extend(new_valid)
            fifo_steps.append(
                FifoSweepStep(
                    active_id=pid,
                    expanded_ids=tuple(expanded_so_far),
                    queue_ids=tuple(queue_sim) if queue_sim else ("(kosong)",),
                    status_text=f"Sapuan FIFO: {pid} keluar → {', '.join(new_valid) if new_valid else 'visited'}",
                    queue_caption=(
                        f"{pid} keluar dari DEPAN antrean; anak baru ({', '.join(new_valid)}) masuk di BELAKANG."
                        if new_valid
                        else f"{pid} diekspansi (anaknya sudah visited / GOAL)."
                    ),
                )
            )

    # Kartu perbandingan dinamis di sidebar kanan
    default_sel = opt_ids[-1] if len(opt_ids) <= 3 else opt_ids[2]
    if opt_l2_id and non_opt_siblings:
        cmp_left_id = non_opt_siblings[0]
        ln = node_map[cmp_left_id]
        rn = node_map[opt_l2_id]
        lh, _ = compute_manhattan_details(ln.board)
        rh, _ = compute_manhattan_details(rn.board)
        compare_info = CompareCardInfo(
            heading=f"Kenapa {rn.title} Optimal\n& {ln.title} Bukan?",
            badge="Perbandingan Dinamis",
            left_title=f"{ln.title} (Cabang Lain)",
            left_board=ln.board,
            left_lines=(f"g = 2, h = {lh}", f"f = {2 + lh} (batas bawah)", "Cabang alternatif BFS"),
            left_node_id=cmp_left_id,
            right_title=f"{rn.title} (Optimal ★)",
            right_board=rn.board,
            right_lines=(f"g = 2, h = {rh}", f"f = {2 + rh} (jalur solusi)", f"Menuju GOAL di Level {sol_depth}"),
            right_node_id=opt_l2_id,
            math_note=(
                f"Perbandingan otomatis untuk papan input saat ini: {rn.title} berada pada jalur optimal "
                f"{sol_depth} langkah menuju GOAL dengan f(n) = 2 + {rh} = {2 + rh}, sedangkan {ln.title} "
                f"merupakan cabang BFS lain dengan f(n) = 2 + {lh} = {2 + lh}."
            ),
        )
    else:
        rn = node_map[default_sel]
        rh, _ = compute_manhattan_details(rn.board)
        lh0, _ = compute_manhattan_details(start_state)
        compare_info = CompareCardInfo(
            heading="Ringkasan Jalur Papan Input\n(L0 → GOAL)",
            badge="Analisis Input Baru",
            left_title="L0 (Papan Awal)",
            left_board=start_state,
            left_lines=("g = 0, h = " + str(lh0), f"f = {lh0}", "Titik awal pencarian"),
            left_node_id="L0",
            right_title=f"{rn.title}",
            right_board=rn.board,
            right_lines=(f"g = {rn.level}, h = {rh}", f"f = {rn.level + rh}", "Status: " + ("Soluble" if solvable_flag else "Unsolvable")),
            right_node_id=default_sel,
            math_note=(
                f"Pohon BFS ini dibuat otomatis dari papan input: {format_board_inline(start_state)}. "
                + (
                    f"Jalur terpendek mencapai GOAL ditemukan dalam {sol_depth} langkah."
                    if sol_depth is not None
                    else "Papan ini tidak dapat diselesaikan menuju 1 2 3 / 4 5 6 / 7 8 0."
                )
            ),
        )

    return TreeDataset(
        start_state=start_state,
        nodes=node_map,
        edges=edges,
        fifo_steps=fifo_steps,
        optimal_path_ids=opt_ids,
        optimal_edge_set=opt_edges,
        level_rows=level_rows,
        group_boxes=group_boxes,
        canvas_w=max(1200.0, max_chain_x),
        canvas_h=canvas_h,
        solution_depth=sol_depth,
        solvable=solvable_flag,
        default_selected_id=default_sel,
        compare_info=compare_info,
    )


def _cubic_bezier_points(
    x0: float, y0: float, cx0: float, cy0: float, cx1: float, cy1: float, x1: float, y1: float, steps: int = 18
) -> List[float]:
    """Menghasilkan daftar koordinat datar [x, y, ...] untuk kurva Bezier kubik."""
    pts: List[float] = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = (mt**3) * x0 + 3 * (mt**2) * t * cx0 + 3 * mt * (t**2) * cx1 + (t**3) * x1
        y = (mt**3) * y0 + 3 * (mt**2) * t * cy0 + 3 * mt * (t**2) * cy1 + (t**3) * y1
        pts.extend((x, y))
    return pts


class BFSTreeTab(ttk.Frame):
    """Tab Visualisasi Pohon Pencarian BFS (FIFO) yang menyesuaikan dengan input papan."""

    def __init__(
        self,
        parent: tk.Widget,
        fonts: Dict[str, Tuple[str, int, str]],
        initial_state: Tuple[int, ...] = DEFAULT_DEMO_STATE,
        on_status: Optional[Callable[[str], None]] = None,
    ) -> None:
        super().__init__(parent, padding=8)
        self.fonts = fonts
        self.on_status = on_status

        self.dataset: TreeDataset = build_dynamic_tree_dataset(initial_state)
        self._validation_summary = self._validate_dataset()

        # State interaktif
        self.selected_node_id: str = self.dataset.default_selected_id
        self.show_solution_path: bool = False
        self.compact_level2: bool = False
        self.show_visited: bool = True
        self.screenshot_mode: bool = False
        self.zoom: float = 0.55
        self.fifo_step_idx: int = 0
        self.is_playing: bool = False
        self._play_after_id: Optional[str] = None

        self._build_ui()
        self._apply_dataset_texts()
        self._render_all()
        self.after(120, self._fit_to_screen)

    # ------------------------------------------------------------------
    # Sinkronisasi dengan input papan baru dari Tab 1
    # ------------------------------------------------------------------
    def set_start_state(self, new_state: Tuple[int, ...]) -> None:
        """Memperbarui pohon pencarian BFS apabila papan input berubah."""
        if len(new_state) != 9 or sorted(new_state) != list(range(9)):
            return
        if new_state == self.dataset.start_state:
            return
        self._stop_play()
        self.dataset = build_dynamic_tree_dataset(new_state)
        self._validation_summary = self._validate_dataset()
        self.selected_node_id = self.dataset.default_selected_id
        self.fifo_step_idx = 0
        self._apply_dataset_texts()
        self._rebuild_compare_card()
        self._render_all()
        self.after(60, self._fit_to_screen)

    @property
    def nodes(self) -> Dict[str, TreeNodeSpec]:
        return self.dataset.nodes

    @property
    def edges(self) -> List[Tuple[str, str]]:
        return self.dataset.edges

    @property
    def fifo_steps(self) -> List[FifoSweepStep]:
        return self.dataset.fifo_steps

    # ------------------------------------------------------------------
    # Validasi otomatis dataset papan & jarak Manhattan
    # ------------------------------------------------------------------
    def _validate_dataset(self) -> str:
        checked = 0
        for node in self.dataset.nodes.values():
            if len(node.board) != 9 or sorted(node.board) != list(range(9)):
                raise ValueError(f"Papan tidak valid pada node {node.node_id}")
            compute_manhattan_details(node.board)
            checked += 1
        return f"✓ Validasi Otomatis Lulus: {checked} papan & Manhattan h(n) akurat"

    # ------------------------------------------------------------------
    # Penyusunan UI
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        self.configure(style="App.TFrame")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # 1. Header atas
        self.header_frame = tk.Frame(self, bg=TREE_COLORS["bg_page"])
        self.header_frame.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self.header_frame.columnconfigure(0, weight=1)

        badge_lbl = tk.Label(
            self.header_frame,
            text="VISUALISASI POHON PENCARIAN BFS • ANTREAN FIFO (DINAMIS SESUAI INPUT)",
            bg=TREE_COLORS["blue_soft"],
            fg=TREE_COLORS["blue_text"],
            font=(self.fonts["small"][0], 8, "bold"),
            padx=8,
            pady=2,
        )
        badge_lbl.grid(row=0, column=0, sticky="w")

        self.header_title_var = tk.StringVar()
        tk.Label(
            self.header_frame,
            textvariable=self.header_title_var,
            bg=TREE_COLORS["bg_page"],
            fg=TREE_COLORS["text_primary"],
            font=(self.fonts["title"][0], 13, "bold"),
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        self.header_sub_var = tk.StringVar()
        tk.Label(
            self.header_frame,
            textvariable=self.header_sub_var,
            bg=TREE_COLORS["bg_page"],
            fg=TREE_COLORS["text_secondary"],
            font=self.fonts["small"],
        ).grid(row=2, column=0, sticky="w")

        self.btn_screenshot = tk.Button(
            self.header_frame,
            text="📷 Mode Screenshot",
            command=self._toggle_screenshot_mode,
            bg=TREE_COLORS["bg_card"],
            fg=TREE_COLORS["text_primary"],
            activebackground=TREE_COLORS["bg_subtle"],
            relief="solid",
            bd=1,
            font=self.fonts["body_bold"],
            padx=10,
            pady=5,
            cursor="hand2",
        )
        self.btn_screenshot.grid(row=0, column=1, rowspan=3, sticky="e", padx=(10, 0))

        # 2. Toolbar kontrol
        self.toolbar_frame = tk.Frame(
            self,
            bg=TREE_COLORS["bg_card"],
            highlightbackground=TREE_COLORS["border"],
            highlightthickness=1,
            padx=8,
            pady=6,
        )
        self.toolbar_frame.grid(row=1, column=0, sticky="ew", pady=(0, 8))

        self.btn_play = tk.Button(
            self.toolbar_frame,
            text="▶ Putar Urutan FIFO",
            command=self._toggle_play,
            bg=TREE_COLORS["blue_border"],
            fg="#FFFFFF",
            activebackground="#2563EB",
            activeforeground="#FFFFFF",
            relief="flat",
            font=self.fonts["body_bold"],
            padx=10,
            pady=4,
            cursor="hand2",
        )
        self.btn_play.pack(side="left", padx=(0, 6))

        self.btn_step = tk.Button(
            self.toolbar_frame,
            text="Langkah Berikutnya",
            command=self._next_fifo_step,
            bg=TREE_COLORS["bg_card"],
            fg=TREE_COLORS["text_primary"],
            relief="solid",
            bd=1,
            font=self.fonts["body"],
            padx=9,
            pady=4,
            cursor="hand2",
        )
        self.btn_step.pack(side="left", padx=(0, 6))

        self.btn_reset = tk.Button(
            self.toolbar_frame,
            text="Reset",
            command=self._reset_fifo,
            bg=TREE_COLORS["bg_card"],
            fg=TREE_COLORS["text_primary"],
            relief="solid",
            bd=1,
            font=self.fonts["body"],
            padx=9,
            pady=4,
            cursor="hand2",
        )
        self.btn_reset.pack(side="left", padx=(0, 10))

        self.solution_btn_var = tk.StringVar(value="★ Tunjukkan Jalur Solusi")
        self.btn_solution = tk.Button(
            self.toolbar_frame,
            textvariable=self.solution_btn_var,
            command=self._toggle_solution_path,
            bg=TREE_COLORS["green_bg"],
            fg=TREE_COLORS["green_text"],
            relief="solid",
            bd=1,
            font=self.fonts["body_bold"],
            padx=10,
            pady=4,
            cursor="hand2",
        )
        self.btn_solution.pack(side="left", padx=(0, 6))

        self.btn_compact = tk.Button(
            self.toolbar_frame,
            text="Level 2: Grid Penuh",
            command=self._toggle_compact_l2,
            bg=TREE_COLORS["bg_card"],
            fg=TREE_COLORS["text_primary"],
            relief="solid",
            bd=1,
            font=self.fonts["body"],
            padx=9,
            pady=4,
            cursor="hand2",
        )
        self.btn_compact.pack(side="left", padx=(0, 6))

        self.btn_visited = tk.Button(
            self.toolbar_frame,
            text="Node Dibuang (Visited): Tampil",
            command=self._toggle_visited,
            bg=TREE_COLORS["red_bg"],
            fg=TREE_COLORS["red_text"],
            relief="solid",
            bd=1,
            font=self.fonts["body"],
            padx=9,
            pady=4,
            cursor="hand2",
        )
        self.btn_visited.pack(side="left", padx=(0, 6))

        # Kontrol zoom di sisi kanan toolbar
        zoom_box = tk.Frame(self.toolbar_frame, bg=TREE_COLORS["bg_card"])
        zoom_box.pack(side="right")

        tk.Button(
            zoom_box,
            text="−",
            command=lambda: self._adjust_zoom(-0.10),
            bg=TREE_COLORS["bg_card"],
            fg=TREE_COLORS["text_primary"],
            relief="solid",
            bd=1,
            font=self.fonts["body_bold"],
            width=3,
            cursor="hand2",
        ).pack(side="left")

        self.zoom_var = tk.StringVar(value="55%")
        tk.Label(
            zoom_box,
            textvariable=self.zoom_var,
            bg=TREE_COLORS["bg_card"],
            fg=TREE_COLORS["text_secondary"],
            font=self.fonts["body_bold"],
            width=5,
        ).pack(side="left", padx=4)

        tk.Button(
            zoom_box,
            text="+",
            command=lambda: self._adjust_zoom(0.10),
            bg=TREE_COLORS["bg_card"],
            fg=TREE_COLORS["text_primary"],
            relief="solid",
            bd=1,
            font=self.fonts["body_bold"],
            width=3,
            cursor="hand2",
        ).pack(side="left", padx=(0, 6))

        tk.Button(
            zoom_box,
            text="Fit-to-Screen",
            command=self._fit_to_screen,
            bg=TREE_COLORS["bg_card"],
            fg=TREE_COLORS["text_primary"],
            relief="solid",
            bd=1,
            font=self.fonts["body"],
            padx=8,
            pady=3,
            cursor="hand2",
        ).pack(side="left")

        # 3. Area konten utama
        self.body_pane = tk.Frame(self, bg=TREE_COLORS["bg_page"])
        self.body_pane.grid(row=2, column=0, sticky="nsew")
        self.body_pane.columnconfigure(0, weight=1)
        self.body_pane.rowconfigure(0, weight=1)

        # Panel Kiri
        self.left_card = tk.Frame(
            self.body_pane,
            bg=TREE_COLORS["bg_card"],
            highlightbackground=TREE_COLORS["border"],
            highlightthickness=1,
        )
        self.left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.left_card.columnconfigure(0, weight=1)
        self.left_card.rowconfigure(1, weight=1)

        left_hdr = tk.Frame(self.left_card, bg=TREE_COLORS["bg_card"], padx=10, pady=7)
        left_hdr.grid(row=0, column=0, sticky="ew")
        left_hdr.columnconfigure(0, weight=1)

        title_row = tk.Frame(left_hdr, bg=TREE_COLORS["bg_card"])
        title_row.grid(row=0, column=0, sticky="ew")
        title_row.columnconfigure(1, weight=1)

        tk.Label(
            title_row,
            text="Struktur Pohon Pencarian BFS (Vertikal per Level)",
            bg=TREE_COLORS["bg_card"],
            fg=TREE_COLORS["text_primary"],
            font=self.fonts["subheading"],
        ).grid(row=0, column=0, sticky="w")

        tk.Label(
            title_row,
            text="Klik node untuk g(n), h(n), f(n)",
            bg=TREE_COLORS["blue_soft"],
            fg=TREE_COLORS["blue_text"],
            font=self.fonts["small"],
            padx=7,
            pady=2,
        ).grid(row=0, column=1, sticky="w", padx=(8, 8))

        self.fifo_status_var = tk.StringVar(value="Sapuan FIFO: Siap (L0 di antrean)")
        tk.Label(
            title_row,
            textvariable=self.fifo_status_var,
            bg=TREE_COLORS["bg_subtle"],
            fg=TREE_COLORS["text_secondary"],
            font=self.fonts["small"],
            padx=8,
            pady=2,
        ).grid(row=0, column=2, sticky="e")

        # Canvas Pohon + Scrollbar
        canvas_wrap = tk.Frame(self.left_card, bg=TREE_COLORS["bg_canvas"])
        canvas_wrap.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 6))
        canvas_wrap.columnconfigure(0, weight=1)
        canvas_wrap.rowconfigure(0, weight=1)

        self.tree_canvas = tk.Canvas(
            canvas_wrap,
            bg=TREE_COLORS["bg_canvas"],
            highlightthickness=1,
            highlightbackground=TREE_COLORS["border_soft"],
        )
        self.tree_canvas.grid(row=0, column=0, sticky="nsew")

        vbar = ttk.Scrollbar(canvas_wrap, orient="vertical", command=self.tree_canvas.yview)
        vbar.grid(row=0, column=1, sticky="ns")
        hbar = ttk.Scrollbar(canvas_wrap, orient="horizontal", command=self.tree_canvas.xview)
        hbar.grid(row=1, column=0, sticky="ew")
        self.tree_canvas.configure(yscrollcommand=vbar.set, xscrollcommand=hbar.set)

        self.tree_canvas.bind("<ButtonPress-2>", self._on_pan_start)
        self.tree_canvas.bind("<B2-Motion>", self._on_pan_move)
        self.tree_canvas.bind("<ButtonPress-3>", self._on_pan_start)
        self.tree_canvas.bind("<B3-Motion>", self._on_pan_move)
        self.tree_canvas.bind("<Control-MouseWheel>", self._on_ctrl_wheel)

        # Strip Isi Antrean FIFO Saat Ini
        self.queue_strip = tk.Frame(
            self.left_card,
            bg=TREE_COLORS["bg_card"],
            highlightbackground=TREE_COLORS["border_soft"],
            highlightthickness=1,
            padx=10,
            pady=7,
        )
        self.queue_strip.grid(row=2, column=0, sticky="ew", padx=8, pady=(0, 8))
        self.queue_strip.columnconfigure(0, weight=1)

        q_top = tk.Frame(self.queue_strip, bg=TREE_COLORS["bg_card"])
        q_top.grid(row=0, column=0, sticky="ew")
        q_top.columnconfigure(0, weight=1)

        self.queue_title_var = tk.StringVar(value="Isi Antrean FIFO Saat Ini — Awal (belum dimulai)")
        tk.Label(
            q_top,
            textvariable=self.queue_title_var,
            bg=TREE_COLORS["bg_card"],
            fg=TREE_COLORS["text_primary"],
            font=self.fonts["body_bold"],
        ).grid(row=0, column=0, sticky="w")

        self.queue_count_var = tk.StringVar(value="1 node di antrean")
        tk.Label(
            q_top,
            textvariable=self.queue_count_var,
            bg=TREE_COLORS["green_soft"],
            fg=TREE_COLORS["green_text"],
            font=self.fonts["small"],
            padx=8,
            pady=2,
        ).grid(row=0, column=1, sticky="e")

        self.queue_pills_frame = tk.Frame(self.queue_strip, bg=TREE_COLORS["bg_card"])
        self.queue_pills_frame.grid(row=1, column=0, sticky="ew", pady=(5, 3))

        self.queue_caption_var = tk.StringVar(value="")
        tk.Label(
            self.queue_strip,
            textvariable=self.queue_caption_var,
            bg=TREE_COLORS["bg_card"],
            fg=TREE_COLORS["text_muted"],
            font=self.fonts["small"],
            anchor="w",
        ).grid(row=2, column=0, sticky="ew")

        # Panel Kanan (Sidebar scrollable)
        self.right_container = tk.Frame(self.body_pane, bg=TREE_COLORS["bg_page"], width=360)
        self.right_container.grid(row=0, column=1, sticky="ns")
        self.right_container.grid_propagate(False)
        self.right_container.rowconfigure(0, weight=1)
        self.right_container.columnconfigure(0, weight=1)

        self.side_canvas = tk.Canvas(
            self.right_container,
            bg=TREE_COLORS["bg_page"],
            highlightthickness=0,
            width=342,
        )
        self.side_canvas.grid(row=0, column=0, sticky="nsew")
        side_scroll = ttk.Scrollbar(self.right_container, orient="vertical", command=self.side_canvas.yview)
        side_scroll.grid(row=0, column=1, sticky="ns")
        self.side_canvas.configure(yscrollcommand=side_scroll.set)

        self.side_inner = tk.Frame(self.side_canvas, bg=TREE_COLORS["bg_page"])
        self._side_win_id = self.side_canvas.create_window((0, 0), window=self.side_inner, anchor="nw")
        self.side_inner.bind(
            "<Configure>",
            lambda _e: self.side_canvas.configure(scrollregion=self.side_canvas.bbox("all")),
        )
        self.side_canvas.bind(
            "<Configure>",
            lambda e: self.side_canvas.itemconfigure(self._side_win_id, width=e.width),
        )

        self._build_sidebar_cards()

        # 4. Footer legenda & validasi otomatis
        self.footer_frame = tk.Frame(
            self,
            bg=TREE_COLORS["bg_card"],
            highlightbackground=TREE_COLORS["border"],
            highlightthickness=1,
            padx=10,
            pady=6,
        )
        self.footer_frame.grid(row=3, column=0, sticky="ew", pady=(6, 0))

        leg_row = tk.Frame(self.footer_frame, bg=TREE_COLORS["bg_card"])
        leg_row.pack(fill="x")

        legends = [
            (TREE_COLORS["blue_soft"], TREE_COLORS["blue_border"], "Akar (Level 0)"),
            (TREE_COLORS["green_soft"], TREE_COLORS["green_border"], "Jalur Solusi Terpendek"),
            (TREE_COLORS["red_soft"], TREE_COLORS["red_border"], "Node Dibuang (visited)"),
            (TREE_COLORS["gray_bg"], TREE_COLORS["gray_border"], "Cabang BFS Lain"),
            (TREE_COLORS["blue_soft"], TREE_COLORS["blue_border"], "Ubin 0 (Ruang Kosong)"),
        ]
        for bg_c, bd_c, lbl_txt in legends:
            item = tk.Frame(leg_row, bg=TREE_COLORS["bg_card"])
            item.pack(side="left", padx=(0, 14))
            swatch = tk.Frame(item, bg=bg_c, highlightbackground=bd_c, highlightthickness=1, width=12, height=12)
            swatch.pack(side="left", padx=(0, 5))
            tk.Label(
                item,
                text=lbl_txt,
                bg=TREE_COLORS["bg_card"],
                fg=TREE_COLORS["text_primary"],
                font=self.fonts["small"],
            ).pack(side="left")

        self.validation_var = tk.StringVar(value=self._validation_summary)
        tk.Label(
            leg_row,
            textvariable=self.validation_var,
            bg=TREE_COLORS["green_bg"],
            fg=TREE_COLORS["green_text"],
            font=self.fonts["small"],
            padx=8,
            pady=2,
        ).pack(side="right")

        self.exit_ss_btn = tk.Button(
            self,
            text="Keluar Mode Screenshot (Esc)",
            command=self._toggle_screenshot_mode,
            bg=TREE_COLORS["text_primary"],
            fg="#FFFFFF",
            relief="flat",
            font=self.fonts["body_bold"],
            padx=10,
            pady=4,
            cursor="hand2",
        )

    def _build_sidebar_cards(self) -> None:
        # ---- Kartu 1: Detail Node Terpilih ----
        detail_card = tk.Frame(
            self.side_inner,
            bg=TREE_COLORS["bg_card"],
            highlightbackground=TREE_COLORS["border"],
            highlightthickness=1,
            padx=10,
            pady=10,
        )
        detail_card.pack(fill="x", pady=(0, 8))
        detail_card.columnconfigure(0, weight=1)

        dhdr = tk.Frame(detail_card, bg=TREE_COLORS["bg_card"])
        dhdr.pack(fill="x", pady=(0, 8))
        tk.Label(
            dhdr,
            text="Detail Node Terpilih",
            bg=TREE_COLORS["bg_card"],
            fg=TREE_COLORS["text_primary"],
            font=self.fonts["heading"],
        ).pack(side="left")
        self.detail_badge_lbl = tk.Label(
            dhdr,
            text="Jalur Solusi Terpendek",
            bg=TREE_COLORS["green_soft"],
            fg=TREE_COLORS["green_text"],
            font=self.fonts["small"],
            padx=7,
            pady=2,
        )
        self.detail_badge_lbl.pack(side="right")

        top_info = tk.Frame(detail_card, bg=TREE_COLORS["bg_card"])
        top_info.pack(fill="x", pady=(0, 8))

        self.detail_grid_frame = tk.Frame(top_info, bg=TREE_COLORS["bg_card"])
        self.detail_grid_frame.pack(side="left", padx=(0, 10))
        self.detail_tile_labels: List[tk.Label] = []
        for idx in range(9):
            lbl = tk.Label(
                self.detail_grid_frame,
                text="0",
                width=2,
                height=1,
                font=(self.fonts["tile_sm"][0], 12, "bold"),
                relief="solid",
                bd=1,
            )
            lbl.grid(row=idx // 3, column=idx % 3, padx=2, pady=2, ipadx=4, ipady=3)
            self.detail_tile_labels.append(lbl)

        meta_col = tk.Frame(top_info, bg=TREE_COLORS["bg_card"])
        meta_col.pack(side="left", fill="both", expand=True)
        self.detail_name_var = tk.StringVar()
        tk.Label(
            meta_col,
            textvariable=self.detail_name_var,
            bg=TREE_COLORS["bg_card"],
            fg=TREE_COLORS["text_primary"],
            font=self.fonts["subheading"],
            anchor="w",
            wraplength=190,
            justify="left",
        ).pack(fill="x")

        self.detail_board_str_var = tk.StringVar()
        tk.Label(
            meta_col,
            textvariable=self.detail_board_str_var,
            bg=TREE_COLORS["bg_card"],
            fg=TREE_COLORS["text_muted"],
            font=self.fonts["mono"],
            anchor="w",
        ).pack(fill="x", pady=(2, 2))

        self.detail_bfs_id_var = tk.StringVar()
        tk.Label(
            meta_col,
            textvariable=self.detail_bfs_id_var,
            bg=TREE_COLORS["bg_card"],
            fg=TREE_COLORS["text_secondary"],
            font=self.fonts["small"],
            anchor="w",
        ).pack(fill="x")

        metrics_row = tk.Frame(detail_card, bg=TREE_COLORS["bg_card"])
        metrics_row.pack(fill="x", pady=(0, 8))
        for col_i in range(3):
            metrics_row.columnconfigure(col_i, weight=1)

        self.metric_g_var = tk.StringVar()
        self.metric_h_var = tk.StringVar()
        self.metric_f_var = tk.StringVar()

        metric_defs = [
            ("Kedalaman g(n)", self.metric_g_var, "langkah ditempuh", TREE_COLORS["bg_subtle"], TREE_COLORS["text_primary"]),
            ("Manhattan h(n)", self.metric_h_var, "jarak ubin 1–8", TREE_COLORS["bg_subtle"], TREE_COLORS["text_primary"]),
            ("f(n) = g + h", self.metric_f_var, "batas bawah total", TREE_COLORS["green_bg"], TREE_COLORS["green_text"]),
        ]
        for col_i, (cap, var, sub, bg_m, fg_m) in enumerate(metric_defs):
            box = tk.Frame(
                metrics_row,
                bg=bg_m,
                highlightbackground=TREE_COLORS["border_soft"],
                highlightthickness=1,
                padx=6,
                pady=5,
            )
            box.grid(row=0, column=col_i, sticky="ew", padx=(0 if col_i == 0 else 4, 0))
            tk.Label(box, text=cap, bg=bg_m, fg=TREE_COLORS["text_muted"], font=self.fonts["small"]).pack()
            tk.Label(box, textvariable=var, bg=bg_m, fg=fg_m, font=(self.fonts["title"][0], 13, "bold")).pack()
            tk.Label(box, text=sub, bg=bg_m, fg=TREE_COLORS["text_muted"], font=(self.fonts["small"][0], 7, "normal")).pack()

        self.detail_parent_var = tk.StringVar()
        tk.Label(
            detail_card,
            textvariable=self.detail_parent_var,
            bg=TREE_COLORS["bg_subtle"],
            fg=TREE_COLORS["text_primary"],
            font=self.fonts["small"],
            justify="left",
            wraplength=305,
            padx=8,
            pady=6,
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        self.detail_analysis_var = tk.StringVar()
        tk.Label(
            detail_card,
            textvariable=self.detail_analysis_var,
            bg=TREE_COLORS["bg_subtle"],
            fg=TREE_COLORS["text_secondary"],
            font=self.fonts["small"],
            justify="left",
            wraplength=305,
            padx=8,
            pady=6,
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        self.detail_manhattan_var = tk.StringVar()
        tk.Label(
            detail_card,
            textvariable=self.detail_manhattan_var,
            bg=TREE_COLORS["bg_canvas"],
            fg=TREE_COLORS["text_secondary"],
            font=self.fonts["mono"],
            justify="left",
            wraplength=305,
            padx=8,
            pady=6,
            anchor="w",
        ).pack(fill="x")

        # ---- Kartu 2: Perbandingan Langsung (dibangun dinamis sesuai dataset) ----
        self.cmp_card = tk.Frame(
            self.side_inner,
            bg=TREE_COLORS["bg_card"],
            highlightbackground=TREE_COLORS["border"],
            highlightthickness=1,
            padx=10,
            pady=10,
        )
        self.cmp_card.pack(fill="x")
        self._rebuild_compare_card()

    def _rebuild_compare_card(self) -> None:
        for w in self.cmp_card.winfo_children():
            w.destroy()

        info = self.dataset.compare_info
        chdr = tk.Frame(self.cmp_card, bg=TREE_COLORS["bg_card"])
        chdr.pack(fill="x", pady=(0, 8))
        tk.Label(
            chdr,
            text=info.heading,
            bg=TREE_COLORS["bg_card"],
            fg=TREE_COLORS["text_primary"],
            font=self.fonts["subheading"],
            justify="left",
        ).pack(side="left")
        tk.Label(
            chdr,
            text=info.badge,
            bg=TREE_COLORS["blue_soft"],
            fg=TREE_COLORS["blue_text"],
            font=self.fonts["small"],
            padx=7,
            pady=2,
        ).pack(side="right", anchor="n")

        cols = tk.Frame(self.cmp_card, bg=TREE_COLORS["bg_card"])
        cols.pack(fill="x", pady=(0, 8))
        cols.columnconfigure(0, weight=1)
        cols.columnconfigure(1, weight=1)

        self._build_mini_compare_box(
            cols,
            col=0,
            title=info.left_title,
            board=info.left_board,
            line1=info.left_lines[0],
            line2=info.left_lines[1],
            line3=info.left_lines[2],
            bg=TREE_COLORS["amber_bg"],
            bd=TREE_COLORS["amber_border"],
            fg_accent=TREE_COLORS["amber_text"],
            node_id=info.left_node_id,
        )
        self._build_mini_compare_box(
            cols,
            col=1,
            title=info.right_title,
            board=info.right_board,
            line1=info.right_lines[0],
            line2=info.right_lines[1],
            line3=info.right_lines[2],
            bg=TREE_COLORS["green_bg"],
            bd=TREE_COLORS["green_border"],
            fg_accent=TREE_COLORS["green_text"],
            node_id=info.right_node_id,
        )

        tk.Label(
            self.cmp_card,
            text=info.math_note,
            bg=TREE_COLORS["bg_subtle"],
            fg=TREE_COLORS["text_secondary"],
            font=self.fonts["small"],
            justify="left",
            wraplength=305,
            padx=8,
            pady=7,
            anchor="w",
        ).pack(fill="x")

    def _build_mini_compare_box(
        self,
        parent: tk.Widget,
        col: int,
        title: str,
        board: Tuple[int, ...],
        line1: str,
        line2: str,
        line3: str,
        bg: str,
        bd: str,
        fg_accent: str,
        node_id: str,
    ) -> None:
        box = tk.Frame(
            parent,
            bg=bg,
            highlightbackground=bd,
            highlightthickness=1,
            padx=6,
            pady=6,
            cursor="hand2",
        )
        box.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 4, 0))
        box.bind("<Button-1>", lambda _e, nid=node_id: self._select_node(nid))

        lbl_t = tk.Label(box, text=title, bg=bg, fg=fg_accent, font=(self.fonts["small"][0], 8, "bold"))
        lbl_t.pack(pady=(0, 4))
        lbl_t.bind("<Button-1>", lambda _e, nid=node_id: self._select_node(nid))

        gf = tk.Frame(box, bg=bg)
        gf.pack(pady=(0, 4))
        for idx, val in enumerate(board):
            t_bg = TREE_COLORS["blue_soft"] if val == 0 else "#FFFFFF"
            t_fg = TREE_COLORS["blue_text"] if val == 0 else TREE_COLORS["text_primary"]
            tl = tk.Label(
                gf,
                text=str(val),
                width=2,
                bg=t_bg,
                fg=t_fg,
                font=(self.fonts["small"][0], 8, "bold"),
                relief="solid",
                bd=1,
            )
            tl.grid(row=idx // 3, column=idx % 3, padx=1, pady=1)
            tl.bind("<Button-1>", lambda _e, nid=node_id: self._select_node(nid))

        for txt, is_bold in ((line1, False), (line2, True), (line3, False)):
            lb = tk.Label(
                box,
                text=txt,
                bg=bg,
                fg=fg_accent if is_bold else TREE_COLORS["text_primary"],
                font=(self.fonts["small"][0], 8, "bold" if is_bold else "normal"),
                justify="center",
            )
            lb.pack()
            lb.bind("<Button-1>", lambda _e, nid=node_id: self._select_node(nid))

    def _apply_dataset_texts(self) -> None:
        ds = self.dataset
        board_str = format_board_inline(ds.start_state)
        if ds.solvable and ds.solution_depth is not None:
            self.header_title_var.set(f"Pohon Pencarian BFS (FIFO) pada 8-Puzzle 3×3 (Level 0 → Level {ds.solution_depth})")
            self.header_sub_var.set(
                f"Papan Awal {board_str} menuju GOAL 1 2 3 / 4 5 6 / 7 8 0 "
                "(ekspansi: Atas → Bawah → Kiri → Kanan) — menyesuaikan otomatis dengan input Tab 1."
            )
            self.solution_btn_var.set(f"★ Tunjukkan Jalur Solusi ({ds.solution_depth} Langkah)")
            self.btn_solution.configure(state="normal")
        else:
            self.header_title_var.set("Pohon Pencarian BFS (FIFO) pada 8-Puzzle 3×3 (Unsolvable)")
            self.header_sub_var.set(
                f"Papan Awal {board_str} tidak dapat mencapai GOAL 1 2 3 / 4 5 6 / 7 8 0 (inversi ganjil)."
            )
            self.solution_btn_var.set("★ Jalur Solusi Tidak Tersedia")
            self.show_solution_path = False
            self.btn_solution.configure(state="disabled")
        self.validation_var.set(self._validation_summary)

    # ------------------------------------------------------------------
    # Kontrol Interaktif
    # ------------------------------------------------------------------
    def _select_node(self, node_id: str) -> None:
        if node_id in self.nodes:
            self.selected_node_id = node_id
            self._render_detail_panel()
            self._render_tree_canvas()

    def _toggle_play(self) -> None:
        if self.is_playing:
            self._stop_play()
            return
        if self.fifo_step_idx >= len(self.fifo_steps) - 1:
            self.fifo_step_idx = 0
        self.is_playing = True
        self.btn_play.configure(text="⏸ Jeda Urutan FIFO")
        self._schedule_next_play_tick()

    def _stop_play(self) -> None:
        self.is_playing = False
        if self._play_after_id is not None:
            try:
                self.after_cancel(self._play_after_id)
            except tk.TclError:
                pass
            self._play_after_id = None
        self.btn_play.configure(text="▶ Putar Urutan FIFO")

    def _schedule_next_play_tick(self) -> None:
        if not self.is_playing:
            return
        if self.fifo_step_idx < len(self.fifo_steps) - 1:
            self._play_after_id = self.after(1200, self._advance_play_tick)
        else:
            self._stop_play()

    def _advance_play_tick(self) -> None:
        self._play_after_id = None
        if not self.is_playing:
            return
        if self.fifo_step_idx < len(self.fifo_steps) - 1:
            self.fifo_step_idx += 1
            step = self.fifo_steps[self.fifo_step_idx]
            if step.active_id and step.active_id in self.nodes:
                self.selected_node_id = step.active_id
            self._render_all()
            self._schedule_next_play_tick()
        else:
            self._stop_play()

    def _next_fifo_step(self) -> None:
        self._stop_play()
        if self.fifo_step_idx < len(self.fifo_steps) - 1:
            self.fifo_step_idx += 1
        else:
            self.fifo_step_idx = 0
        step = self.fifo_steps[self.fifo_step_idx]
        if step.active_id and step.active_id in self.nodes:
            self.selected_node_id = step.active_id
        self._render_all()

    def _reset_fifo(self) -> None:
        self._stop_play()
        self.fifo_step_idx = 0
        self.selected_node_id = self.dataset.default_selected_id
        self._render_all()

    def _toggle_solution_path(self) -> None:
        if not self.dataset.solvable:
            return
        self.show_solution_path = not self.show_solution_path
        if self.show_solution_path:
            self.btn_solution.configure(bg=TREE_COLORS["green_border"], fg="#FFFFFF")
        else:
            self.btn_solution.configure(bg=TREE_COLORS["green_bg"], fg=TREE_COLORS["green_text"])
        self._render_tree_canvas()

    def _toggle_compact_l2(self) -> None:
        self.compact_level2 = not self.compact_level2
        label = "Level 2: Ringkas Pill" if self.compact_level2 else "Level 2: Grid Penuh"
        self.btn_compact.configure(text=label)
        self._render_tree_canvas()

    def _toggle_visited(self) -> None:
        self.show_visited = not self.show_visited
        if self.show_visited:
            self.btn_visited.configure(
                text="Node Dibuang (Visited): Tampil",
                bg=TREE_COLORS["red_bg"],
                fg=TREE_COLORS["red_text"],
            )
        else:
            self.btn_visited.configure(
                text="Node Dibuang (Visited): Sembunyi",
                bg=TREE_COLORS["bg_card"],
                fg=TREE_COLORS["text_muted"],
            )
        self._render_tree_canvas()

    def _toggle_screenshot_mode(self) -> None:
        self.screenshot_mode = not self.screenshot_mode
        if self.screenshot_mode:
            self.header_frame.grid_remove()
            self.toolbar_frame.grid_remove()
            self.right_container.grid_remove()
            self.footer_frame.grid_remove()
            self.exit_ss_btn.place(relx=0.99, rely=0.01, anchor="ne")
            self.bind_all("<Escape>", self._on_esc_screenshot)
        else:
            self.exit_ss_btn.place_forget()
            self.header_frame.grid()
            self.toolbar_frame.grid()
            self.right_container.grid()
            self.footer_frame.grid()
            self.unbind_all("<Escape>")
        self.after(60, self._fit_to_screen)

    def _on_esc_screenshot(self, _event: tk.Event) -> None:
        if self.screenshot_mode:
            self._toggle_screenshot_mode()

    def _adjust_zoom(self, delta: float) -> None:
        self.zoom = max(0.32, min(1.35, round(self.zoom + delta, 2)))
        self.zoom_var.set(f"{int(self.zoom * 100)}%")
        self._render_tree_canvas()

    def _fit_to_screen(self) -> None:
        self.update_idletasks()
        cw = max(self.tree_canvas.winfo_width(), 420)
        ch = max(self.tree_canvas.winfo_height(), 320)
        zx = (cw - 24) / self.dataset.canvas_w
        zy = (ch - 24) / self.dataset.canvas_h
        self.zoom = max(0.34, min(1.15, round(min(zx, zy), 2)))
        self.zoom_var.set(f"{int(self.zoom * 100)}%")
        self._render_tree_canvas()

    def _on_pan_start(self, event: tk.Event) -> None:
        self.tree_canvas.scan_mark(event.x, event.y)

    def _on_pan_move(self, event: tk.Event) -> None:
        self.tree_canvas.scan_dragto(event.x, event.y, gain=1)

    def _on_ctrl_wheel(self, event: tk.Event) -> None:
        delta = 0.06 if event.delta > 0 else -0.06
        self._adjust_zoom(delta)

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------
    def _px_font(self, logical_px: float, weight: str = "normal") -> Tuple[str, int, str]:
        """Mengembalikan font Tkinter berukuran piksel negatif agar terskala presisi."""
        px = max(6, int(round(logical_px * self.zoom)))
        return (self.fonts["small"][0], -px, weight)

    def _render_all(self) -> None:
        self._render_queue_strip()
        self._render_detail_panel()
        self._render_tree_canvas()

    def _render_queue_strip(self) -> None:
        step = self.fifo_steps[self.fifo_step_idx]
        self.fifo_status_var.set(step.status_text)
        if self.fifo_step_idx == 0:
            self.queue_title_var.set("Isi Antrean FIFO Saat Ini — Awal (belum dimulai)")
        else:
            self.queue_title_var.set(f"Isi Antrean FIFO Saat Ini — Langkah {self.fifo_step_idx}/{len(self.fifo_steps) - 1}")
        self.queue_count_var.set(f"{len(step.queue_ids)} node di antrean")
        self.queue_caption_var.set(step.queue_caption)

        for w in self.queue_pills_frame.winfo_children():
            w.destroy()

        tk.Label(
            self.queue_pills_frame,
            text="← DEPAN",
            bg=TREE_COLORS["green_soft"],
            fg=TREE_COLORS["green_text"],
            font=(self.fonts["small"][0], 8, "bold"),
            padx=7,
            pady=2,
        ).pack(side="left", padx=(0, 6))

        for qid in step.queue_ids:
            is_front = qid == step.queue_ids[0]
            bg_p = TREE_COLORS["blue_soft"] if is_front else TREE_COLORS["bg_subtle"]
            fg_p = TREE_COLORS["blue_text"] if is_front else TREE_COLORS["text_primary"]
            pill = tk.Label(
                self.queue_pills_frame,
                text=qid,
                bg=bg_p,
                fg=fg_p,
                highlightbackground=TREE_COLORS["blue_border"] if is_front else TREE_COLORS["border"],
                highlightthickness=1,
                font=(self.fonts["small"][0], 8, "bold"),
                padx=8,
                pady=2,
                cursor="hand2",
            )
            pill.pack(side="left", padx=(0, 4))
            pill.bind("<Button-1>", lambda _e, nid=qid: self._select_node(nid))

        tk.Label(
            self.queue_pills_frame,
            text="BELAKANG →",
            bg=TREE_COLORS["blue_soft"],
            fg=TREE_COLORS["blue_text"],
            font=(self.fonts["small"][0], 8, "bold"),
            padx=7,
            pady=2,
        ).pack(side="left", padx=(4, 0))

    def _render_detail_panel(self) -> None:
        if self.selected_node_id not in self.nodes:
            self.selected_node_id = self.dataset.default_selected_id
        node = self.nodes[self.selected_node_id]
        h_val, per_tile = compute_manhattan_details(node.board)
        f_val = node.level + h_val

        self.detail_badge_lbl.configure(text=node.badge_text)
        if node.kind in ("optimal", "goal"):
            self.detail_badge_lbl.configure(bg=TREE_COLORS["green_soft"], fg=TREE_COLORS["green_text"])
        elif node.kind == "visited":
            self.detail_badge_lbl.configure(bg=TREE_COLORS["red_soft"], fg=TREE_COLORS["red_text"])
        elif node.kind == "root":
            self.detail_badge_lbl.configure(bg=TREE_COLORS["blue_soft"], fg=TREE_COLORS["blue_text"])
        elif node.kind == "compare":
            self.detail_badge_lbl.configure(bg=TREE_COLORS["amber_bg"], fg=TREE_COLORS["amber_text"])
        else:
            self.detail_badge_lbl.configure(bg=TREE_COLORS["bg_subtle"], fg=TREE_COLORS["text_secondary"])

        for idx, val in enumerate(node.board):
            lbl = self.detail_tile_labels[idx]
            if val == 0:
                lbl.configure(text="0", bg=TREE_COLORS["blue_soft"], fg=TREE_COLORS["blue_text"])
            else:
                lbl.configure(text=str(val), bg="#FFFFFF", fg=TREE_COLORS["text_primary"])

        self.detail_name_var.set(f"{node.title} (Level {node.level})")
        self.detail_board_str_var.set(format_board_inline(node.board))
        self.detail_bfs_id_var.set(f"Nomor Antrean BFS: {node.bfs_label}")

        self.metric_g_var.set(str(node.level))
        self.metric_h_var.set(str(h_val))
        self.metric_f_var.set(str(f_val))

        self.detail_parent_var.set(f"Asal-usul parent: {node.parent_note}")
        self.detail_analysis_var.set(f"Analisis: {node.analysis}")

        parts = [f"ubin {t}:{d}" for t, d in per_tile]
        line1 = " • ".join(parts[:4])
        line2 = " • ".join(parts[4:])
        self.detail_manhattan_var.set(f"Rincian Manhattan h(n) = {h_val}:\n{line1}\n{line2}")

    def _node_card_size(self, node: TreeNodeSpec) -> Tuple[float, float]:
        if self.compact_level2 and node.is_compact_target:
            return (132.0, 62.0)
        if node.kind == "visited":
            return (136.0, 146.0)
        if node.kind == "goal" or node.node_id in ("#5", "#6", "#13"):
            return (142.0, 174.0)
        return (138.0, 156.0)

    def _render_tree_canvas(self) -> None:
        c = self.tree_canvas
        c.delete("all")
        s = self.zoom

        total_w = self.dataset.canvas_w * s
        total_h = self.dataset.canvas_h * s
        c.configure(scrollregion=(0, 0, total_w, total_h))

        step = self.fifo_steps[self.fifo_step_idx]
        expanded_set = set(step.expanded_ids)

        # 1. Garis level horizontal & label LEVEL di margin kiri
        for lbl_txt, ly in self.dataset.level_rows:
            y_px = ly * s
            c.create_line(14 * s, y_px, (self.dataset.canvas_w - 18) * s, y_px, fill="#E2E8F0", width=1)
            badge_w = 88.0 * s
            badge_h = 24.0 * s
            c.create_rectangle(
                14 * s,
                y_px - badge_h / 2,
                14 * s + badge_w,
                y_px + badge_h / 2,
                fill="#FFFFFF",
                outline="#CBD5E1",
            )
            c.create_text(
                14 * s + badge_w / 2,
                y_px,
                text=lbl_txt,
                fill=TREE_COLORS["text_muted"],
                font=self._px_font(10.5, "bold"),
            )

        # Kotak pengelompokan
        for x0, y0, x1, y1, title, bg, bd, fg in self.dataset.group_boxes:
            self._draw_group_box(x0, y0, x1, y1, title, bg, bd, fg, s)

        # 2. Kurva Bezier penghubung
        for p_id, ch_id in self.edges:
            parent = self.nodes[p_id]
            child = self.nodes[ch_id]
            if not self.show_visited and child.kind == "visited":
                continue

            pw, ph = self._node_card_size(parent)
            cw, ch = self._node_card_size(child)
            is_opt_edge = (p_id, ch_id) in self.dataset.optimal_edge_set

            if parent.row_y == child.row_y:
                x0 = (parent.col_x + pw / 2) * s
                y0 = parent.row_y * s
                x1 = (child.col_x - cw / 2) * s
                y1 = child.row_y * s
                mid_x = (x0 + x1) / 2
                pts = _cubic_bezier_points(x0, y0, mid_x, y0, mid_x, y1, x1, y1)
            else:
                x0 = parent.col_x * s
                y0 = (parent.row_y + ph / 2) * s
                x1 = child.col_x * s
                y1 = (child.row_y - ch / 2) * s
                mid_y = (y0 + y1) / 2
                pts = _cubic_bezier_points(x0, y0, x0, mid_y, x1, mid_y, x1, y1)

            dash = None
            if child.kind == "visited":
                color = "#FCA5A5"
                width = max(1, int(1.5 * s))
                dash = (4, 3)
            elif is_opt_edge and self.show_solution_path:
                color = TREE_COLORS["green_border"]
                width = max(2, int(3.2 * s))
            elif is_opt_edge:
                color = TREE_COLORS["green_border"]
                width = max(1.5, int(2.2 * s))
            else:
                color = "#94A3B8"
                width = max(1, int(1.4 * s))

            if self.show_solution_path and not is_opt_edge:
                color = "#E2E8F0"
                width = 1

            c.create_line(*pts, fill=color, width=width, dash=dash, smooth=True)

        # 3. Kartu Node
        for node_id, node in self.nodes.items():
            if not self.show_visited and node.kind == "visited":
                continue
            self._draw_node_card(node, s, step.active_id == node_id, node_id in expanded_set)

    def _draw_group_box(
        self, x0: float, y0: float, x1: float, y1: float, title: str, bg: str, bd: str, fg: str, s: float
    ) -> None:
        c = self.tree_canvas
        c.create_rectangle(x0 * s, y0 * s, x1 * s, y1 * s, fill=bg, outline=bd, width=max(1, int(1.3 * s)))
        max_w = (x1 - x0 - 16) * s
        pill_w = min(max_w, max(120.0 * s, len(title) * 6.4 * s))
        cx = ((x0 + x1) / 2) * s
        c.create_rectangle(
            cx - pill_w / 2,
            (y0 - 12) * s,
            cx + pill_w / 2,
            (y0 + 12) * s,
            fill="#FFFFFF",
            outline=bd,
        )
        c.create_text(
            cx,
            y0 * s,
            text=title,
            fill=fg,
            font=self._px_font(10.5, "bold"),
        )

    def _draw_node_card(self, node: TreeNodeSpec, s: float, is_fifo_active: bool, is_fifo_expanded: bool) -> None:
        c = self.tree_canvas
        w, h = self._node_card_size(node)
        x0 = (node.col_x - w / 2) * s
        y0 = (node.row_y - h / 2) * s
        x1 = (node.col_x + w / 2) * s
        y1 = (node.row_y + h / 2) * s
        cx = node.col_x * s

        is_selected = node.node_id == self.selected_node_id
        is_opt = node.node_id in self.dataset.optimal_path_ids
        dimmed = self.show_solution_path and not is_opt

        if dimmed:
            bg, bd, fg_title = "#F8FAFC", "#E2E8F0", "#94A3B8"
        elif is_fifo_active:
            bg, bd, fg_title = TREE_COLORS["active_fifo_bg"], TREE_COLORS["active_fifo_border"], TREE_COLORS["text_primary"]
        elif node.kind == "root":
            bg, bd, fg_title = TREE_COLORS["blue_bg"], TREE_COLORS["blue_border"], TREE_COLORS["blue_text"]
        elif node.kind == "goal":
            bg, bd, fg_title = TREE_COLORS["goal_bg"], TREE_COLORS["goal_border"], TREE_COLORS["green_text"]
        elif node.kind == "optimal":
            bg, bd, fg_title = TREE_COLORS["green_bg"], TREE_COLORS["green_border"], TREE_COLORS["green_text"]
        elif node.kind == "visited":
            bg, bd, fg_title = TREE_COLORS["red_bg"], TREE_COLORS["red_border"], TREE_COLORS["red_text"]
        elif node.kind == "compare":
            bg, bd, fg_title = TREE_COLORS["amber_bg"], TREE_COLORS["amber_border"], TREE_COLORS["amber_text"]
        else:
            bg, bd, fg_title = "#FFFFFF", TREE_COLORS["gray_border"], TREE_COLORS["text_primary"]

        border_w = max(2, int(2.6 * s)) if (is_selected or (self.show_solution_path and is_opt)) else max(1, int(1.3 * s))
        if is_selected:
            bd = TREE_COLORS["select_ring"]
        dash = (4, 3) if node.kind == "visited" else None

        tag = f"node_{node.node_id}"
        c.create_rectangle(x0, y0, x1, y1, fill=bg, outline=bd, width=border_w, dash=dash, tags=(tag,))

        if self.compact_level2 and node.is_compact_target:
            h_val, _ = compute_manhattan_details(node.board)
            c.create_text(cx, y0 + 21 * s, text=node.title, fill=fg_title, font=self._px_font(12.0, "bold"), tags=(tag,))
            c.create_text(
                cx,
                y0 + 42 * s,
                text=f"g={node.level} h={h_val} f={node.level + h_val}",
                fill=TREE_COLORS["text_muted"],
                font=self._px_font(10.5, "normal"),
                tags=(tag,),
            )
            c.tag_bind(tag, "<Button-1>", lambda _e, nid=node.node_id: self._select_node(nid))
            return

        c.create_text(cx, y0 + 16 * s, text=node.title, fill=fg_title, font=self._px_font(12.0, "bold"), tags=(tag,))

        cell = 23.0 * s
        gap = 3.0 * s
        grid_w = 3 * cell + 2 * gap
        gx0 = cx - grid_w / 2
        gy0 = y0 + 29 * s

        for idx, val in enumerate(node.board):
            r, col = idx // 3, idx % 3
            tx0 = gx0 + col * (cell + gap)
            ty0 = gy0 + r * (cell + gap)
            tx1 = tx0 + cell
            ty1 = ty0 + cell

            if dimmed:
                t_bg, t_bd, t_fg = "#F1F5F9", "#E2E8F0", "#94A3B8"
            elif val == 0:
                t_bg, t_bd, t_fg = TREE_COLORS["blue_soft"], TREE_COLORS["blue_border"], TREE_COLORS["blue_text"]
            else:
                t_bg, t_bd, t_fg = "#FFFFFF", "#CBD5E1", TREE_COLORS["text_primary"]

            c.create_rectangle(tx0, ty0, tx1, ty1, fill=t_bg, outline=t_bd, width=1, tags=(tag,))
            c.create_text(
                (tx0 + tx1) / 2,
                (ty0 + ty1) / 2,
                text=str(val),
                fill=t_fg,
                font=self._px_font(12.0, "bold"),
                tags=(tag,),
            )

        info_y = gy0 + grid_w + 13 * s
        c.create_text(
            cx,
            info_y,
            text=node.move_desc,
            fill=TREE_COLORS["text_secondary"] if not dimmed else "#CBD5E1",
            font=self._px_font(10.0, "normal"),
            tags=(tag,),
        )

        if node.kind != "visited":
            h_val, _ = compute_manhattan_details(node.board)
            c.create_text(
                cx,
                info_y + 15 * s,
                text=f"g={node.level}  h={h_val}  f={node.level + h_val}",
                fill=TREE_COLORS["text_muted"] if not dimmed else "#CBD5E1",
                font=self._px_font(10.0, "bold"),
                tags=(tag,),
            )

        if node.kind == "goal" or node.node_id in ("#5", "#6", "#13"):
            badge_y = y1 - 13 * s
            if node.kind == "goal":
                b_txt, b_bg, b_fg = f"★ GOAL (L{node.level})", TREE_COLORS["goal_border"], "#FFFFFF"
            elif node.node_id == "#6":
                b_txt, b_bg, b_fg = "★ Jalur Optimal", TREE_COLORS["green_border"], "#FFFFFF"
            elif node.node_id == "#5":
                b_txt, b_bg, b_fg = "≥12 langkah", TREE_COLORS["amber_border"], "#FFFFFF"
            else:
                b_txt, b_bg, b_fg = "≥14 langkah", TREE_COLORS["amber_border"], "#FFFFFF"
            c.create_rectangle(x0 + 10 * s, badge_y - 9 * s, x1 - 10 * s, badge_y + 9 * s, fill=b_bg, outline="", tags=(tag,))
            c.create_text(cx, badge_y, text=b_txt, fill=b_fg, font=self._px_font(9.5, "bold"), tags=(tag,))

        if self.fifo_step_idx > 0 and is_fifo_expanded and not dimmed:
            c.create_oval(
                x1 - 11 * s, y0 + 5 * s, x1 - 4 * s, y0 + 12 * s,
                fill=TREE_COLORS["green_border"], outline="", tags=(tag,),
            )

        c.tag_bind(tag, "<Button-1>", lambda _e, nid=node.node_id: self._select_node(nid))

    def cleanup(self) -> None:
        """Membatalkan timer animasi sebelum tab/aplikasi ditutup."""
        self._stop_play()
        try:
            self.unbind_all("<Escape>")
        except tk.TclError:
            pass
