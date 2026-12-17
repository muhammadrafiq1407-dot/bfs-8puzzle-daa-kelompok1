"""Komponen kanvas papan 8-Puzzle 3x3 interaktif dengan animasi geser halus.

Fitur utama:
1. Menampilkan ubin 1..8 berukuran besar dan kotak kosong (0) yang mudah dibedakan.
2. Mendukung animasi meluncur halus (sliding tile) menggunakan Tkinter after()
   tanpa pernah memblokir thread UI dan tanpa mempengaruhi waktu inti BFS.
3. Mendukung klik langsung pada ubin di sebelah kotak kosong untuk menggeser
   ubin secara interaktif saat menyusun soal.
"""

from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional, Sequence, Tuple

from domain.puzzle import BOARD_SIZE, GOAL_STATE
from ui.gui.theme import COLORS, TILE_PALETTE, get_fonts

TileClickCallback = Callable[[int], None]


class PuzzleBoardCanvas(tk.Canvas):
    """Widget kanvas papan 8-Puzzle 3x3 dengan sorotan dan animasi perpindahan."""

    def __init__(
        self,
        parent: tk.Widget,
        *,
        cell_size: int = 84,
        gap: int = 8,
        padding: int = 10,
        compact: bool = False,
        on_tile_click: Optional[TileClickCallback] = None,
    ) -> None:
        self.cell_size = cell_size
        self.gap = gap
        self.padding = padding
        self.compact = compact
        self.fonts = get_fonts()
        self._on_tile_click = on_tile_click
        self._anim_after_id: Optional[str] = None

        total_size = (BOARD_SIZE * cell_size) + ((BOARD_SIZE - 1) * gap) + (2 * padding)
        super().__init__(
            parent,
            width=total_size,
            height=total_size,
            bg=COLORS["bg_subtle"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            cursor="hand2" if on_tile_click is not None else "",
        )

        self._state: Tuple[int, ...] = GOAL_STATE
        self._highlight_tile: Optional[int] = None
        self._is_goal_highlight: bool = False

        if on_tile_click is not None:
            self.bind("<Button-1>", self._handle_canvas_click)

        self.render_state(GOAL_STATE)

    # ------------------------------------------------------------------
    # Koordinat Grid & Interaksi Klik Mouse
    # ------------------------------------------------------------------
    def _cell_rect(self, row: int, col: int) -> Tuple[float, float, float, float]:
        x1 = float(self.padding + col * (self.cell_size + self.gap))
        y1 = float(self.padding + row * (self.cell_size + self.gap))
        return (x1, y1, x1 + self.cell_size, y1 + self.cell_size)

    def _handle_canvas_click(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if self._on_tile_click is None:
            return
        for idx in range(BOARD_SIZE * BOARD_SIZE):
            r = idx // BOARD_SIZE
            c = idx % BOARD_SIZE
            x1, y1, x2, y2 = self._cell_rect(r, c)
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                self._on_tile_click(idx)
                return

    def cancel_animation(self) -> None:
        """Menghentikan animasi geser yang sedang berjalan dengan aman."""
        if self._anim_after_id is not None:
            try:
                self.after_cancel(self._anim_after_id)
            except tk.TclError:
                pass
            self._anim_after_id = None

    # ------------------------------------------------------------------
    # Penggambaran Ubin Statis & Beranimasi
    # ------------------------------------------------------------------
    def _draw_blank_slot(self, x1: float, y1: float, x2: float, y2: float, show_label: bool = True) -> None:
        self.create_rectangle(
            x1,
            y1,
            x2,
            y2,
            fill=COLORS["blank_bg"],
            outline=COLORS["blank_border"],
            width=2,
            dash=(4, 3),
        )
        if show_label:
            font_blank = self.fonts["small"] if self.compact else self.fonts["body"]
            blank_label = "0" if self.compact else "0\n(Kosong)"
            self.create_text(
                (x1 + x2) / 2.0,
                (y1 + y2) / 2.0,
                text=blank_label,
                fill=COLORS["blank_text"],
                font=font_blank,
                justify="center",
            )

    def _draw_numbered_tile(
        self,
        value: int,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        *,
        highlight_tile: Optional[int],
        is_goal_highlight: bool,
    ) -> None:
        font_tile = self.fonts["tile_sm"] if self.compact else self.fonts["tile_lg"]
        if is_goal_highlight:
            fill = COLORS["tile_goal_bg"]
            outline = COLORS["tile_goal_border"]
            width = 3
        elif highlight_tile is not None and value == highlight_tile:
            fill = COLORS["tile_highlight_bg"]
            outline = COLORS["tile_highlight_border"]
            width = 3
        else:
            fill, outline = TILE_PALETTE.get(value, (COLORS["tile_bg"], COLORS["tile_border"]))
            width = 2

        # Bayangan tipis di bawah ubin agar tampak berdimensi
        shadow_offset = 2 if self.compact else 3
        self.create_rectangle(
            x1 + shadow_offset,
            y1 + shadow_offset,
            x2 + shadow_offset,
            y2 + shadow_offset,
            fill=COLORS["tile_shadow"],
            outline="",
        )
        self.create_rectangle(
            x1,
            y1,
            x2,
            y2,
            fill=fill,
            outline=outline,
            width=width,
        )
        self.create_text(
            (x1 + x2) / 2.0,
            (y1 + y2) / 2.0,
            text=str(value),
            fill=COLORS["tile_text"],
            font=font_tile,
        )

    def render_state(
        self,
        state: Sequence[int],
        *,
        highlight_tile: Optional[int] = None,
        is_goal_highlight: bool = False,
    ) -> None:
        """Menggambar papan 3x3 secara instan."""
        self.cancel_animation()
        self._state = tuple(int(v) for v in state) if len(state) == 9 else GOAL_STATE
        self._highlight_tile = highlight_tile
        self._is_goal_highlight = is_goal_highlight

        self.delete("all")
        for idx, value in enumerate(self._state):
            row = idx // BOARD_SIZE
            col = idx % BOARD_SIZE
            x1, y1, x2, y2 = self._cell_rect(row, col)
            if value == 0:
                self._draw_blank_slot(x1, y1, x2, y2, show_label=True)
            else:
                self._draw_numbered_tile(
                    value,
                    x1,
                    y1,
                    x2,
                    y2,
                    highlight_tile=highlight_tile,
                    is_goal_highlight=is_goal_highlight,
                )

    def animate_transition(
        self,
        prev_state: Sequence[int],
        next_state: Sequence[int],
        *,
        highlight_tile: Optional[int] = None,
        is_goal_highlight: bool = False,
        frames: int = 12,
        frame_delay_ms: int = 14,
    ) -> None:
        """Menganimasikan luncuran ubin yang bertukar tempat dengan kotak kosong."""
        self.cancel_animation()
        prev_tup = tuple(int(v) for v in prev_state)
        next_tup = tuple(int(v) for v in next_state)

        if len(prev_tup) != 9 or len(next_tup) != 9 or prev_tup == next_tup or frames <= 1:
            self.render_state(
                next_tup,
                highlight_tile=highlight_tile,
                is_goal_highlight=is_goal_highlight,
            )
            return

        try:
            zero_dest_idx = prev_tup.index(0)
            zero_src_idx = next_tup.index(0)
        except ValueError:
            self.render_state(
                next_tup,
                highlight_tile=highlight_tile,
                is_goal_highlight=is_goal_highlight,
            )
            return

        moving_value = prev_tup[zero_src_idx]
        src_r, src_c = zero_src_idx // BOARD_SIZE, zero_src_idx % BOARD_SIZE
        dst_r, dst_c = zero_dest_idx // BOARD_SIZE, zero_dest_idx % BOARD_SIZE
        sx1, sy1, _, _ = self._cell_rect(src_r, src_c)
        dx1, dy1, _, _ = self._cell_rect(dst_r, dst_c)

        self._state = next_tup
        self._highlight_tile = highlight_tile
        self._is_goal_highlight = is_goal_highlight

        def _step_frame(step: int) -> None:
            self._anim_after_id = None
            if step >= frames:
                self.render_state(
                    next_tup,
                    highlight_tile=highlight_tile,
                    is_goal_highlight=is_goal_highlight,
                )
                return

            # Kurva smooth ease-out kubik: 1 - (1 - t)^3
            t = step / float(frames)
            eased = 1.0 - ((1.0 - t) ** 3)

            self.delete("all")
            for idx, val in enumerate(next_tup):
                r, c = idx // BOARD_SIZE, idx % BOARD_SIZE
                x1, y1, x2, y2 = self._cell_rect(r, c)
                if idx in (zero_src_idx, zero_dest_idx):
                    self._draw_blank_slot(x1, y1, x2, y2, show_label=False)
                elif val != 0:
                    self._draw_numbered_tile(
                        val,
                        x1,
                        y1,
                        x2,
                        y2,
                        highlight_tile=None,
                        is_goal_highlight=False,
                    )

            cur_x1 = sx1 + (dx1 - sx1) * eased
            cur_y1 = sy1 + (dy1 - sy1) * eased
            self._draw_numbered_tile(
                moving_value,
                cur_x1,
                cur_y1,
                cur_x1 + self.cell_size,
                cur_y1 + self.cell_size,
                highlight_tile=moving_value,
                is_goal_highlight=False,
            )
            self._anim_after_id = self.after(frame_delay_ms, lambda: _step_frame(step + 1))

        _step_frame(1)
