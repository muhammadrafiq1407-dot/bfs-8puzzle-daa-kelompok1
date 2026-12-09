"""Model data OOP murni untuk konfigurasi pencarian, record BFS, metrik, dan hasil.

Dibangun sepenuhnya dengan class OOP Python murni tanpa library dataclasses,
enum, ataupun math.
"""

from __future__ import annotations

from typing import Any, Dict, Iterator, Optional, Tuple


class ConfigurationError(ValueError):
    """Kesalahan konfigurasi yang harus dilaporkan jelas, bukan disembunyikan sebagai status algoritma."""


def _is_finite_number(value: float) -> bool:
    """Memeriksa secara matematis (IEEE-754) apakah angka bukan NaN dan bukan Infinity."""
    if value != value:
        return False
    if value == float("inf") or value == float("-inf"):
        return False
    return True


class _SearchStatusMeta(type):
    """Metaclass ringan agar SearchStatus dapat diiterasi dan dipanggil layaknya konstanta status."""

    def __iter__(cls) -> Iterator["SearchStatus"]:
        return iter(cls._ALL_ITEMS)  # type: ignore[attr-defined]


class SearchStatus(metaclass=_SearchStatusMeta):
    """Representasi status resmi hasil validasi dan eksekusi pencarian BFS."""

    __slots__ = ("_value",)

    _REGISTRY: Dict[str, "SearchStatus"] = {}
    _ALL_ITEMS: Tuple["SearchStatus", ...] = ()

    SOLVED: "SearchStatus"
    INVALID_INPUT: "SearchStatus"
    UNSOLVABLE: "SearchStatus"
    TIME_LIMIT: "SearchStatus"
    STATE_LIMIT: "SearchStatus"
    CANCELLED: "SearchStatus"

    def __new__(cls, value: str) -> "SearchStatus":
        if isinstance(value, SearchStatus):
            return value
        existing = cls._REGISTRY.get(value)
        if existing is not None:
            return existing
        if cls._ALL_ITEMS:
            raise ValueError(f"{value!r} bukan nilai SearchStatus yang sah.")
        instance = super().__new__(cls)
        instance._value = value
        cls._REGISTRY[value] = instance
        return instance

    @property
    def value(self) -> str:
        return self._value

    def __str__(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return f"SearchStatus.{self._value}"

    def __hash__(self) -> int:
        return hash(self._value)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, SearchStatus):
            return self._value == other._value
        if isinstance(other, str):
            return self._value == other
        return False


SearchStatus.SOLVED = SearchStatus("SOLVED")
SearchStatus.INVALID_INPUT = SearchStatus("INVALID_INPUT")
SearchStatus.UNSOLVABLE = SearchStatus("UNSOLVABLE")
SearchStatus.TIME_LIMIT = SearchStatus("TIME_LIMIT")
SearchStatus.STATE_LIMIT = SearchStatus("STATE_LIMIT")
SearchStatus.CANCELLED = SearchStatus("CANCELLED")
SearchStatus._ALL_ITEMS = (
    SearchStatus.SOLVED,
    SearchStatus.INVALID_INPUT,
    SearchStatus.UNSOLVABLE,
    SearchStatus.TIME_LIMIT,
    SearchStatus.STATE_LIMIT,
    SearchStatus.CANCELLED,
)


STATUS_LABELS_ID: Dict[SearchStatus, str] = {
    SearchStatus.SOLVED: "Terpecahkan (SOLVED)",
    SearchStatus.INVALID_INPUT: "Input Tidak Valid (INVALID_INPUT)",
    SearchStatus.UNSOLVABLE: "Tidak Dapat Diselesaikan (UNSOLVABLE)",
    SearchStatus.TIME_LIMIT: "Batas Waktu Tercapai (TIME_LIMIT)",
    SearchStatus.STATE_LIMIT: "Batas Jumlah State Tercapai (STATE_LIMIT)",
    SearchStatus.CANCELLED: "Dibatalkan Pengguna (CANCELLED)",
}


class SearchLimits:
    """Batas pencarian yang berlaku selama eksekusi BFS."""

    __slots__ = ("max_seconds", "max_states")

    def __init__(
        self,
        max_seconds: Optional[float] = 30.0,
        max_states: Optional[int] = 200_000,
    ) -> None:
        self.max_seconds: Optional[float] = max_seconds
        self.max_states: Optional[int] = max_states
        self.validate()

    def validate(self) -> None:
        """Memvalidasi max_states dan max_seconds secara ketat."""
        if self.max_states is not None:
            if isinstance(self.max_states, bool) or not isinstance(self.max_states, int):
                raise ConfigurationError(
                    f"Konfigurasi max_states tidak valid ({self.max_states!r}): "
                    "harus berupa bilangan bulat minimal 1 atau None."
                )
            if self.max_states < 1:
                raise ConfigurationError(
                    f"Konfigurasi max_states tidak valid ({self.max_states}): "
                    "harus minimal 1 atau None."
                )

        if self.max_seconds is not None:
            if isinstance(self.max_seconds, bool) or not isinstance(
                self.max_seconds, (int, float)
            ):
                raise ConfigurationError(
                    f"Konfigurasi max_seconds tidak valid ({self.max_seconds!r}): "
                    "harus berupa angka positif yang finite atau None."
                )
            if not _is_finite_number(float(self.max_seconds)) or self.max_seconds <= 0:
                raise ConfigurationError(
                    f"Konfigurasi max_seconds tidak valid ({self.max_seconds!r}): "
                    "harus berupa angka positif yang finite (bukan <= 0, NaN, atau infinity)."
                )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SearchLimits):
            return False
        return (
            self.max_seconds == other.max_seconds
            and self.max_states == other.max_states
        )

    def __repr__(self) -> str:
        return (
            f"SearchLimits(max_seconds={self.max_seconds!r}, "
            f"max_states={self.max_states!r})"
        )


class SearchRecord:
    """Catatan setiap state unik dalam records/markList BFS."""

    __slots__ = ("parent", "move", "depth")

    def __init__(
        self,
        parent: Optional[Tuple[int, ...]],
        move: Optional[str],
        depth: int,
    ) -> None:
        self.parent: Optional[Tuple[int, ...]] = parent
        self.move: Optional[str] = move
        self.depth: int = depth

    def __repr__(self) -> str:
        return (
            f"SearchRecord(parent={self.parent!r}, "
            f"move={self.move!r}, depth={self.depth!r})"
        )


class SearchMetrics:
    """Metrik pencarian BFS sesuai definisi konsisten proyek."""

    __slots__ = (
        "discovered",
        "checked",
        "expanded",
        "generated",
        "max_frontier",
        "solution_length",
        "elapsed_ns",
        "peak_bytes",
    )

    def __init__(
        self,
        discovered: int = 0,
        checked: int = 0,
        expanded: int = 0,
        generated: int = 0,
        max_frontier: int = 0,
        solution_length: Optional[int] = None,
        elapsed_ns: Optional[int] = None,
        peak_bytes: Optional[int] = None,
    ) -> None:
        self.discovered: int = discovered
        self.checked: int = checked
        self.expanded: int = expanded
        self.generated: int = generated
        self.max_frontier: int = max_frontier
        self.solution_length: Optional[int] = solution_length
        self.elapsed_ns: Optional[int] = elapsed_ns
        self.peak_bytes: Optional[int] = peak_bytes

    @property
    def elapsed_ms(self) -> Optional[float]:
        """Konversi waktu inti BFS dari nanodetik ke milidetik (ns / 1.000.000)."""
        if self.elapsed_ns is None:
            return None
        return self.elapsed_ns / 1_000_000.0

    @property
    def peak_mib(self) -> Optional[float]:
        """Konversi puncak memori Python dari byte ke MiB (byte / 1.048.576)."""
        if self.peak_bytes is None:
            return None
        return self.peak_bytes / 1_048_576.0

    def with_updates(self, **changes: Any) -> "SearchMetrics":
        """Membuat salinan objek SearchMetrics baru dengan atribut tertentu diperbarui."""
        return SearchMetrics(
            discovered=changes.get("discovered", self.discovered),
            checked=changes.get("checked", self.checked),
            expanded=changes.get("expanded", self.expanded),
            generated=changes.get("generated", self.generated),
            max_frontier=changes.get("max_frontier", self.max_frontier),
            solution_length=changes.get("solution_length", self.solution_length),
            elapsed_ns=changes.get("elapsed_ns", self.elapsed_ns),
            peak_bytes=changes.get("peak_bytes", self.peak_bytes),
        )


class NeighborCandidateEvent:
    """Detail kandidat tetangga yang dibangkitkan selama simulasi BFS."""

    __slots__ = ("move", "state", "outcome", "depth")

    def __init__(
        self,
        move: str,
        state: Tuple[int, ...],
        outcome: str,
        depth: int,
    ) -> None:
        self.move: str = move
        self.state: Tuple[int, ...] = state
        self.outcome: str = outcome
        self.depth: int = depth


class BFSStepEvent:
    """Satu langkah dequeue BFS untuk keperluan visualisasi simulasi."""

    __slots__ = (
        "step_number",
        "current_state",
        "depth",
        "is_goal",
        "candidates",
        "frontier_size_after",
        "frontier_preview",
        "discovered",
        "checked",
        "expanded",
        "generated",
        "max_frontier",
    )

    def __init__(
        self,
        *,
        step_number: int,
        current_state: Tuple[int, ...],
        depth: int,
        is_goal: bool,
        candidates: Tuple[NeighborCandidateEvent, ...],
        frontier_size_after: int,
        frontier_preview: Tuple[Tuple[int, ...], ...],
        discovered: int,
        checked: int,
        expanded: int,
        generated: int,
        max_frontier: int,
    ) -> None:
        self.step_number = step_number
        self.current_state = current_state
        self.depth = depth
        self.is_goal = is_goal
        self.candidates = candidates
        self.frontier_size_after = frontier_size_after
        self.frontier_preview = frontier_preview
        self.discovered = discovered
        self.checked = checked
        self.expanded = expanded
        self.generated = generated
        self.max_frontier = max_frontier


class SearchResult:
    """Hasil lengkap dari permintaan penyelesaian 8-Puzzle."""

    __slots__ = (
        "status",
        "status_reason",
        "start_state",
        "goal_state",
        "path",
        "moves",
        "metrics",
        "limits",
        "bfs_executed",
        "measurement_mode",
        "total_request_ns",
        "simulation_events",
        "simulation_truncated",
        "simulation_total_steps",
        "case_id",
    )

    def __init__(
        self,
        *,
        status: SearchStatus,
        status_reason: str,
        start_state: Optional[Tuple[int, ...]],
        goal_state: Tuple[int, ...],
        path: Tuple[Tuple[int, ...], ...],
        moves: Tuple[str, ...],
        metrics: SearchMetrics,
        limits: SearchLimits,
        bfs_executed: bool,
        measurement_mode: str = "demo",
        total_request_ns: Optional[int] = None,
        simulation_events: Tuple[BFSStepEvent, ...] = (),
        simulation_truncated: bool = False,
        simulation_total_steps: int = 0,
        case_id: str = "MANUAL",
    ) -> None:
        self.status = status
        self.status_reason = status_reason
        self.start_state = start_state
        self.goal_state = goal_state
        self.path = path
        self.moves = moves
        self.metrics = metrics
        self.limits = limits
        self.bfs_executed = bfs_executed
        self.measurement_mode = measurement_mode
        self.total_request_ns = total_request_ns
        self.simulation_events = simulation_events
        self.simulation_truncated = simulation_truncated
        self.simulation_total_steps = simulation_total_steps
        self.case_id = case_id

    @property
    def total_request_ms(self) -> Optional[float]:
        """Konversi waktu total permintaan ke milidetik jika tersedia."""
        if self.total_request_ns is None:
            return None
        return self.total_request_ns / 1_000_000.0

    def with_updates(self, **changes: Any) -> "SearchResult":
        """Membuat salinan SearchResult baru dengan atribut tertentu diperbarui."""
        return SearchResult(
            status=changes.get("status", self.status),
            status_reason=changes.get("status_reason", self.status_reason),
            start_state=changes.get("start_state", self.start_state),
            goal_state=changes.get("goal_state", self.goal_state),
            path=changes.get("path", self.path),
            moves=changes.get("moves", self.moves),
            metrics=changes.get("metrics", self.metrics),
            limits=changes.get("limits", self.limits),
            bfs_executed=changes.get("bfs_executed", self.bfs_executed),
            measurement_mode=changes.get("measurement_mode", self.measurement_mode),
            total_request_ns=changes.get("total_request_ns", self.total_request_ns),
            simulation_events=changes.get("simulation_events", self.simulation_events),
            simulation_truncated=changes.get(
                "simulation_truncated", self.simulation_truncated
            ),
            simulation_total_steps=changes.get(
                "simulation_total_steps", self.simulation_total_steps
            ),
            case_id=changes.get("case_id", self.case_id),
        )
