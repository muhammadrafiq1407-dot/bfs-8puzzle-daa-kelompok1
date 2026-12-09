"""Penulis dan pembaca hasil eksperimen BFS 8-Puzzle dalam format CSV manual.

Modul ini mengimplementasikan sendiri serialisasi dan penguraian (parsing) format
CSV sesuai standar RFC 4180 tanpa menggunakan library csv siap pakai.
"""

from __future__ import annotations

from pathlib import Path
import platform
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

from domain.puzzle import format_state_inline
from domain.search_models import SearchResult

NA_VALUE: str = "NA"

CSV_FIELDNAMES: Tuple[str, ...] = (
    "run_id",
    "recorded_at",
    "device_id",
    "case_id",
    "start_state",
    "goal_state",
    "python_version",
    "system_info",
    "measurement_type",
    "repetition_no",
    "status",
    "status_reason",
    "max_seconds",
    "max_states",
    "solution_length",
    "discovered",
    "checked",
    "expanded",
    "generated",
    "max_frontier",
    "elapsed_ns",
    "elapsed_ms",
    "peak_bytes",
    "peak_mib",
    "config_version",
)

_RUN_ID_COUNTER: int = 0
_HEX_DIGITS: str = "0123456789ABCDEF"


def generate_run_id(prefix: str) -> str:
    """Membuat identitas run unik secara manual tanpa menggunakan library uuid."""
    global _RUN_ID_COUNTER
    _RUN_ID_COUNTER += 1
    stamp = time.strftime("%Y%m%d-%H%M%S")
    raw_num = ((time.perf_counter_ns() & 0xFFFFF) ^ (_RUN_ID_COUNTER * 4099)) & 0xFFFFFF
    hex_chars: List[str] = []
    temp = raw_num
    for _ in range(6):
        hex_chars.append(_HEX_DIGITS[temp & 0xF])
        temp >>= 4
    hex_chars.reverse()
    return f"{prefix}-{stamp}-{''.join(hex_chars)}"


def collect_python_version() -> str:
    """Mengambil versi Python yang benar-benar berjalan saat ini."""
    return platform.python_version()


def collect_system_info() -> str:
    """Mengambil ringkasan sistem operasi dan arsitektur yang benar-benar diketahui."""
    system = platform.system() or "UnknownOS"
    release = platform.release() or "UnknownRelease"
    machine = platform.machine() or "UnknownArch"
    return f"{system} {release} ({machine})"


def utc_timestamp_iso() -> str:
    """Menghasilkan stempel waktu ISO-8601 lokal beserta offset zona waktu tanpa library datetime."""
    now_epoch = time.time()
    local_tm = time.localtime(now_epoch)
    is_dst = local_tm.tm_isdst > 0 and time.daylight != 0
    offset_west_sec = time.altzone if is_dst else time.timezone
    offset_east_min = (-offset_west_sec) // 60
    sign = "+" if offset_east_min >= 0 else "-"
    abs_min = offset_east_min if offset_east_min >= 0 else -offset_east_min
    hh = abs_min // 60
    mm = abs_min % 60
    base = time.strftime("%Y-%m-%dT%H:%M:%S", local_tm)
    return f"{base}{sign}{hh:02d}:{mm:02d}"


def _escape_csv_cell(value: Any) -> str:
    """Mengamankan satu sel CSV sesuai aturan RFC 4180 secara manual."""
    text = "" if value is None else str(value)
    needs_quotes = False
    for ch in text:
        if ch in (",", '"', "\n", "\r"):
            needs_quotes = True
            break
    if not needs_quotes:
        return text
    escaped = text.replace('"', '""')
    return f'"{escaped}"'


def format_csv_line(cells: Sequence[Any]) -> str:
    """Menyusun satu baris CSV dari urutan sel."""
    return ",".join(_escape_csv_cell(cell) for cell in cells)


def parse_csv_records(raw_text: str) -> List[List[str]]:
    """Mengurai teks CSV sesuai mesin keadaan (state machine) RFC 4180 secara manual."""
    records: List[List[str]] = []
    current_row: List[str] = []
    current_cell: List[str] = []
    in_quotes = False
    i = 0
    length = len(raw_text)

    while i < length:
        ch = raw_text[i]
        if in_quotes:
            if ch == '"':
                if i + 1 < length and raw_text[i + 1] == '"':
                    current_cell.append('"')
                    i += 2
                    continue
                in_quotes = False
                i += 1
                continue
            current_cell.append(ch)
            i += 1
        else:
            if ch == '"':
                in_quotes = True
                i += 1
            elif ch == ",":
                current_row.append("".join(current_cell))
                current_cell = []
                i += 1
            elif ch == "\r":
                if i + 1 < length and raw_text[i + 1] == "\n":
                    i += 2
                else:
                    i += 1
                current_row.append("".join(current_cell))
                records.append(current_row)
                current_row = []
                current_cell = []
            elif ch == "\n":
                i += 1
                current_row.append("".join(current_cell))
                records.append(current_row)
                current_row = []
                current_cell = []
            else:
                current_cell.append(ch)
                i += 1

    if in_quotes or current_cell or current_row:
        current_row.append("".join(current_cell))
        records.append(current_row)

    return records


def build_result_row(
    *,
    run_id: str,
    recorded_at: str,
    device_id: str,
    case_id: str,
    result: SearchResult,
    measurement_type: str,
    repetition_no: int,
    config_version: str,
    python_version: Optional[str] = None,
    system_info: Optional[str] = None,
) -> Dict[str, Any]:
    """Menyusun satu baris kamus CSV dari objek SearchResult dengan nilai NA yang konsisten."""
    m = result.metrics
    elapsed_ns_str = str(m.elapsed_ns) if m.elapsed_ns is not None else NA_VALUE
    elapsed_ms_str = f"{m.elapsed_ms:.6f}" if m.elapsed_ms is not None else NA_VALUE
    peak_bytes_str = str(m.peak_bytes) if m.peak_bytes is not None else NA_VALUE
    peak_mib_str = f"{m.peak_mib:.6f}" if m.peak_mib is not None else NA_VALUE

    return {
        "run_id": run_id,
        "recorded_at": recorded_at,
        "device_id": device_id,
        "case_id": case_id,
        "start_state": (
            format_state_inline(result.start_state)
            if result.start_state is not None
            else NA_VALUE
        ),
        "goal_state": format_state_inline(result.goal_state),
        "python_version": python_version or collect_python_version(),
        "system_info": system_info or collect_system_info(),
        "measurement_type": measurement_type,
        "repetition_no": str(repetition_no),
        "status": result.status.value,
        "status_reason": result.status_reason,
        "max_seconds": (
            f"{result.limits.max_seconds:g}"
            if result.limits.max_seconds is not None
            else NA_VALUE
        ),
        "max_states": (
            str(result.limits.max_states)
            if result.limits.max_states is not None
            else NA_VALUE
        ),
        "solution_length": (
            str(m.solution_length) if m.solution_length is not None else NA_VALUE
        ),
        "discovered": str(m.discovered),
        "checked": str(m.checked),
        "expanded": str(m.expanded),
        "generated": str(m.generated),
        "max_frontier": str(m.max_frontier),
        "elapsed_ns": elapsed_ns_str,
        "elapsed_ms": elapsed_ms_str,
        "peak_bytes": peak_bytes_str,
        "peak_mib": peak_mib_str,
        "config_version": config_version,
    }


def export_rows_to_csv(
    rows: Sequence[Dict[str, Any]],
    output_dir: Path,
    filename_prefix: str = "bfs_8puzzle",
    filename: Optional[str] = None,
) -> Path:
    """Menulis daftar baris hasil ke file CSV nyata secara manual di direktori tujuan."""
    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    if filename is None:
        stamp = time.strftime("%Y%m%d_%H%M%S")
        safe_chars: List[str] = []
        for ch in filename_prefix:
            if ("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch in ("-", "_"):
                safe_chars.append(ch)
            else:
                safe_chars.append("_")
        safe_prefix = "".join(safe_chars)
        candidate = target_dir / f"{safe_prefix}_{stamp}.csv"
        counter = 1
        while candidate.exists():
            candidate = target_dir / f"{safe_prefix}_{stamp}_{counter}.csv"
            counter += 1
        csv_path = candidate
    else:
        csv_path = target_dir / filename

    lines: List[str] = [format_csv_line(CSV_FIELDNAMES)]
    for row in rows:
        ordered_cells = [row.get(col, NA_VALUE) for col in CSV_FIELDNAMES]
        lines.append(format_csv_line(ordered_cells))

    content = "\r\n".join(lines) + "\r\n"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(content)

    return csv_path.resolve()


def read_csv_rows(csv_path: Path) -> List[Dict[str, str]]:
    """Membaca kembali file CSV hasil eksperimen menjadi daftar kamus secara manual."""
    raw_text = Path(csv_path).read_text(encoding="utf-8")
    records = parse_csv_records(raw_text)
    if not records:
        return []

    headers = records[0]
    output: List[Dict[str, str]] = []
    for raw_row in records[1:]:
        if not raw_row or (len(raw_row) == 1 and raw_row[0] == ""):
            continue
        item: Dict[str, str] = {}
        for idx, col_name in enumerate(headers):
            item[col_name] = raw_row[idx] if idx < len(raw_row) else ""
        output.append(item)
    return output
