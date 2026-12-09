"""Tema visual soft, bersih, minimalis, dan akademik untuk GUI Tkinter/ttk."""

from __future__ import annotations

import platform
import tkinter as tk
from tkinter import ttk
from typing import Dict, Tuple

# Palet warna akademik terang dan lembut
COLORS: Dict[str, str] = {
    "bg_app": "#F4F7FB",
    "bg_card": "#FFFFFF",
    "bg_subtle": "#EAF0F7",
    "border": "#D5E0EC",
    "text_primary": "#16324F",
    "text_secondary": "#4A6580",
    "text_muted": "#6B8299",
    "accent_primary": "#1E6091",
    "accent_primary_hover": "#164A70",
    "accent_teal": "#0F766E",
    "accent_teal_hover": "#0B5B55",
    "status_ok_fg": "#156A3B",
    "status_ok_bg": "#DCFCE7",
    "status_warn_fg": "#9A5B06",
    "status_warn_bg": "#FEF3C7",
    "status_err_fg": "#B42318",
    "status_err_bg": "#FEE4E2",
    "status_info_fg": "#1E40AF",
    "status_info_bg": "#DBEAFE",
    "tile_bg": "#FFFFFF",
    "tile_border": "#B8CAE0",
    "tile_text": "#16324F",
    "tile_highlight_bg": "#DBEAFE",
    "tile_highlight_border": "#1E6091",
    "tile_goal_bg": "#ECFDF5",
    "tile_goal_border": "#15803D",
    "blank_bg": "#E6EEF7",
    "blank_border": "#9FB5CE",
    "blank_text": "#6B8299",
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
