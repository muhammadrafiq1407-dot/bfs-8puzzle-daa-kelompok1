"""Implementasi tunggal Breadth-First Search (BFS) untuk 8-Puzzle 3x3.

Modul ini murni berisi logika algoritma BFS yang dirancang dan dibangun sendiri:
- Memakai struktur data antrean berantai buatan sendiri (domain.fifo_queue.FIFOQueue),
  bukan library struktur data atau solver siap pakai.
- Tanpa print terminal, dialog GUI, ataupun penulisan CSV di dalam loop inti.
- Satu implementasi ini digunakan bersama oleh CLI, GUI, simulasi, dan pengukuran formal.
"""

from __future__ import annotations

import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from domain.fifo_queue import FIFOQueue
from domain.puzzle import (
    GOAL_STATE,
    count_inversions,
    generate_neighbors,
    is_solvable,
    validate_state,
)
from domain.search_models import (
    BFSStepEvent,
    ConfigurationError,
    NeighborCandidateEvent,
    SearchLimits,
    SearchMetrics,
    SearchRecord,
    SearchResult,
    SearchStatus,
)

ClockNsFn = Callable[[], int]
CancelCheckFn = Callable[[], bool]
StepObserverFn = Callable[[BFSStepEvent], None]


class BreadthFirstSearchSolver:
    """Solver BFS tanpa state tersisa antar-pencarian.

    Setiap pemanggilan membuat antrean FIFO buatan sendiri (FIFOQueue berantai
    head-tail O(1)), kamus records/markList, dan seluruh penghitung metrik baru
    sehingga objek solver aman dipakai berulang kali tanpa kebocoran state.
    """

    def __init__(self, goal_state: Tuple[int, ...] = GOAL_STATE) -> None:
        validation = validate_state(goal_state)
        if not validation.is_valid or validation.state is None:
            raise ConfigurationError(
                f"Konfigurasi goal_state tidak valid: {validation.error_message}"
            )
        self.goal_state: Tuple[int, ...] = validation.state

    # =================================================================
    # TAHAP 1: VALIDASI PRA-PENCARIAN (INPUT & INVERSI SEBELUM BFS)
    # =================================================================
    def solve(
        self,
        raw_start_state: Any,
        limits: Optional[SearchLimits] = None,
        *,
        clock_ns: ClockNsFn = time.perf_counter_ns,
        should_cancel: Optional[CancelCheckFn] = None,
        observer: Optional[StepObserverFn] = None,
        frontier_preview_limit: int = 8,
        case_id: str = "MANUAL",
        measurement_mode: str = "demo",
        record_elapsed: bool = True,
    ) -> SearchResult:
        """Memvalidasi input dan solvability lalu menjalankan inti BFS.

        Validasi input dan pemeriksaan inversi dilakukan SEBELUM pengukuran waktu
        inti BFS. Jika input tidak valid atau inversi ganjil, BFS tidak dijalankan,
        semua penghitung bernilai 0, dan elapsed_ns bernilai None (NA).
        """
        active_limits = self._resolve_limits(limits)

        validation = validate_state(raw_start_state)
        if not validation.is_valid or validation.state is None:
            return SearchResult(
                status=SearchStatus.INVALID_INPUT,
                status_reason=validation.error_message or "Input state tidak valid.",
                start_state=None,
                goal_state=self.goal_state,
                path=(),
                moves=(),
                metrics=SearchMetrics(
                    discovered=0,
                    checked=0,
                    expanded=0,
                    generated=0,
                    max_frontier=0,
                    solution_length=None,
                    elapsed_ns=None,
                    peak_bytes=None,
                ),
                limits=active_limits,
                bfs_executed=False,
                measurement_mode=measurement_mode,
                case_id=case_id,
            )

        start_state = validation.state
        if not is_solvable(start_state, self.goal_state):
            inversions = count_inversions(start_state)
            goal_inversions = count_inversions(self.goal_state)
            return SearchResult(
                status=SearchStatus.UNSOLVABLE,
                status_reason=(
                    f"Puzzle tidak dapat diselesaikan berdasarkan pemeriksaan inversi sebelum BFS: "
                    f"jumlah inversi state awal = {inversions} (ganjil), sedangkan inversi goal = "
                    f"{goal_inversions} (genap). BFS tidak dijalankan."
                ),
                start_state=start_state,
                goal_state=self.goal_state,
                path=(),
                moves=(),
                metrics=SearchMetrics(
                    discovered=0,
                    checked=0,
                    expanded=0,
                    generated=0,
                    max_frontier=0,
                    solution_length=None,
                    elapsed_ns=None,
                    peak_bytes=None,
                ),
                limits=active_limits,
                bfs_executed=False,
                measurement_mode=measurement_mode,
                case_id=case_id,
            )

        return self.solve_core(
            start_state=start_state,
            limits=active_limits,
            clock_ns=clock_ns,
            should_cancel=should_cancel,
            observer=observer,
            frontier_preview_limit=frontier_preview_limit,
            case_id=case_id,
            measurement_mode=measurement_mode,
            record_elapsed=record_elapsed,
        )

    # =================================================================
    # TAHAP 2: LOOP INTI BREADTH-FIRST SEARCH (FIFO & RECORDS/MARKLIST)
    # =================================================================
    def solve_core(
        self,
        start_state: Tuple[int, ...],
        limits: Optional[SearchLimits] = None,
        *,
        clock_ns: ClockNsFn = time.perf_counter_ns,
        should_cancel: Optional[CancelCheckFn] = None,
        observer: Optional[StepObserverFn] = None,
        frontier_preview_limit: int = 8,
        case_id: str = "MANUAL",
        measurement_mode: str = "demo",
        record_elapsed: bool = True,
    ) -> SearchResult:
        """Menjalankan loop inti BFS untuk state yang sudah tervalidasi.

        Pengukuran waktu inti dimulai tepat sebelum inisialisasi frontier dan
        records, lalu berakhir setelah pencarian, rekonstruksi solusi, dan
        persiapan objek hasil selesai (tepat sebelum return).
        """
        active_limits = self._resolve_limits(limits)
        max_states = active_limits.max_states
        max_seconds = active_limits.max_seconds
        limit_ns: Optional[float] = (
            max_seconds * 1_000_000_000.0 if max_seconds is not None else None
        )
        goal = self.goal_state

        # --- AWAL INTERVAL PENGUKURAN INTI BFS ---
        start_ns = clock_ns()

        # Antrean FIFO berantai buatan sendiri (tanpa maxlen, operasi O(1)).
        frontier: FIFOQueue[Tuple[int, ...]] = FIFOQueue()
        records: Dict[Tuple[int, ...], SearchRecord] = {}

        # State awal langsung dicatat dan dimasukkan ke frontier.
        records[start_state] = SearchRecord(parent=None, move=None, depth=0)
        frontier.append(start_state)

        checked = 0
        expanded = 0
        generated = 0
        max_frontier = 1
        step_number = 0

        while frontier:
            if should_cancel is not None and should_cancel():
                return self._build_terminated_result(
                    status=SearchStatus.CANCELLED,
                    reason="Pencarian dibatalkan pengguna.",
                    start_state=start_state,
                    limits=active_limits,
                    discovered=len(records),
                    checked=checked,
                    expanded=expanded,
                    generated=generated,
                    max_frontier=max_frontier,
                    start_ns=start_ns,
                    clock_ns=clock_ns,
                    record_elapsed=record_elapsed,
                    case_id=case_id,
                    measurement_mode=measurement_mode,
                )

            if limit_ns is not None and (clock_ns() - start_ns) >= limit_ns:
                return self._build_terminated_result(
                    status=SearchStatus.TIME_LIMIT,
                    reason=(
                        f"Batas waktu pencarian ({max_seconds:g} detik) tercapai secara kooperatif "
                        "sebelum goal dikeluarkan dari antrean. Ini bukan bukti puzzle tidak memiliki solusi."
                    ),
                    start_state=start_state,
                    limits=active_limits,
                    discovered=len(records),
                    checked=checked,
                    expanded=expanded,
                    generated=generated,
                    max_frontier=max_frontier,
                    start_ns=start_ns,
                    clock_ns=clock_ns,
                    record_elapsed=record_elapsed,
                    case_id=case_id,
                    measurement_mode=measurement_mode,
                )

            current = frontier.popleft()
            checked += 1
            current_record = records[current]
            current_depth = current_record.depth

            # Goal test dilakukan tepat setelah state dikeluarkan dari antrean.
            if current == goal:
                path, moves = self._reconstruct_solution(records, goal)
                if observer is not None:
                    step_number += 1
                    observer(
                        BFSStepEvent(
                            step_number=step_number,
                            current_state=current,
                            depth=current_depth,
                            is_goal=True,
                            candidates=(),
                            frontier_size_after=len(frontier),
                            frontier_preview=self._snapshot_frontier(
                                frontier, frontier_preview_limit
                            ),
                            discovered=len(records),
                            checked=checked,
                            expanded=expanded,
                            generated=generated,
                            max_frontier=max_frontier,
                        )
                    )
                elapsed_ns = (clock_ns() - start_ns) if record_elapsed else None
                return SearchResult(
                    status=SearchStatus.SOLVED,
                    status_reason=(
                        f"Solusi optimal ditemukan oleh BFS dalam {len(moves)} langkah."
                    ),
                    start_state=start_state,
                    goal_state=goal,
                    path=path,
                    moves=moves,
                    metrics=SearchMetrics(
                        discovered=len(records),
                        checked=checked,
                        expanded=expanded,
                        generated=generated,
                        max_frontier=max_frontier,
                        solution_length=len(moves),
                        elapsed_ns=elapsed_ns,
                        peak_bytes=None,
                    ),
                    limits=active_limits,
                    bfs_executed=True,
                    measurement_mode=measurement_mode,
                    case_id=case_id,
                )

            # Bukan goal -> mulai mengembangkan state ini.
            expanded += 1
            next_depth = current_depth + 1
            step_candidates: Optional[List[NeighborCandidateEvent]] = (
                [] if observer is not None else None
            )

            for move, neighbor in generate_neighbors(current):
                generated += 1

                if should_cancel is not None and should_cancel():
                    if observer is not None and step_candidates is not None:
                        step_number += 1
                        observer(
                            BFSStepEvent(
                                step_number=step_number,
                                current_state=current,
                                depth=current_depth,
                                is_goal=False,
                                candidates=tuple(step_candidates),
                                frontier_size_after=len(frontier),
                                frontier_preview=self._snapshot_frontier(
                                    frontier, frontier_preview_limit
                                ),
                                discovered=len(records),
                                checked=checked,
                                expanded=expanded,
                                generated=generated,
                                max_frontier=max_frontier,
                            )
                        )
                    return self._build_terminated_result(
                        status=SearchStatus.CANCELLED,
                        reason="Pencarian dibatalkan pengguna.",
                        start_state=start_state,
                        limits=active_limits,
                        discovered=len(records),
                        checked=checked,
                        expanded=expanded,
                        generated=generated,
                        max_frontier=max_frontier,
                        start_ns=start_ns,
                        clock_ns=clock_ns,
                        record_elapsed=record_elapsed,
                        case_id=case_id,
                        measurement_mode=measurement_mode,
                    )

                if limit_ns is not None and (clock_ns() - start_ns) >= limit_ns:
                    if observer is not None and step_candidates is not None:
                        step_number += 1
                        observer(
                            BFSStepEvent(
                                step_number=step_number,
                                current_state=current,
                                depth=current_depth,
                                is_goal=False,
                                candidates=tuple(step_candidates),
                                frontier_size_after=len(frontier),
                                frontier_preview=self._snapshot_frontier(
                                    frontier, frontier_preview_limit
                                ),
                                discovered=len(records),
                                checked=checked,
                                expanded=expanded,
                                generated=generated,
                                max_frontier=max_frontier,
                            )
                        )
                    return self._build_terminated_result(
                        status=SearchStatus.TIME_LIMIT,
                        reason=(
                            f"Batas waktu pencarian ({max_seconds:g} detik) tercapai secara kooperatif "
                            "saat mengembangkan tetangga. Ini bukan bukti puzzle tidak memiliki solusi."
                        ),
                        start_state=start_state,
                        limits=active_limits,
                        discovered=len(records),
                        checked=checked,
                        expanded=expanded,
                        generated=generated,
                        max_frontier=max_frontier,
                        start_ns=start_ns,
                        clock_ns=clock_ns,
                        record_elapsed=record_elapsed,
                        case_id=case_id,
                        measurement_mode=measurement_mode,
                    )

                # Abaikan kandidat yang sudah tercatat (parent pertama tidak boleh ditimpa).
                if neighbor in records:
                    if step_candidates is not None:
                        step_candidates.append(
                            NeighborCandidateEvent(
                                move=move,
                                state=neighbor,
                                outcome="DUPLICATE",
                                depth=next_depth,
                            )
                        )
                    continue

                # Batas state diperiksa hanya sebelum menambahkan state BARU.
                if max_states is not None and len(records) >= max_states:
                    if observer is not None and step_candidates is not None:
                        step_candidates.append(
                            NeighborCandidateEvent(
                                move=move,
                                state=neighbor,
                                outcome="REJECTED_STATE_LIMIT",
                                depth=next_depth,
                            )
                        )
                        step_number += 1
                        observer(
                            BFSStepEvent(
                                step_number=step_number,
                                current_state=current,
                                depth=current_depth,
                                is_goal=False,
                                candidates=tuple(step_candidates),
                                frontier_size_after=len(frontier),
                                frontier_preview=self._snapshot_frontier(
                                    frontier, frontier_preview_limit
                                ),
                                discovered=len(records),
                                checked=checked,
                                expanded=expanded,
                                generated=generated,
                                max_frontier=max_frontier,
                            )
                        )
                    return self._build_terminated_result(
                        status=SearchStatus.STATE_LIMIT,
                        reason=(
                            f"Batas jumlah state unik ({max_states:,}) tercapai ketika hendak "
                            "menambahkan state baru. Ini bukan bukti puzzle tidak memiliki solusi."
                        ),
                        start_state=start_state,
                        limits=active_limits,
                        discovered=len(records),
                        checked=checked,
                        expanded=expanded,
                        generated=generated,
                        max_frontier=max_frontier,
                        start_ns=start_ns,
                        clock_ns=clock_ns,
                        record_elapsed=record_elapsed,
                        case_id=case_id,
                        measurement_mode=measurement_mode,
                    )

                # Tandai state baru sebelum dimasukkan ke antrean.
                records[neighbor] = SearchRecord(
                    parent=current,
                    move=move,
                    depth=next_depth,
                )
                frontier.append(neighbor)
                frontier_len = len(frontier)
                if frontier_len > max_frontier:
                    max_frontier = frontier_len

                if step_candidates is not None:
                    step_candidates.append(
                        NeighborCandidateEvent(
                            move=move,
                            state=neighbor,
                            outcome="NEW",
                            depth=next_depth,
                        )
                    )

            if observer is not None and step_candidates is not None:
                step_number += 1
                observer(
                    BFSStepEvent(
                        step_number=step_number,
                        current_state=current,
                        depth=current_depth,
                        is_goal=False,
                        candidates=tuple(step_candidates),
                        frontier_size_after=len(frontier),
                        frontier_preview=self._snapshot_frontier(
                            frontier, frontier_preview_limit
                        ),
                        discovered=len(records),
                        checked=checked,
                        expanded=expanded,
                        generated=generated,
                        max_frontier=max_frontier,
                    )
                )

        # Antrean habis tanpa menemukan goal.
        return self._build_terminated_result(
            status=SearchStatus.UNSOLVABLE,
            reason=(
                "Antrean pencarian BFS habis tanpa menemukan state goal "
                "(seluruh state pada komponen yang dapat dijangkau telah diperiksa)."
            ),
            start_state=start_state,
            limits=active_limits,
            discovered=len(records),
            checked=checked,
            expanded=expanded,
            generated=generated,
            max_frontier=max_frontier,
            start_ns=start_ns,
            clock_ns=clock_ns,
            record_elapsed=record_elapsed,
            case_id=case_id,
            measurement_mode=measurement_mode,
        )

    # =================================================================
    # TAHAP 3: REKONSTRUKSI JALUR SOLUSI & UTILITAS INTERNAL
    # =================================================================
    @staticmethod
    def _resolve_limits(limits: Optional[SearchLimits]) -> SearchLimits:
        if limits is None:
            return SearchLimits(max_seconds=None, max_states=None)
        if not isinstance(limits, SearchLimits):
            raise ConfigurationError(
                f"Objek limits harus berupa SearchLimits, bukan {type(limits).__name__}."
            )
        limits.validate()
        return limits

    @staticmethod
    def _reconstruct_solution(
        records: Dict[Tuple[int, ...], SearchRecord],
        goal_state: Tuple[int, ...],
    ) -> Tuple[Tuple[Tuple[int, ...], ...], Tuple[str, ...]]:
        """Merekonstruksi jalur dari goal menuju start via parent lalu membaliknya."""
        reversed_path: List[Tuple[int, ...]] = []
        reversed_moves: List[str] = []

        cursor: Optional[Tuple[int, ...]] = goal_state
        while cursor is not None:
            reversed_path.append(cursor)
            rec = records[cursor]
            if rec.move is not None:
                reversed_moves.append(rec.move)
            cursor = rec.parent

        reversed_path.reverse()
        reversed_moves.reverse()
        return tuple(reversed_path), tuple(reversed_moves)

    @staticmethod
    def _snapshot_frontier(
        frontier: FIFOQueue[Tuple[int, ...]],
        preview_limit: int,
    ) -> Tuple[Tuple[int, ...], ...]:
        if preview_limit <= 0:
            return ()
        snapshot: List[Tuple[int, ...]] = []
        for idx, st in enumerate(frontier):
            if idx >= preview_limit:
                break
            snapshot.append(st)
        return tuple(snapshot)

    def _build_terminated_result(
        self,
        *,
        status: SearchStatus,
        reason: str,
        start_state: Tuple[int, ...],
        limits: SearchLimits,
        discovered: int,
        checked: int,
        expanded: int,
        generated: int,
        max_frontier: int,
        start_ns: int,
        clock_ns: ClockNsFn,
        record_elapsed: bool,
        case_id: str,
        measurement_mode: str,
    ) -> SearchResult:
        elapsed_ns = (clock_ns() - start_ns) if record_elapsed else None
        return SearchResult(
            status=status,
            status_reason=reason,
            start_state=start_state,
            goal_state=self.goal_state,
            path=(),
            moves=(),
            metrics=SearchMetrics(
                discovered=discovered,
                checked=checked,
                expanded=expanded,
                generated=generated,
                max_frontier=max_frontier,
                solution_length=None,
                elapsed_ns=elapsed_ns,
                peak_bytes=None,
            ),
            limits=limits,
            bfs_executed=True,
            measurement_mode=measurement_mode,
            case_id=case_id,
        )
