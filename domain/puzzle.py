"""Model 8-Puzzle 3x3, validasi input ramah pengguna, inversi, dan pembangkitan tetangga.

Seluruh fungsi pada file ini ditulis murni dari nol tanpa library siap pakai:
1. Validasi state 3x3 secara ketat (menolak boolean, pecahan, huruf, duplikat).
2. Pengurai teks fleksibel yang mudah dimengerti pemula:
   - Menerima pemisah spasi, koma, titik koma, pipa, atau baris baru: "1 2 3 4 5 6 0 7 8"
   - Menerima 9 digit rapat tanpa spasi: "123456078"
   - Menerima simbol '_' sebagai alias ruang kosong (0): "1 2 3 4 5 6 _ 7 8"
3. Pemeriksaan ketercapaian solusi (solvability) menggunakan paritas inversi.
4. Pembangkitan tetangga legal dalam urutan wajib: UP, DOWN, LEFT, RIGHT.
5. Pemformatan papan visual 3x3 (Unicode & ASCII) dengan dukungan sorotan ubin.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

# =====================================================================
# 1. KONSTANTA ATURAN PERMAINAN 8-PUZZLE
# =====================================================================

BOARD_SIZE: int = 3
TILE_COUNT: int = BOARD_SIZE * BOARD_SIZE

# Konfigurasi tujuan (Goal State) tetap: baris per baris dari kiri ke kanan.
# Angka 0 melambangkan kotak kosong.
GOAL_STATE: Tuple[int, ...] = (1, 2, 3, 4, 5, 6, 7, 8, 0)

# Urutan pemeriksaan arah perpindahan kotak kosong (0) yang wajib konsisten.
MOVE_ORDER: Tuple[str, ...] = ("UP", "DOWN", "LEFT", "RIGHT")

MOVE_DELTAS: Dict[str, Tuple[int, int]] = {
    "UP": (-1, 0),
    "DOWN": (1, 0),
    "LEFT": (0, -1),
    "RIGHT": (0, 1),
}

MOVE_LABELS_ID: Dict[str, str] = {
    "UP": "Atas",
    "DOWN": "Bawah",
    "LEFT": "Kiri",
    "RIGHT": "Kanan",
}

_REQUIRED_TILES = frozenset(range(TILE_COUNT))
_SEPARATORS = frozenset((" ", "\t", "\n", "\r", ",", ";", "|"))
_BLANK_ALIASES = frozenset(("_", "kosong", "blank"))


# =====================================================================
# 2. STRUKTUR HASIL VALIDASI INPUT
# =====================================================================


class ValidationResult:
    """Menyimpan status hasil validasi input puzzle beserta pesan penjelasannya."""

    __slots__ = ("is_valid", "state", "error_message")

    def __init__(
        self,
        is_valid: bool,
        state: Optional[Tuple[int, ...]],
        error_message: Optional[str] = None,
    ) -> None:
        self.is_valid: bool = is_valid
        self.state: Optional[Tuple[int, ...]] = state
        self.error_message: Optional[str] = error_message

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ValidationResult):
            return False
        return (
            self.is_valid == other.is_valid
            and self.state == other.state
            and self.error_message == other.error_message
        )

    def __repr__(self) -> str:
        return (
            f"ValidationResult(is_valid={self.is_valid!r}, "
            f"state={self.state!r}, error_message={self.error_message!r})"
        )


# =====================================================================
# 3. PENGURAI TEKS & VALIDASI INPUT MANUAL (TANPA REGEX)
# =====================================================================


def _is_ascii_digits(text: str) -> bool:
    """Memeriksa apakah string tidak kosong dan seluruhnya terdiri atas digit 0..9."""
    if not text:
        return False
    for ch in text:
        if ch < "0" or ch > "9":
            return False
    return True


def _split_tokens_manual(text: str) -> List[str]:
    """Memecah teks input menjadi daftar token berdasarkan pemisah umum.

    Jika pengguna mengetik tepat 9 karakter digit/underscore rapat tanpa spasi
    (misalnya '123456078' atau '123456_78'), fungsi ini otomatis memecahnya
    menjadi 9 token individual agar input jauh lebih mudah bagi pemula.
    """
    tokens: List[str] = []
    current_chars: List[str] = []

    for ch in text:
        if ch in _SEPARATORS:
            if current_chars:
                tokens.append("".join(current_chars))
                current_chars = []
        else:
            current_chars.append(ch)

    if current_chars:
        tokens.append("".join(current_chars))

    if len(tokens) == 1 and len(tokens[0]) == TILE_COUNT:
        compact = tokens[0]
        if all(("0" <= c <= "9") or (c == "_") for c in compact):
            return list(compact)

    return tokens


def _classify_numeric_token(token: str) -> Tuple[str, Optional[int]]:
    """Mengklasifikasikan satu token menjadi INT, FLOAT, atau INVALID secara manual."""
    if not token:
        return ("INVALID", None)

    if token.lower() in _BLANK_ALIASES:
        return ("INT", 0)

    sign = 1
    body = token
    if body[0] == "+":
        body = body[1:]
    elif body[0] == "-":
        sign = -1
        body = body[1:]

    if not body:
        return ("INVALID", None)

    dot_pos = -1
    for idx, ch in enumerate(body):
        if ch == ".":
            if dot_pos != -1:
                return ("INVALID", None)
            dot_pos = idx

    if dot_pos != -1:
        left_part = body[:dot_pos]
        right_part = body[dot_pos + 1 :]
        if _is_ascii_digits(left_part) and _is_ascii_digits(right_part):
            return ("FLOAT", None)
        return ("INVALID", None)

    if not _is_ascii_digits(body):
        return ("INVALID", None)

    value = 0
    for ch in body:
        value = (value * 10) + (ord(ch) - ord("0"))
    return ("INT", sign * value)


def validate_state(raw_state: Any) -> ValidationResult:
    """Memvalidasi state 8-Puzzle programatik (tuple/list) secara ketat."""
    if not isinstance(raw_state, (tuple, list)):
        return ValidationResult(
            is_valid=False,
            state=None,
            error_message=(
                "Susunan puzzle harus berupa daftar 9 angka bulat "
                "(contoh: 1 2 3 4 5 6 0 7 8)."
            ),
        )

    if len(raw_state) != TILE_COUNT:
        return ValidationResult(
            is_valid=False,
            state=None,
            error_message=(
                f"Jumlah angka harus tepat {TILE_COUNT} kotak (ditemukan {len(raw_state)} angka). "
                "Masukkan angka 0 sampai 8, misalnya: 1 2 3 4 5 6 0 7 8."
            ),
        )

    cleaned: List[int] = []
    for idx, item in enumerate(raw_state):
        if isinstance(item, bool):
            return ValidationResult(
                is_valid=False,
                state=None,
                error_message=(
                    f"Kotak ke-{idx + 1} bernilai boolean ({item!r}). "
                    "Nilai True/False tidak diterima; gunakan angka bulat 0 sampai 8."
                ),
            )
        if not isinstance(item, int):
            return ValidationResult(
                is_valid=False,
                state=None,
                error_message=(
                    f"Kotak ke-{idx + 1} ({item!r}) bukan bilangan bulat. "
                    "Gunakan hanya angka bulat 0 sampai 8."
                ),
            )
        if item < 0 or item >= TILE_COUNT:
            return ValidationResult(
                is_valid=False,
                state=None,
                error_message=(
                    f"Angka {item} pada kotak ke-{idx + 1} berada di luar batas. "
                    "Hanya angka 0 sampai 8 yang diperbolehkan."
                ),
            )
        cleaned.append(item)

    counts: Dict[int, int] = {}
    for value in cleaned:
        counts[value] = counts.get(value, 0) + 1

    duplicates = sorted(val for val, cnt in counts.items() if cnt > 1)
    missing = sorted(_REQUIRED_TILES - set(cleaned))

    if duplicates or missing:
        parts: List[str] = []
        if duplicates:
            parts.append(f"angka kembar: {', '.join(str(v) for v in duplicates)}")
        if missing:
            parts.append(f"angka belum ada: {', '.join(str(v) for v in missing)}")
        return ValidationResult(
            is_valid=False,
            state=None,
            error_message=(
                "Setiap angka 0 sampai 8 wajib muncul tepat satu kali "
                f"({'; '.join(parts)})."
            ),
        )

    return ValidationResult(is_valid=True, state=tuple(cleaned), error_message=None)


def parse_state_text(text: Any) -> ValidationResult:
    """Mengubah teks ketikan pengguna menjadi state 8-Puzzle yang tervalidasi.

    Mendukung format ramah pemula:
    - Spasi      : '1 2 3 4 5 6 0 7 8'
    - Koma       : '1, 2, 3, 4, 5, 6, 0, 7, 8'
    - Rapat      : '123456078'
    - Underscore : '1 2 3 4 5 6 _ 7 8' ('_' dianggap kotak kosong 0)
    """
    if not isinstance(text, str):
        return ValidationResult(
            is_valid=False,
            state=None,
            error_message="Input teks harus berupa tulisan. Contoh: 1 2 3 4 5 6 0 7 8.",
        )

    stripped = text.strip()
    if not stripped:
        return ValidationResult(
            is_valid=False,
            state=None,
            error_message=(
                "Input masih kosong. Ketik 9 angka dari 0 sampai 8 (angka 0 atau '_' "
                "untuk kotak kosong), misalnya: 1 2 3 4 5 6 0 7 8."
            ),
        )

    tokens = _split_tokens_manual(stripped)
    parsed: List[int] = []

    for idx, token in enumerate(tokens):
        kind, value = _classify_numeric_token(token)
        if kind == "FLOAT":
            return ValidationResult(
                is_valid=False,
                state=None,
                error_message=(
                    f"Isian ke-{idx + 1} ('{token}') adalah angka desimal/pecahan. "
                    "Gunakan angka bulat 0 sampai 8 saja."
                ),
            )
        if kind != "INT" or value is None:
            return ValidationResult(
                is_valid=False,
                state=None,
                error_message=(
                    f"Isian ke-{idx + 1} ('{token}') bukan angka yang dikenali. "
                    "Gunakan angka 0 sampai 8 (atau '_' untuk kotak kosong)."
                ),
            )
        parsed.append(value)

    return validate_state(parsed)


# =====================================================================
# 4. ATURAN MATEMATIS SOLVABILITY (INVERSI) & TETANGGA
# =====================================================================


def count_inversions(state: Tuple[int, ...]) -> int:
    """Menghitung jumlah pasangan inversi dengan mengabaikan kotak kosong (0)."""
    tiles = [tile for tile in state if tile != 0]
    inversions = 0
    length = len(tiles)
    for i in range(length):
        left = tiles[i]
        for j in range(i + 1, length):
            if left > tiles[j]:
                inversions += 1
    return inversions


def is_solvable(state: Tuple[int, ...], goal: Tuple[int, ...] = GOAL_STATE) -> bool:
    """Memeriksa apakah susunan puzzle dapat mencapai Goal pada papan 3x3.

    Pada papan 3x3, setiap geseran legal mempertahankan genap/ganjilnya jumlah
    inversi. Karena Goal (1,2,3,4,5,6,7,8,0) memiliki 0 inversi (genap), maka
    puzzle hanya dapat diselesaikan bila jumlah inversinya juga GENAP.
    """
    return (count_inversions(state) % 2) == (count_inversions(goal) % 2)


def generate_neighbors(state: Tuple[int, ...]) -> List[Tuple[str, Tuple[int, ...]]]:
    """Membangkitkan tetangga legal dalam urutan wajib UP, DOWN, LEFT, RIGHT."""
    zero_index = 0
    for idx, tile in enumerate(state):
        if tile == 0:
            zero_index = idx
            break

    row = zero_index // BOARD_SIZE
    col = zero_index % BOARD_SIZE
    neighbors: List[Tuple[str, Tuple[int, ...]]] = []

    for move in MOVE_ORDER:
        d_row, d_col = MOVE_DELTAS[move]
        new_row = row + d_row
        new_col = col + d_col
        if 0 <= new_row < BOARD_SIZE and 0 <= new_col < BOARD_SIZE:
            target_index = new_row * BOARD_SIZE + new_col
            next_tiles = list(state)
            next_tiles[zero_index], next_tiles[target_index] = (
                next_tiles[target_index],
                next_tiles[zero_index],
            )
            neighbors.append((move, tuple(next_tiles)))

    return neighbors


def scramble_from_goal(
    steps: int,
    seed: int,
    goal: Tuple[int, ...] = GOAL_STATE,
) -> Tuple[int, ...]:
    """Mengacak papan dari Goal menggunakan langkah legal deterministik (LCG manual).

    Karena selalu bergerak menggunakan langkah legal dari Goal, susunan yang
    dihasilkan 100% dijamin valid dan dapat diselesaikan (solvable), tanpa
    memerlukan library random eksternal.
    """
    opposite = {"UP": "DOWN", "DOWN": "UP", "LEFT": "RIGHT", "RIGHT": "LEFT"}
    current = goal
    last_move: Optional[str] = None
    lcg_state = (seed if seed > 0 else 20261223) & 0x7FFFFFFF

    for _ in range(max(0, steps)):
        candidates = [
            (mv, nxt)
            for mv, nxt in generate_neighbors(current)
            if last_move is None or mv != opposite.get(last_move)
        ]
        if not candidates:
            candidates = generate_neighbors(current)
        lcg_state = (1103515245 * lcg_state + 12345) & 0x7FFFFFFF
        pick_idx = (lcg_state >> 16) % len(candidates)
        chosen_move, current = candidates[pick_idx]
        last_move = chosen_move

    return current


def manhattan_distance(
    state: Tuple[int, ...],
    goal: Tuple[int, ...] = GOAL_STATE,
) -> int:
    """Menghitung total jarak Manhattan ubin 1..8 terhadap posisi pada Goal."""
    goal_positions: Dict[int, Tuple[int, int]] = {}
    for idx, tile in enumerate(goal):
        goal_positions[tile] = (idx // BOARD_SIZE, idx % BOARD_SIZE)

    total = 0
    for idx, tile in enumerate(state):
        if tile == 0:
            continue
        r1 = idx // BOARD_SIZE
        c1 = idx % BOARD_SIZE
        r2, c2 = goal_positions[tile]
        dr = r1 - r2 if r1 >= r2 else r2 - r1
        dc = c1 - c2 if c1 >= c2 else c2 - c1
        total += dr + dc
    return total


# =====================================================================
# 5. PEMFORMATAN TAMPILAN PAPAN & PENJELASAN GERAKAN
# =====================================================================


def format_state_inline(state: Sequence[int]) -> str:
    """Memformat state menjadi teks satu baris dipisahkan spasi."""
    return " ".join(str(x) for x in state)


def format_move_id(move: Optional[str], include_code: bool = True) -> str:
    """Menerjemahkan arah gerakan (UP/DOWN/LEFT/RIGHT) ke Bahasa Indonesia."""
    if move is None:
        return "-"
    label = MOVE_LABELS_ID.get(move, move)
    if include_code:
        return f"{label} ({move})"
    return label


def find_moved_tile(
    prev_state: Tuple[int, ...],
    next_state: Tuple[int, ...],
) -> int:
    """Menemukan nomor ubin yang baru saja bertukar tempat dengan kotak kosong."""
    prev_zero = prev_state.index(0)
    return next_state[prev_zero]


def describe_move_effect(
    prev_state: Tuple[int, ...],
    next_state: Tuple[int, ...],
    move: str,
) -> str:
    """Menjelaskan perpindahan kotak kosong dengan kalimat sederhana yang mudah dipahami."""
    moved_tile = find_moved_tile(prev_state, next_state)
    label = MOVE_LABELS_ID.get(move, move)
    return (
        f"Kotak kosong (0) geser ke {label} ({move}) "
        f"<-> bertukar tempat dengan ubin [{moved_tile}]."
    )


def _format_cell_token(
    value: int,
    highlight_tile: Optional[int],
    blank_symbol: str,
) -> str:
    """Memformat isi satu petak papan berukuran lebar tepat 3 karakter."""
    if value == 0:
        return f" {blank_symbol} "
    if highlight_tile is not None and value == highlight_tile:
        return f"[{value}]"
    return f" {value} "


def format_board_unicode(
    state: Sequence[int],
    *,
    highlight_tile: Optional[int] = None,
) -> str:
    """Memformat papan 3x3 menggunakan bingkai Unicode yang bersih (lebar 13 kolom).

    Jika highlight_tile diberikan, ubin tersebut ditandai kurung siku [x] agar
    perpindahan langkah langsung terlihat jelas oleh mata.
    """
    cells = [_format_cell_token(int(v), highlight_tile, "·") for v in state]
    top = "┌───┬───┬───┐"
    mid = "├───┼───┼───┤"
    bot = "└───┴───┴───┘"
    rows = [
        f"│{cells[0]}│{cells[1]}│{cells[2]}│",
        f"│{cells[3]}│{cells[4]}│{cells[5]}│",
        f"│{cells[6]}│{cells[7]}│{cells[8]}│",
    ]
    return "\n".join([top, rows[0], mid, rows[1], mid, rows[2], bot])


def format_board_ascii(
    state: Sequence[int],
    *,
    highlight_tile: Optional[int] = None,
) -> str:
    """Memformat papan 3x3 menggunakan karakter ASCII murni (lebar 13 kolom)."""
    cells = [_format_cell_token(int(v), highlight_tile, ".") for v in state]
    line = "+---+---+---+"
    rows = [
        f"|{cells[0]}|{cells[1]}|{cells[2]}|",
        f"|{cells[3]}|{cells[4]}|{cells[5]}|",
        f"|{cells[6]}|{cells[7]}|{cells[8]}|",
    ]
    return "\n".join([line, rows[0], line, rows[1], line, rows[2], line])


def verify_solution(
    start: Tuple[int, ...],
    goal: Tuple[int, ...],
    path: Sequence[Tuple[int, ...]],
    moves: Sequence[str],
) -> Tuple[bool, str]:
    """Memverifikasi secara independen bahwa jalur solusi dan urutan gerakan legal."""
    if not path:
        return False, "Jalur solusi kosong."
    if tuple(path[0]) != start:
        return False, "State awal pada jalur tidak sesuai dengan state awal puzzle."
    if tuple(path[-1]) != goal:
        return False, "State akhir pada jalur tidak sama dengan state goal."
    if len(path) != len(moves) + 1:
        return (
            False,
            f"Panjang jalur ({len(path)}) tidak konsisten dengan jumlah gerakan ({len(moves)}).",
        )

    for step_idx, move in enumerate(moves):
        current = tuple(path[step_idx])
        nxt = tuple(path[step_idx + 1])
        legal = dict(generate_neighbors(current))
        if move not in legal:
            return False, f"Gerakan {move} pada langkah ke-{step_idx + 1} tidak legal."
        if legal[move] != nxt:
            return (
                False,
                f"Transisi langkah ke-{step_idx + 1} ({move}) menghasilkan state berbeda dari jalur.",
            )

    return True, "Jalur solusi terverifikasi legal dari state awal hingga goal."
