"""Paket antarmuka pengguna (CLI dan GUI).

PENTING: Paket ini sengaja TIDAK mengimpor ui.gui secara otomatis agar CLI
tetap dapat dijalankan meskipun Tkinter tidak tersedia di perangkat (misalnya
pada Android/Termux atau instalasi Python tanpa dukungan GUI).
"""

__all__ = []
