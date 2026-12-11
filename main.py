"""PriceTree — Interactive Product Price Management and Search System.

Entry point aplikasi desktop (Tkinter). Jalankan:  python main.py
Opsi: ``python main.py --csv path/ke/file.csv`` untuk memakai CSV kerja lain.
"""
from __future__ import annotations

import argparse
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Dict, Optional

from controller import PriceTreeController
from gui_widgets import COLORS, apply_theme
from pages import (DashboardPage, Page, ProductsPage, RangePage, SearchPage, SimulationPage,
                   TraversalPage, TreePage)

ICON_PATH = Path(__file__).resolve().parent / "assets" / "icons" / "pricetree.png"

NAV_ITEMS = (
    ("dashboard", "▦  Dashboard", DashboardPage),
    ("products", "☰  Product Management", ProductsPage),
    ("search", "⌕  Search", SearchPage),
    ("range", "↔  Range Search", RangePage),
    ("tree", "⌥  Tree Visualization", TreePage),
    ("traversal", "⇄  Traversal", TraversalPage),
    ("simulation", "▶  Simulation", SimulationPage),
)


class PriceTreeApp(tk.Tk):
    """Jendela utama: sidebar navigasi, area konten, dan status bar."""

    def __init__(self, csv_path: Optional[Path] = None) -> None:
        super().__init__()
        self.title("PriceTree — Interactive Product Price Management and Search System")
        self.geometry("1320x820")
        self.minsize(1040, 700)
        apply_theme(self)
        self._load_icon()

        self.ctrl = PriceTreeController(csv_path)
        startup = self.ctrl.load_initial()

        self.sidebar = ttk.Frame(self, style="Sidebar.TFrame", width=232)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        ttk.Label(self.sidebar, text="🌳 PriceTree", style="Brand.TLabel").pack(anchor="w", padx=20, pady=(24, 0))
        ttk.Label(self.sidebar, text="Price Search System", style="BrandSub.TLabel").pack(
            anchor="w", padx=22, pady=(0, 22))

        main = ttk.Frame(self)
        main.pack(side="left", fill="both", expand=True)
        self.status_var = tk.StringVar(value=startup)
        self.stats_var = tk.StringVar()
        bar = tk.Frame(main, background="#E9EDF4")
        bar.pack(side="bottom", fill="x")
        tk.Label(bar, textvariable=self.status_var, background="#E9EDF4", foreground=COLORS["text"],
                 anchor="w", padx=14, pady=5).pack(side="left", fill="x", expand=True)
        tk.Label(bar, textvariable=self.stats_var, background="#E9EDF4", foreground=COLORS["muted"],
                 padx=14).pack(side="right")
        self.container = ttk.Frame(main)
        self.container.pack(side="top", fill="both", expand=True)
        self.container.rowconfigure(0, weight=1)
        self.container.columnconfigure(0, weight=1)

        self.pages: Dict[str, Page] = {}
        self.nav_buttons: Dict[str, ttk.Button] = {}
        for key, label, cls in NAV_ITEMS:
            page = cls(self.container, self)
            page.grid(row=0, column=0, sticky="nsew")
            self.pages[key] = page
            button = ttk.Button(self.sidebar, text=label, style="Nav.TButton",
                                command=lambda k=key: self.show_page(k))
            button.pack(fill="x")
            self.nav_buttons[key] = button
        ttk.Label(self.sidebar, text="Key BST = harga.\nHarga sama berbagi node.", style="BrandSub.TLabel",
                  justify="left").pack(side="bottom", anchor="w", padx=22, pady=18)

        self.current = "dashboard"
        self.show_page("dashboard")
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------ helpers
    def _load_icon(self) -> None:
        try:
            if ICON_PATH.is_file():
                self._icon = tk.PhotoImage(file=str(ICON_PATH))
                self.iconphoto(True, self._icon)
        except tk.TclError:
            pass

    def report_callback_exception(self, exc, val, tb) -> None:  # noqa: D401
        """Cegah crash diam-diam: tampilkan galat tak terduga dalam dialog."""
        traceback.print_exception(exc, val, tb)
        messagebox.showerror("Kesalahan tak terduga", f"{exc.__name__}: {val}")

    def set_status(self, text: str) -> None:
        self.status_var.set(text)
        self._update_stats()

    def _update_stats(self) -> None:
        s = self.ctrl.stats()
        h = "-" if s["height"] < 0 else s["height"]
        self.stats_var.set(f"{s['products']} produk · {s['nodes']} node · tinggi {h} · "
                           f"{'BST valid ✓' if s['valid'] else 'BST TIDAK VALID ✗'}")

    # -------------------------------------------------------- navigation
    def show_page(self, key: str) -> None:
        previous = self.pages.get(self.current)
        if previous is not None and key != self.current:
            previous.on_hide()
        self.current = key
        for name, button in self.nav_buttons.items():
            button.configure(style="NavActive.TButton" if name == key else "Nav.TButton")
        page = self.pages[key]
        page.tkraise()
        self.update_idletasks()
        if page.dirty:
            page.refresh()
        self._update_stats()

    def refresh_all(self) -> None:
        """Tandai semua halaman usang dan segarkan halaman yang sedang tampil."""
        for page in self.pages.values():
            page.dirty = True
        self.pages[self.current].refresh()
        self._update_stats()

    def after_change(self, message: str, skip: Optional[Page] = None) -> None:
        """Dipanggil setelah data berubah: segarkan tampilan dan laporkan kegagalan simpan CSV."""
        self.refresh_all()
        self.set_status(message)
        if self.ctrl.save_warning:
            messagebox.showwarning("Gagal menyimpan CSV",
                                   "Perubahan berlaku di memori, tetapi file CSV gagal disimpan:\n"
                                   f"{self.ctrl.save_warning}")

    def open_simulation(self, kind: str, **values: str) -> None:
        self.show_page("simulation")
        sim = self.pages["simulation"]
        assert isinstance(sim, SimulationPage)
        sim.prefill(kind, **values)

    def _on_close(self) -> None:
        for page in self.pages.values():
            page.on_hide()
        self.destroy()


def main() -> None:
    parser = argparse.ArgumentParser(description="PriceTree — BST product price manager")
    parser.add_argument("--csv", type=Path, default=None, help="CSV kerja (default: dataset/products.csv)")
    args = parser.parse_args()
    PriceTreeApp(args.csv).mainloop()


if __name__ == "__main__":
    main()
