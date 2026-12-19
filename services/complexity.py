"""Perhitungan kompleksitas teoritis BFS untuk 8-Puzzle dan N-Puzzle umum.

Modul ini murni matematis tanpa ketergantungan GUI maupun paket eksternal:
- Menghitung Big-O (batas atas / worst-case), Big-Omega (batas bawah / best-case),
  Big-Theta (batas ketat), Time Complexity, dan Space Complexity.
- Mendukung input fleksibel:
  1. Dari papan 8-Puzzle aktual (memakai metrik BFS nyata + estimasi Manhattan).
  2. Dari parameter teoritis bebas (dimensi papan n x n, branching factor b,
     kedalaman d, byte per state, serta batas anggaran memori).
- Seluruh rumus disesuaikan dengan implementasi nyata di algorithms/bfs.py
  (goal test saat dequeue, antrean FIFOQueue O(1), records dict O(1) rata-rata,
  dan pra-pemeriksaan inversi O(k^2)).
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from domain.puzzle import (
    count_inversions,
    generate_neighbors,
    is_solvable,
    manhattan_distance,
)
from domain.search_models import SearchResult, SearchStatus


def factorial_manual(n: int) -> int:
    """Menghitung n! secara iteratif tanpa library math."""
    if n < 0:
        raise ValueError("Faktorial hanya terdefinisi untuk n >= 0.")
    result = 1
    for i in range(2, n + 1):
        result *= i
    return result


def geometric_sum_exact(b: float, d: int) -> float:
    """Menghitung deret geometri sum_{i=0}^{d} b^i secara aman terhadap overflow."""
    if d < 0:
        return 0.0
    if abs(b - 1.0) < 1e-12:
        return float(d + 1)
    try:
        return (pow(b, d + 1) - 1.0) / (b - 1.0)
    except OverflowError:
        return float("inf")


def safe_power(b: float, exp: int) -> float:
    """Menghitung b^exp dengan penanganan OverflowError."""
    if exp < 0:
        return 0.0
    try:
        return float(pow(b, exp))
    except OverflowError:
        return float("inf")


def format_big_number(value: float, decimals: int = 2) -> str:
    """Memformat angka kecil maupun sangat besar agar mudah dibaca manusia."""
    if value != value:
        return "NA"
    if value == float("inf"):
        return "∞ (melampaui batas float)"
    if value == 0.0:
        return "0"
    if value < 1_000_000_000:
        if abs(value - round(value)) < 1e-9:
            return f"{int(round(value)):,}"
        return f"{value:,.{decimals}f}"
    # Notasi ilmiah rapi untuk angka sangat besar (misalnya 15-Puzzle / d besar)
    if value < 1e15:
        return f"{value:,.0f}"
    return f"{value:.3e}"


def format_bytes_human(num_bytes: float) -> str:
    """Mengubah jumlah byte menjadi satuan B / KiB / MiB / GiB / TiB / PiB."""
    if num_bytes != num_bytes:
        return "NA"
    if num_bytes == float("inf"):
        return "∞ (melampaui batas float)"
    units = ("B", "KiB", "MiB", "GiB", "TiB", "PiB", "EiB")
    val = float(num_bytes)
    for unit in units:
        if val < 1024.0 or unit == units[-1]:
            if unit == "B":
                return f"{val:,.0f} B"
            return f"{val:,.3f} {unit}" if val < 100 else f"{format_big_number(val, 2)} {unit}"
        val /= 1024.0
    return f"{num_bytes:.3e} B"


def average_branching_factor(board_dim: int) -> float:
    """Menghitung branching factor rata-rata ruang keadaan N-Puzzle (dim x dim).

    Komposisi posisi kotak kosong (0) pada papan n x n:
    - Sudut (4 petak)         : derajat 2
    - Tepi bukan sudut 4(n-2) : derajat 3
    - Tengah (n-2)^2          : derajat 4
    Total derajat / n^2 = (4n^2 - 4n) / n^2 = 4 - 4/n.
    """
    if board_dim < 2:
        raise ValueError("Dimensi papan minimal 2 (2x2).")
    return 4.0 - (4.0 / float(board_dim))


def puzzle_graph_stats(board_dim: int) -> Dict[str, float]:
    """Menghitung statistik eksak graf ruang keadaan untuk papan dim x dim."""
    if board_dim < 2:
        raise ValueError("Dimensi papan minimal 2 (2x2).")
    tile_count = board_dim * board_dim
    # Untuk n <= 4 faktorial masih cepat dan presisi; untuk n > 4 gunakan float.
    if tile_count <= 25:
        total_perm_int = factorial_manual(tile_count)
        total_perm = float(total_perm_int)
        reachable_v = float(total_perm_int // 2)
    else:
        acc = 1.0
        for i in range(2, tile_count + 1):
            try:
                acc *= float(i)
            except OverflowError:
                acc = float("inf")
                break
        total_perm = acc
        reachable_v = acc / 2.0 if acc != float("inf") else float("inf")

    avg_b = average_branching_factor(board_dim)
    if reachable_v != float("inf"):
        directed_edges = reachable_v * avg_b
        undirected_edges = directed_edges / 2.0
        v_plus_e = reachable_v + undirected_edges
        v_plus_2e = reachable_v + directed_edges
    else:
        directed_edges = float("inf")
        undirected_edges = float("inf")
        v_plus_e = float("inf")
        v_plus_2e = float("inf")

    return {
        "board_dim": float(board_dim),
        "tile_count": float(tile_count),
        "numbered_tiles": float(tile_count - 1),
        "total_permutations": total_perm,
        "reachable_v": reachable_v,
        "undirected_edges_e": undirected_edges,
        "directed_edges_2e": directed_edges,
        "avg_branching_factor": avg_b,
        "v_plus_e": v_plus_e,
        "v_plus_2e": v_plus_2e,
        "max_possible_b": 4.0,
        "min_possible_b": 2.0,
    }


class ComponentComplexityRow:
    """Satu baris tabel rincian kompleksitas per komponen implementasi."""

    __slots__ = ("component", "operation", "big_o", "big_omega", "big_theta", "space", "note")

    def __init__(
        self,
        component: str,
        operation: str,
        big_o: str,
        big_omega: str,
        big_theta: str,
        space: str,
        note: str,
    ) -> None:
        self.component = component
        self.operation = operation
        self.big_o = big_o
        self.big_omega = big_omega
        self.big_theta = big_theta
        self.space = space
        self.note = note


class TheoreticalComplexityReport:
    """Hasil lengkap perhitungan kompleksitas teoritis BFS sesuai input pengguna."""

    __slots__ = (
        "mode_label",
        "board_dim",
        "tile_count",
        "branching_factor",
        "depth",
        "bytes_per_state",
        "memory_budget_mib",
        "graph_stats",
        # Kuantitas pohon/kedalaman
        "nodes_at_depth_bd",
        "nodes_up_to_d_sum",
        "nodes_up_to_d_plus_1_sum",
        "time_ops_depth_est",
        "space_states_depth_est",
        "space_bytes_depth_est",
        "space_bytes_graph_v_est",
        "within_budget_depth",
        "within_budget_graph",
        # Notasi asimtotik
        "big_o_time",
        "big_o_space",
        "big_omega_time",
        "big_omega_space",
        "big_theta_time",
        "big_theta_space",
        # Pra-pemeriksaan
        "validation_ops_k",
        "inversion_pairs_max",
        # Informasi papan aktual (opsional)
        "start_state",
        "start_inversions",
        "start_solvable",
        "start_manhattan",
        "start_branching",
        "actual_result",
        # Tabel per komponen
        "component_rows",
        "explanation_text",
    )

    def __init__(self, **kwargs: object) -> None:
        for slot in self.__slots__:
            setattr(self, slot, kwargs[slot])


def build_component_breakdown(board_dim: int) -> Tuple[ComponentComplexityRow, ...]:
    """Menyusun tabel kompleksitas per komponen kode nyata pada proyek ini."""
    k = board_dim * board_dim
    tiles = k - 1
    inv_pairs = (tiles * (tiles - 1)) // 2
    return (
        ComponentComplexityRow(
            component="domain/puzzle.py",
            operation="validate_state(state)",
            big_o=f"O(k) = O({k})",
            big_omega=f"Ω(1)",
            big_theta="O(k) / konstan untuk n tetap",
            space=f"O(k) = O({k})",
            note="Berhenti lebih awal bila tipe/batas salah; kasus valid memeriksa semua k petak.",
        ),
        ComponentComplexityRow(
            component="domain/puzzle.py",
            operation="count_inversions(state)",
            big_o=f"O(k²) ≈ {inv_pairs} pasang",
            big_omega=f"Ω(k²)",
            big_theta=f"Θ(k²) = {inv_pairs} banding",
            space=f"O(k) = O({k})",
            note="Dua loop bersarang untuk (k-1) ubin bernomor tanpa angka 0.",
        ),
        ComponentComplexityRow(
            component="domain/fifo_queue.py",
            operation="FIFOQueue.append / popleft",
            big_o="O(1)",
            big_omega="Ω(1)",
            big_theta="Θ(1)",
            space="O(1) / node",
            note="Antrean berantai satu arah (head/tail pointer) buatan sendiri.",
        ),
        ComponentComplexityRow(
            component="algorithms/bfs.py",
            operation="records dict (lookup/insert)",
            big_o="O(1) rata-rata*",
            big_omega="Ω(1)",
            big_theta="Θ(1) rata-rata*",
            space="O(V)",
            note="*Worst-case hash collision ekstrem O(V), secara praktis Θ(1) amortized.",
        ),
        ComponentComplexityRow(
            component="domain/puzzle.py",
            operation="generate_neighbors(state)",
            big_o="O(k)",
            big_omega="Ω(k)",
            big_theta="Θ(k)",
            space="O(k)",
            note="Menghasilkan 2 (sudut), 3 (tepi), atau 4 (tengah) tetangga legal.",
        ),
        ComponentComplexityRow(
            component="algorithms/bfs.py",
            operation="_reconstruct_solution",
            big_o="O(d)",
            big_omega="Ω(1)",
            big_theta="Θ(d)",
            space="O(d)",
            note="Telusuri pointer parent dari Goal ke Start lalu reverse (d langkah).",
        ),
        ComponentComplexityRow(
            component="algorithms/bfs.py",
            operation="TOTAL BFS (solve_core)",
            big_o="O(V + E) / O(b^(d+1))",
            big_omega="Ω(1)",
            big_theta="Θ(V + E) graf / Θ(b^(d+1))",
            space="O(V) / O(b^d)",
            note="Goal test dilakukan saat dequeue; O(V) mencakup records + frontier.",
        ),
    )


def compute_theoretical_complexity(
    *,
    board_dim: int = 3,
    branching_factor: Optional[float] = None,
    depth: int = 2,
    bytes_per_state: int = 222,
    memory_budget_mib: float = 256.0,
    start_state: Optional[Tuple[int, ...]] = None,
    goal_state: Optional[Tuple[int, ...]] = None,
    actual_result: Optional[SearchResult] = None,
    mode_label: str = "Parameter Teoritis",
) -> TheoreticalComplexityReport:
    """Menghitung laporan kompleksitas teoritis lengkap secara fleksibel."""
    if board_dim < 2 or board_dim > 10:
        raise ValueError("Dimensi papan harus bilangan bulat antara 2 sampai 10.")
    if depth < 0 or depth > 1000:
        raise ValueError("Kedalaman (d) harus bilangan bulat antara 0 sampai 1000.")
    if bytes_per_state < 1:
        raise ValueError("Estimasi byte per state harus minimal 1 byte.")
    if memory_budget_mib <= 0:
        raise ValueError("Anggaran evaluasi memori (MiB) harus lebih besar dari 0.")

    stats = puzzle_graph_stats(board_dim)
    b = stats["avg_branching_factor"] if branching_factor is None else float(branching_factor)
    if b < 1.0 or b > 100.0:
        raise ValueError("Branching factor (b) harus bernilai antara 1.0 sampai 100.0.")

    k = int(stats["tile_count"])
    tiles = int(stats["numbered_tiles"])
    inv_pairs = (tiles * (tiles - 1)) // 2

    # Hitung statistik pohon BFS berdasarkan b dan d input
    nodes_at_d = safe_power(b, depth)
    sum_0_to_d = geometric_sum_exact(b, depth)
    sum_0_to_d1 = geometric_sum_exact(b, depth + 1)

    # Estimasi ruang: untuk graf terbatas, simpul unik tidak melebihi V_reachable
    raw_space_states = sum_0_to_d
    reachable_v = stats["reachable_v"]
    space_states_est = min(raw_space_states, reachable_v) if reachable_v != float("inf") else raw_space_states
    time_ops_est = sum_0_to_d if abs(b - 1.0) < 1e-12 else sum_0_to_d

    bytes_depth = space_states_est * float(bytes_per_state)
    bytes_graph = (
        reachable_v * float(bytes_per_state)
        if reachable_v != float("inf")
        else float("inf")
    )
    budget_bytes = memory_budget_mib * 1_048_576.0
    within_depth = bytes_depth <= budget_bytes
    within_graph = bytes_graph <= budget_bytes

    # Info papan aktual jika tersedia
    inv_val: Optional[int] = None
    solvable_val: Optional[bool] = None
    manhattan_val: Optional[int] = None
    start_b_val: Optional[int] = None
    if start_state is not None and goal_state is not None and len(start_state) == k:
        inv_val = count_inversions(start_state)
        solvable_val = is_solvable(start_state, goal_state)
        if board_dim == 3:
            manhattan_val = manhattan_distance(start_state, goal_state)
            start_b_val = len(generate_neighbors(start_state))

    # Notasi asimtotik lengkap
    if actual_result is not None and not actual_result.bfs_executed:
        if actual_result.status == SearchStatus.INVALID_INPUT:
            big_o_time = "O(k) (pra-validasi saja)"
            big_o_space = "O(k)"
            big_omega_time = "Ω(1) (berhenti dini saat token salah)"
            big_omega_space = "Ω(1)"
            big_theta_time = "NA (BFS tidak dijalankan)"
            big_theta_space = "NA (BFS tidak dijalankan)"
        else:
            big_o_time = f"O(k²) = {inv_pairs} pasang inversi (BFS tidak dijalankan)"
            big_o_space = "O(k)"
            big_omega_time = f"Ω(k²) = {inv_pairs} pasang inversi"
            big_omega_space = "Ω(k)"
            big_theta_time = f"Θ(k²) = {inv_pairs} pasang (deteksi unsolvable)"
            big_theta_space = "Θ(k)"
    else:
        big_o_time = "O(V + E)  |  O(b^(d+1)) [goal test saat dequeue]"
        big_o_space = "O(V)  |  O(b^d) [records + frontier]"
        big_omega_time = "Ω(1) [kasus terbaik: start == goal, d = 0]"
        big_omega_space = "Ω(1) [1 state di records & frontier]"
        if depth == 0 and start_state is not None and start_state == goal_state:
            big_theta_time = "Θ(1) [d = 0, langsung goal saat dequeue pertama]"
            big_theta_space = "Θ(1) [discovered = 1, max_frontier = 1]"
        elif abs(b - 1.0) < 1e-12:
            big_theta_time = f"Θ(d + 1) = {depth + 1} simpul"
            big_theta_space = f"Θ(d + 1) = {depth + 1} simpul"
        else:
            big_theta_time = (
                f"Θ(V + E) [graf penuh]  |  "
                f"Θ((b^(d+1) - 1)/(b - 1)) ≈ {format_big_number(sum_0_to_d)}"
            )
            big_theta_space = (
                f"Θ(V) [graf penuh]  |  "
                f"Θ(b^d) ≈ {format_big_number(nodes_at_d)}"
            )

    explanation_lines: List[str] = [
        f"RINGKASAN ANALISIS KOMPLEKSITAS TEORITIS ({mode_label})",
        "=" * 68,
        f"• Dimensi Papan      : {board_dim}×{board_dim} ({k} petak, {tiles} ubin bernomor + 1 ruang kosong)",
        f"• Permutasi Total    : {k}! = {format_big_number(stats['total_permutations'])}",
        f"• Ruang Terjangkau V : {k}!/2 = {format_big_number(reachable_v)}",
        f"• Sisi Graf (E)      : {format_big_number(stats['undirected_edges_e'])} (tak berarah) | "
        f"{format_big_number(stats['directed_edges_2e'])} (evaluasi berarah 2E)",
        f"• Branching Factor   : b = {b:.4f} (rata-rata teoritis {board_dim}×{board_dim}: "
        f"4 - 4/{board_dim} = {stats['avg_branching_factor']:.4f})",
        f"• Kedalaman (d)      : {depth}",
        "",
        "1. PENURUNAN NOTASI ASIMTOTIK",
        f"   • Big-O   (Worst-Case) Waktu : {big_o_time}",
        f"   • Big-O   (Worst-Case) Ruang : {big_o_space}",
        f"   • Big-Ω   (Best-Case)  Waktu : {big_omega_time}",
        f"   • Big-Ω   (Best-Case)  Ruang : {big_omega_space}",
        f"   • Big-Θ   (Tight Bound) Waktu: {big_theta_time}",
        f"   • Big-Θ   (Tight Bound) Ruang: {big_theta_space}",
        "",
        "2. PERHITUNGAN NUMERIK (SESUAI INPUT SAAT INI)",
        f"   • Deret Geometri S(b, d) = Σ b^i (i=0..{depth}) : {format_big_number(sum_0_to_d)} simpul",
        f"   • Simpul Level d  (b^{depth})                  : {format_big_number(nodes_at_d)} simpul",
        f"   • Deret s.d. d+1  (goal test dequeue)      : {format_big_number(sum_0_to_d1)} simpul",
        f"   • Graf Penuh V + E                         : {format_big_number(stats['v_plus_e'])}",
        f"   • Graf Penuh V + 2E (termasuk duplikat)    : {format_big_number(stats['v_plus_2e'])}",
        "",
        "3. ESTIMASI KOMPLEKSITAS RUANG (MEMORI PYTHON)",
        f"   • Asumsi ukuran per state                  : {bytes_per_state:,} B/state",
        f"   • Estimasi ruang kedalaman d (terbatas V)  : {format_bytes_human(bytes_depth)} "
        f"({'≤' if within_depth else '>'} anggaran {memory_budget_mib:g} MiB)",
        f"   • Estimasi ruang graf penuh V × c_node     : {format_bytes_human(bytes_graph)} "
        f"({'≤' if within_graph else '>'} anggaran {memory_budget_mib:g} MiB)",
        "",
        "4. CATATAN IMPLEMENTASI NYATA PROYEK",
        f"   • Pra-validasi input (k={k})               : O(k) waktu, O(k) ruang",
        f"   • Hitung inversi ({tiles} ubin)            : Θ(k²) = {inv_pairs} perbandingan pasangan",
        "   • Antrean FIFOQueue (linked-list)          : Θ(1) append & popleft",
        "   • Kamus records (deteksi duplikat)         : Θ(1) rata-rata, O(V) ruang",
        "   • Goal test saat dequeue                   : Menjamin solusi optimal (biaya tepi seragam 1)",
    ]

    if actual_result is not None and actual_result.bfs_executed:
        m = actual_result.metrics
        ratio_disc = (m.discovered / sum_0_to_d) if sum_0_to_d not in (0.0, float("inf")) else 0.0
        ratio_front = (m.max_frontier / nodes_at_d) if nodes_at_d not in (0.0, float("inf")) else 0.0
        explanation_lines.extend(
            [
                "",
                "5. PERBANDINGAN AKTUAL BFS vs ESTIMASI TEORITIS",
                f"   • Status BFS          : {actual_result.status.value}",
                f"   • discovered (aktual) : {m.discovered:,}  vs  S(b,d) teoritis: {format_big_number(sum_0_to_d)} "
                f"(rasio {ratio_disc:.3f}×)",
                f"   • max_frontier        : {m.max_frontier:,}  vs  b^d teoritis   : {format_big_number(nodes_at_d)} "
                f"(rasio {ratio_front:.3f}×)",
                f"   • checked / expanded  : {m.checked:,} / {m.expanded:,}",
                f"   • generated (cabang)  : {m.generated:,}",
                f"   • Waktu inti BFS      : "
                + (f"{m.elapsed_ms:.4f} ms ({m.elapsed_ns:,} ns)" if m.elapsed_ms is not None and m.elapsed_ns is not None else "NA"),
                "",
                "   Mengapa aktual lebih kecil dari pohon murni b^d?",
                "   Karena deteksi state duplikat (records) memangkas siklus & transposisi",
                "   sehingga BFS menelusuri GRAF (terbatas V = 181.440), bukan pohon tak hingga.",
            ]
        )

    return TheoreticalComplexityReport(
        mode_label=mode_label,
        board_dim=board_dim,
        tile_count=k,
        branching_factor=b,
        depth=depth,
        bytes_per_state=bytes_per_state,
        memory_budget_mib=memory_budget_mib,
        graph_stats=stats,
        nodes_at_depth_bd=nodes_at_d,
        nodes_up_to_d_sum=sum_0_to_d,
        nodes_up_to_d_plus_1_sum=sum_0_to_d1,
        time_ops_depth_est=time_ops_est,
        space_states_depth_est=space_states_est,
        space_bytes_depth_est=bytes_depth,
        space_bytes_graph_v_est=bytes_graph,
        within_budget_depth=within_depth,
        within_budget_graph=within_graph,
        big_o_time=big_o_time,
        big_o_space=big_o_space,
        big_omega_time=big_omega_time,
        big_omega_space=big_omega_space,
        big_theta_time=big_theta_time,
        big_theta_space=big_theta_space,
        validation_ops_k=k,
        inversion_pairs_max=inv_pairs,
        start_state=start_state,
        start_inversions=inv_val,
        start_solvable=solvable_val,
        start_manhattan=manhattan_val,
        start_branching=start_b_val,
        actual_result=actual_result,
        component_rows=build_component_breakdown(board_dim),
        explanation_text="\n".join(explanation_lines),
    )
