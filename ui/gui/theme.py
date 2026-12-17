"""Tema visual soft, bersih, minimalis, dan akademik untuk GUI Tkinter/ttk."""

from __future__ import annotations

import platform
import tkinter as tk
from tkinter import ttk
from typing import Dict, Tuple

# Palet warna modern, cerah, dan ramah mata
COLORS: Dict[str, str] = {
    "bg_app": "#EEF2FF",
    "bg_card": "#FFFFFF",
    "bg_subtle": "#E0E7FF",
    "border": "#C7D2FE",
    "text_primary": "#1E1B4B",
    "text_secondary": "#4338CA",
    "text_muted": "#6366F1",
    "accent_primary": "#4F46E5",
    "accent_primary_hover": "#3730A3",
    "accent_teal": "#0D9488",
    "accent_teal_hover": "#0F766E",
    "status_ok_fg": "#15803D",
    "status_ok_bg": "#DCFCE7",
    "status_warn_fg": "#B45309",
    "status_warn_bg": "#FEF3C7",
    "status_err_fg": "#B91C1C",
    "status_err_bg": "#FEE2E2",
    "status_info_fg": "#1D4ED8",
    "status_info_bg": "#DBEAFE",
    "tile_bg": "#FFFFFF",
    "tile_border": "#A5B4FC",
    "tile_text": "#1E1B4B",
    "tile_shadow": "#C7D2FE",
    "tile_highlight_bg": "#FEF08A",
    "tile_highlight_border": "#D97706",
    "tile_goal_bg": "#BBF7D0",
    "tile_goal_border": "#16A34A",
    "blank_bg": "#E0E7FF",
    "blank_border": "#818CF8",
    "blank_text": "#4F46E5",
}

# Warna unik untuk masing-masing ubin 1..8 agar papan lebih hidup & mudah dibedakan
TILE_PALETTE: Dict[int, Tuple[str, str]] = {
    1: ("#DBEAFE", "#3B82F6"),  # Biru cerah
    2: ("#FCE7F3", "#EC4899"),  # Merah muda
    3: ("#FEF3C7", "#F59E0B"),  # Kuning emas
    4: ("#D1FAE5", "#10B981"),  # Hijau zamrud
    5: ("#EDE9FE", "#8B5CF6"),  # Ungu lembut
    6: ("#FFEDD5", "#F97316"),  # Oranye hangat
    7: ("#CFFAFE", "#06B6D4"),  # Cyan segar
    8: ("#FEE2E2", "#EF4444"),  # Merah koral
}


def pick_font_family() -> str:
    """Memilih font bawaan sistem tanpa memerlukan pemasangan font eksternal."""
    sys_name = platform.system()
    if sys_name == "Windows":
        return "Segoe UI"
    if sys_name == "Darwin":
        return "Helvetica Neue"
    return "DejaVu Sans"


def get_fonts() -> Dict[str, Tuple[str, int, str]]:
    """Mengembalikan definisi font konsisten untuk seluruh komponen GUI."""
    family = pick_font_family()
    return {
        "title": (family, 15, "bold"),
        "subtitle": (family, 9, "normal"),
        "heading": (family, 11, "bold"),
        "subheading": (family, 10, "bold"),
        "body": (family, 9, "normal"),
        "body_bold": (family, 9, "bold"),
        "small": (family, 8, "normal"),
        "metric_val": (family, 11, "bold"),
        "tile_lg": (family, 22, "bold"),
        "tile_sm": (family, 12, "bold"),
        "mono": ("Consolas" if platform.system() == "Windows" else "Courier", 9, "normal"),
    }


def apply_ttk_theme(root: tk.Tk) -> ttk.Style:
    """Menerapkan styling ttk yang konsisten dan lembut pada root window."""
    style = ttk.Style(root)
    available = style.theme_names()
    if "clam" in available:
        style.theme_use("clam")

    fonts = get_fonts()
    root.configure(background=COLORS["bg_app"])

    style.configure("App.TFrame", background=COLORS["bg_app"])
    style.configure(
        "Card.TFrame",
        background=COLORS["bg_card"],
        relief="solid",
        borderwidth=1,
    )
    style.configure("PlainCard.TFrame", background=COLORS["bg_card"])

    style.configure(
        "Title.TLabel",
        background=COLORS["bg_app"],
        foreground=COLORS["text_primary"],
        font=fonts["title"],
    )
    style.configure(
        "Subtitle.TLabel",
        background=COLORS["bg_app"],
        foreground=COLORS["text_secondary"],
        font=fonts["subtitle"],
    )
    style.configure(
        "CardHeading.TLabel",
        background=COLORS["bg_card"],
        foreground=COLORS["text_primary"],
        font=fonts["heading"],
    )
    style.configure(
        "CardBody.TLabel",
        background=COLORS["bg_card"],
        foreground=COLORS["text_primary"],
        font=fonts["body"],
    )
    style.configure(
        "CardMuted.TLabel",
        background=COLORS["bg_card"],
        foreground=COLORS["text_secondary"],
        font=fonts["small"],
    )
    style.configure(
        "MetricValue.TLabel",
        background=COLORS["bg_card"],
        foreground=COLORS["accent_primary"],
        font=fonts["metric_val"],
    )

    style.configure(
        "Primary.TButton",
        font=fonts["body_bold"],
        background=COLORS["accent_primary"],
        foreground="#FFFFFF",
        padding=(12, 6),
        borderwidth=0,
    )
    style.map(
        "Primary.TButton",
        background=[
            ("disabled", "#A9BCD0"),
            ("active", COLORS["accent_primary_hover"]),
        ],
        foreground=[("disabled", "#F4F7FB")],
    )

    style.configure(
        "Teal.TButton",
        font=fonts["body_bold"],
        background=COLORS["accent_teal"],
        foreground="#FFFFFF",
        padding=(12, 6),
        borderwidth=0,
    )
    style.map(
        "Teal.TButton",
        background=[
            ("disabled", "#A9C9C6"),
            ("active", COLORS["accent_teal_hover"]),
        ],
        foreground=[("disabled", "#F4F7FB")],
    )

    style.configure(
        "Danger.TButton",
        font=fonts["body_bold"],
        background=COLORS["status_err_fg"],
        foreground="#FFFFFF",
        padding=(12, 6),
        borderwidth=0,
    )
    style.map(
        "Danger.TButton",
        background=[("disabled", "#D9B4B2"), ("active", "#911B13")],
        foreground=[("disabled", "#FDF2F2")],
    )

    style.configure(
        "Secondary.TButton",
        font=fonts["body"],
        background=COLORS["bg_subtle"],
        foreground=COLORS["text_primary"],
        padding=(10, 5),
        borderwidth=1,
    )
    style.map(
        "Secondary.TButton",
        background=[("disabled", "#EFF3F8"), ("active", "#DCE6F2")],
        foreground=[("disabled", "#9AAAB9")],
    )

    style.configure(
        "TNotebook",
        background=COLORS["bg_app"],
        borderwidth=0,
    )
    style.configure(
        "TNotebook.Tab",
        font=fonts["body_bold"],
        padding=(14, 7),
        background=COLORS["bg_subtle"],
        foreground=COLORS["text_secondary"],
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", COLORS["bg_card"])],
        foreground=[("selected", COLORS["accent_primary"])],
    )

    style.configure(
        "Treeview",
        font=fonts["body"],
        rowheight=26,
        background=COLORS["bg_card"],
        fieldbackground=COLORS["bg_card"],
        foreground=COLORS["text_primary"],
    )
    style.configure(
        "Treeview.Heading",
        font=fonts["body_bold"],
        background=COLORS["bg_subtle"],
        foreground=COLORS["text_primary"],
    )

    style.configure(
        "Accent.Horizontal.TProgressbar",
        troughcolor=COLORS["bg_subtle"],
        background=COLORS["accent_primary"],
        thickness=10,
    )

    return style
