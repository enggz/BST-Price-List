"""Widget dan tema Tkinter yang dipakai bersama oleh seluruh halaman PriceTree.

Berisi tema ttk, kartu statistik, widget ``TreeCanvas`` (Matplotlib di dalam
Tkinter melalui ``FigureCanvasTkAgg`` dengan scroll dan zoom), dialog produk,
dan tabel produk. Tidak ada logika BST di sini.
"""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox, ttk
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from bst import DuplicateProductIDError, InvalidRangeError, SnapshotNode
from product import PriceTreeError, Product, ValidationError, format_rupiah
from visualizer import BACKGROUND, LEGEND_ITEMS, ROLE_COLORS, node_boxes, render_tree

# ----------------------------------------------------------------------- tema
COLORS = {
    "bg": "#F3F5F9",
    "card": "#FFFFFF",
    "sidebar": "#18233A",
    "sidebar_hover": "#24324F",
    "sidebar_active": "#2F6FED",
    "text": "#1F2937",
    "muted": "#6B7280",
    "border": "#DDE2EB",
    "accent": "#2F6FED",
    "accent_dark": "#1F57C7",
    "ok": "#1E9E5A",
    "warn": "#D97706",
    "error": "#D64545",
}


def pick_font_family(root: tk.Misc) -> str:
    available = set(tkfont.families(root))
    for name in ("Segoe UI", "SF Pro Text", "Helvetica Neue", "Inter", "Roboto",
                 "Ubuntu", "DejaVu Sans", "Arial"):
        if name in available:
            return name
    return "TkDefaultFont"


def apply_theme(root: tk.Misc) -> str:
    """Pasang tema ttk (basis 'clam') dan kembalikan nama font utama."""
    family = pick_font_family(root)
    style = ttk.Style(root)
    style.theme_use("clam")
    base = (family, 10)
    root.option_add("*Font", base)
    root.configure(background=COLORS["bg"])

    style.configure(".", font=base, background=COLORS["bg"], foreground=COLORS["text"])
    style.configure("TFrame", background=COLORS["bg"])
    style.configure("Card.TFrame", background=COLORS["card"], relief="solid",
                    borderwidth=1, bordercolor=COLORS["border"])
    style.configure("Plain.TFrame", background=COLORS["card"])
    style.configure("Sidebar.TFrame", background=COLORS["sidebar"])
    style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["text"])
    style.configure("Card.TLabel", background=COLORS["card"])
    style.configure("Title.TLabel", font=(family, 20, "bold"), background=COLORS["bg"])
    style.configure("Heading.TLabel", font=(family, 13, "bold"), background=COLORS["card"])
    style.configure("Sub.TLabel", foreground=COLORS["muted"], background=COLORS["bg"])
    style.configure("CardSub.TLabel", foreground=COLORS["muted"], background=COLORS["card"])
    style.configure("StatValue.TLabel", font=(family, 18, "bold"), background=COLORS["card"],
                    foreground=COLORS["accent_dark"])
    style.configure("StatName.TLabel", font=(family, 9), foreground=COLORS["muted"],
                    background=COLORS["card"])
    style.configure("Brand.TLabel", font=(family, 17, "bold"), foreground="#FFFFFF",
                    background=COLORS["sidebar"])
    style.configure("BrandSub.TLabel", font=(family, 8), foreground="#9FB0CE",
                    background=COLORS["sidebar"])
    style.configure("Ok.TLabel", foreground=COLORS["ok"], background=COLORS["card"],
                    font=(family, 10, "bold"))
    style.configure("Warn.TLabel", foreground=COLORS["warn"], background=COLORS["card"],
                    font=(family, 10, "bold"))
    style.configure("Err.TLabel", foreground=COLORS["error"], background=COLORS["card"],
                    font=(family, 10, "bold"))
    style.configure("Step.TLabel", font=(family, 11), background=COLORS["card"],
                    foreground=COLORS["text"])

    style.configure("TButton", padding=(12, 6), background="#E7EBF3", foreground=COLORS["text"],
                    borderwidth=0, focusthickness=0)
    style.map("TButton", background=[("active", "#D6DDEB"), ("disabled", "#EEF0F5")],
              foreground=[("disabled", "#A0A7B5")])
    style.configure("Accent.TButton", background=COLORS["accent"], foreground="#FFFFFF")
    style.map("Accent.TButton", background=[("active", COLORS["accent_dark"]),
                                            ("disabled", "#A9C0F3")],
              foreground=[("disabled", "#FFFFFF")])
    style.configure("Danger.TButton", background="#FBE4E4", foreground=COLORS["error"])
    style.map("Danger.TButton", background=[("active", "#F5CACA")])

    style.configure("Nav.TButton", background=COLORS["sidebar"], foreground="#D5DEF0",
                    anchor="w", padding=(18, 11), font=(family, 10))
    style.map("Nav.TButton", background=[("active", COLORS["sidebar_hover"])])
    style.configure("NavActive.TButton", background=COLORS["sidebar_active"],
                    foreground="#FFFFFF", anchor="w", padding=(18, 11), font=(family, 10, "bold"))
    style.map("NavActive.TButton", background=[("active", COLORS["sidebar_active"])])

    style.configure("TEntry", padding=6, fieldbackground="#FFFFFF")
    style.configure("TCombobox", padding=5, fieldbackground="#FFFFFF")
    style.configure("Treeview", rowheight=28, background="#FFFFFF", fieldbackground="#FFFFFF",
                    foreground=COLORS["text"], borderwidth=0)
    style.configure("Treeview.Heading", font=(family, 10, "bold"), background="#EEF1F7",
                    foreground=COLORS["text"], padding=(8, 7), relief="flat")
    style.map("Treeview", background=[("selected", "#CFE0FF")],
              foreground=[("selected", COLORS["text"])])
    style.configure("TSeparator", background=COLORS["border"])
    style.configure("TScale", background=COLORS["card"])
    return family


# ----------------------------------------------------------------- util kecil
def card(parent: tk.Misc, **kwargs) -> ttk.Frame:
    return ttk.Frame(parent, style="Card.TFrame", padding=kwargs.pop("padding", 14), **kwargs)


def report_error(exc: BaseException, parent: Optional[tk.Misc] = None) -> None:
    """Tampilkan galat domain: input salah = peringatan, kegagalan lain = error."""
    if isinstance(exc, (ValidationError, InvalidRangeError, DuplicateProductIDError)):
        messagebox.showwarning("Input tidak valid", str(exc), parent=parent)
    else:
        messagebox.showerror("Terjadi kesalahan", str(exc), parent=parent)


def money(value: Optional[int]) -> str:
    return "-" if value is None else format_rupiah(value)


class StatCard(ttk.Frame):
    """Kartu angka statistik untuk dashboard."""

    def __init__(self, master: tk.Misc, title: str) -> None:
        super().__init__(master, style="Card.TFrame", padding=(16, 12))
        self._value = tk.StringVar(value="-")
        ttk.Label(self, text=title, style="StatName.TLabel").pack(anchor="w")
        ttk.Label(self, textvariable=self._value, style="StatValue.TLabel").pack(anchor="w", pady=(4, 0))

    def set(self, value: str) -> None:
        self._value.set(value)


class Legend(ttk.Frame):
    """Legenda warna node (widget Tk agar tidak ikut ter-scroll)."""

    def __init__(self, master: tk.Misc, roles: Optional[Sequence[str]] = None,
                 background: str = COLORS["card"]) -> None:
        super().__init__(master, style="Plain.TFrame")
        items = [(r, l) for r, l in LEGEND_ITEMS if not roles or r in roles]
        per_row = 4 if len(items) > 4 else max(len(items), 1)
        family = pick_font_family(self)
        for index, (role, label) in enumerate(items):
            box = tk.Frame(self, background=background)
            box.grid(row=index // per_row, column=index % per_row, sticky="w", padx=(0, 14), pady=1)
            swatch = tk.Canvas(box, width=14, height=14, highlightthickness=0, background=background)
            swatch.create_rectangle(1, 1, 13, 13, fill=ROLE_COLORS[role][0], outline="#5B667A")
            swatch.pack(side="left")
            tk.Label(box, text=label, background=background, foreground=COLORS["muted"],
                     font=(family, 9)).pack(side="left", padx=(4, 0))


# ---------------------------------------------------------------- TreeCanvas
class _FixedSizeCanvas(FigureCanvasTkAgg):
    """FigureCanvasTkAgg dengan ukuran dan DPI yang dikendalikan ``TreeCanvas``."""

    def _update_device_pixel_ratio(self, event=None):  # noqa: D401 - nonaktifkan penyesuaian DPI otomatis
        return False


class TreeCanvas(ttk.Frame):
    """Tampilan pohon BST: Matplotlib di dalam Tk dengan scroll, zoom, dan mode fit.

    Gambar digambar dalam satuan inci; zoom mengubah DPI sehingga teks dan node
    membesar/mengecil bersamaan. Pohon besar dapat di-scroll (bar + drag mouse
    + roda mouse; Ctrl + roda = zoom).
    """

    MAX_PIXELS = 24_000_000
    MIN_DPI, MAX_DPI = 12.0, 220.0

    def __init__(self, master: tk.Misc, controls: bool = True, min_height: int = 260,
                 lookup: Optional[Callable[[int], Optional[Tuple[List[Product], str]]]] = None) -> None:
        super().__init__(master, style="Plain.TFrame")
        # lookup(harga) -> (daftar produk, catatan) atau None; dipakai saat node diklik
        self.lookup = lookup
        self._boxes: List[Tuple[int, float, float, float, float]] = []
        self._info: Optional["NodeInfoDialog"] = None
        self._root_snapshot: Optional[SnapshotNode] = None
        self._states: Dict[int, str] = {}
        self._labels: Dict[int, int] = {}
        self.fit = tk.BooleanVar(value=True)
        self.label_mode = tk.StringVar(value="auto")
        self._zoom = 1.0
        self._redraw_job: Optional[str] = None
        self._last_viewport = (0, 0)

        if controls:
            bar = ttk.Frame(self, style="Plain.TFrame")
            bar.pack(fill="x", pady=(0, 6))
            ttk.Button(bar, text="−", width=3, command=lambda: self.zoom_by(1 / 1.25)).pack(side="left")
            ttk.Button(bar, text="+", width=3, command=lambda: self.zoom_by(1.25)).pack(side="left", padx=4)
            ttk.Checkbutton(bar, text="Sesuaikan jendela", variable=self.fit,
                            command=self.redraw).pack(side="left", padx=(8, 12))
            ttk.Label(bar, text="Label:", style="Card.TLabel").pack(side="left")
            combo = ttk.Combobox(bar, state="readonly", width=12, textvariable=self.label_mode,
                                 values=("auto", "full", "short"))
            combo.pack(side="left", padx=6)
            combo.bind("<<ComboboxSelected>>", lambda _e: self.redraw())
            self.zoom_label = ttk.Label(bar, text="", style="CardSub.TLabel")
            self.zoom_label.pack(side="right")
        else:
            self.zoom_label = None

        holder = ttk.Frame(self, style="Plain.TFrame")
        holder.pack(fill="both", expand=True)
        holder.rowconfigure(0, weight=1)
        holder.columnconfigure(0, weight=1)
        self.viewport = tk.Canvas(holder, background=BACKGROUND, highlightthickness=1,
                                  highlightbackground=COLORS["border"], height=min_height)
        self.viewport.grid(row=0, column=0, sticky="nsew")
        vbar = ttk.Scrollbar(holder, orient="vertical", command=self.viewport.yview)
        hbar = ttk.Scrollbar(holder, orient="horizontal", command=self.viewport.xview)
        vbar.grid(row=0, column=1, sticky="ns")
        hbar.grid(row=1, column=0, sticky="ew")
        self.viewport.configure(xscrollcommand=hbar.set, yscrollcommand=vbar.set)

        self.figure = Figure(facecolor=BACKGROUND)
        self.figure.set_dpi(100)
        self.mpl = _FixedSizeCanvas(self.figure, master=self.viewport)
        self._widget = self.mpl.get_tk_widget()
        self._window = self.viewport.create_window(0, 0, window=self._widget, anchor="nw")
        self.mpl.mpl_connect("button_press_event", self._on_click)
        self.mpl.mpl_connect("motion_notify_event", self._on_motion)

        self.viewport.bind("<Configure>", self._on_viewport_resize)
        self.viewport.bind("<ButtonPress-1>", lambda e: self.viewport.scan_mark(e.x, e.y))
        self.viewport.bind("<B1-Motion>", lambda e: self.viewport.scan_dragto(e.x, e.y, gain=1))
        for widget in (self.viewport, self._widget):
            widget.bind("<MouseWheel>", self._on_wheel)
            widget.bind("<Button-4>", self._on_wheel)
            widget.bind("<Button-5>", self._on_wheel)
            widget.bind("<Shift-MouseWheel>", self._on_shift_wheel)

    # ---------------------------------------------------------------- API
    def show(self, root: Optional[SnapshotNode], states: Optional[Dict[int, str]] = None,
             labels: Optional[Dict[int, int]] = None) -> None:
        """Tampilkan snapshot pohon dengan pewarnaan ``states`` dan nomor urut ``labels``."""
        self._root_snapshot = root
        self._states = dict(states or {})
        self._labels = dict(labels or {})
        self.redraw()

    def zoom_by(self, factor: float) -> None:
        self.fit.set(False)
        self._zoom = max(0.15, min(4.0, self._zoom * factor))
        self.redraw()

    # ------------------------------------------------------------ internals
    def _ui_scale(self) -> float:
        try:
            return max(1.0, min(2.5, self.winfo_fpixels("1i") / 96.0))
        except tk.TclError:
            return 1.0

    def redraw(self) -> None:
        metrics = render_tree(self.figure, self._root_snapshot, self._states, self._labels,
                              self.label_mode.get())
        vw = max(self.viewport.winfo_width(), 300)
        vh = max(self.viewport.winfo_height(), 200)
        base = 100.0 * self._ui_scale()
        if self.fit.get():
            dpi = min(vw / metrics.width_in, vh / metrics.height_in, base * 1.15)
        else:
            dpi = base * self._zoom
        dpi = min(dpi, (self.MAX_PIXELS / (metrics.width_in * metrics.height_in)) ** 0.5)
        dpi = max(self.MIN_DPI, min(self.MAX_DPI, dpi))
        self.figure.set_dpi(dpi)
        width_px = max(1, int(round(metrics.width_in * dpi)))
        height_px = max(1, int(round(metrics.height_in * dpi)))
        if self.fit.get():          # pusatkan gambar bila lebih kecil dari area tampil
            width_px_box = max(width_px, vw - 4)
            height_px_box = max(height_px, vh - 4)
        else:
            width_px_box, height_px_box = width_px, height_px
        self._widget.configure(width=width_px, height=height_px)
        x = max(0, (width_px_box - width_px) // 2)
        self.viewport.coords(self._window, x, 0)
        self.viewport.itemconfigure(self._window, width=width_px, height=height_px)
        self.viewport.configure(scrollregion=(0, 0, width_px_box, height_px_box))
        self.mpl._resize_figure_for_canvas_size(width_px, height_px)
        self.mpl.draw()
        self._boxes = node_boxes(self._root_snapshot, self.label_mode.get())
        if self.zoom_label is not None:
            shown = dpi / base
            note = " (pohon sangat besar: dibatasi)" if dpi < base * self._zoom - 0.5 and not self.fit.get() else ""
            self.zoom_label.configure(
                text=f"{metrics.count} node · zoom {shown * 100:.0f}%{note}" if metrics.count
                else "pohon kosong")

    def _node_at(self, event) -> Optional[int]:
        """Harga node yang berada di bawah kursor (koordinat data = inci), atau None."""
        if event.inaxes is None or event.xdata is None or event.ydata is None:
            return None
        for price, cx, cy, bw, bh in self._boxes:
            if abs(event.xdata - cx) <= bw / 2 and abs(event.ydata - cy) <= bh / 2:
                return price
        return None

    def _on_motion(self, event) -> None:
        if self.lookup is None:
            return
        self._widget.configure(cursor="hand2" if self._node_at(event) is not None else "")

    def _on_click(self, event) -> None:
        if self.lookup is None or getattr(event, "button", 1) != 1:
            return
        price = self._node_at(event)
        if price is None:
            return
        found = self.lookup(price)
        if self._info is not None and self._info.winfo_exists():
            self._info.destroy()
        products, note = found if found else ([], "Node ini tidak ada pada data saat ini.")
        self._info = NodeInfoDialog(self, price, products, note)

    def _on_viewport_resize(self, event: tk.Event) -> None:
        if not self.fit.get():
            return
        size = (event.width, event.height)
        if size == self._last_viewport:
            return
        self._last_viewport = size
        if self._redraw_job is not None:
            self.after_cancel(self._redraw_job)
        self._redraw_job = self.after(120, self._deferred_redraw)

    def _deferred_redraw(self) -> None:
        self._redraw_job = None
        self.redraw()

    def _on_wheel(self, event: tk.Event) -> str:
        delta = getattr(event, "delta", 0)
        up = event.num == 4 or delta > 0
        if event.state & 0x4:       # Ctrl + roda = zoom
            self.zoom_by(1.12 if up else 1 / 1.12)
        else:
            self.viewport.yview_scroll(-1 if up else 1, "units")
        return "break"

    def _on_shift_wheel(self, event: tk.Event) -> str:
        self.viewport.xview_scroll(-1 if event.delta > 0 else 1, "units")
        return "break"

    def destroy(self) -> None:
        if self._redraw_job is not None:
            try:
                self.after_cancel(self._redraw_job)
            except tk.TclError:
                pass
        super().destroy()


# ------------------------------------------------------------- tabel produk
class ProductTable(ttk.Frame):
    """Treeview produk dengan scrollbar. Kolom: ID, Nama, Kategori, Harga, Stok."""

    COLUMNS = (("product_id", "Product ID", 84, "w"), ("name", "Product Name", 150, "w"),
               ("category", "Category", 96, "w"), ("price", "Price", 104, "e"),
               ("stock", "Stock", 52, "e"))

    def __init__(self, master: tk.Misc, height: int = 12,
                 on_select: Optional[Callable[[], None]] = None) -> None:
        super().__init__(master, style="Plain.TFrame")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(self, columns=[c[0] for c in self.COLUMNS], show="headings",
                                 height=height, selectmode="browse")
        for key, title, width, anchor in self.COLUMNS:
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, minwidth=40, anchor=anchor, stretch=key == "name")
        scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.tag_configure("odd", background="#F8FAFD")
        if on_select:
            self.tree.bind("<<TreeviewSelect>>", lambda _e: on_select())

    def set_products(self, products: Iterable[Product]) -> None:
        self.tree.delete(*self.tree.get_children())
        for index, p in enumerate(products):
            self.tree.insert("", "end", iid=p.product_id,
                             values=(p.product_id, p.name, p.category, format_rupiah(p.price), p.stock),
                             tags=("odd",) if index % 2 else ())

    def selected_id(self) -> Optional[str]:
        selection = self.tree.selection()
        return selection[0] if selection else None

    def select(self, product_id: str) -> None:
        if self.tree.exists(product_id):
            self.tree.selection_set(product_id)
            self.tree.see(product_id)


# -------------------------------------------------------------- dialog produk
class ProductDialog(tk.Toplevel):
    """Dialog modal tambah/ubah produk. ``on_submit`` melempar PriceTreeError bila gagal."""

    def __init__(self, master: tk.Misc, title: str, categories: Sequence[str],
                 on_submit: Callable[[Dict[str, str]], None],
                 product: Optional[Product] = None) -> None:
        super().__init__(master)
        self.title(title)
        self.configure(background=COLORS["card"], padx=22, pady=18)
        self.resizable(False, False)
        self.transient(master.winfo_toplevel())
        self._on_submit = on_submit
        editing = product is not None
        self.vars = {
            "product_id": tk.StringVar(value=product.product_id if product else ""),
            "name": tk.StringVar(value=product.name if product else ""),
            "category": tk.StringVar(value=product.category if product else ""),
            "price": tk.StringVar(value=str(product.price) if product else ""),
            "stock": tk.StringVar(value=str(product.stock) if product else ""),
        }
        ttk.Label(self, text=title, style="Heading.TLabel").grid(row=0, column=0, columnspan=2,
                                                                 sticky="w", pady=(0, 12))
        rows = (("Product ID", "product_id"), ("Product Name", "name"), ("Category", "category"),
                ("Price (Rp)", "price"), ("Stock", "stock"))
        first_entry = None
        for i, (label, key) in enumerate(rows, start=1):
            ttk.Label(self, text=label, style="Card.TLabel").grid(row=i, column=0, sticky="w",
                                                                  pady=5, padx=(0, 14))
            if key == "category":
                widget: tk.Widget = ttk.Combobox(self, textvariable=self.vars[key], width=28,
                                                 values=list(categories))
            else:
                widget = ttk.Entry(self, textvariable=self.vars[key], width=30)
            if key == "product_id" and editing:
                widget.configure(state="disabled")
            elif first_entry is None:
                first_entry = widget
            widget.grid(row=i, column=1, sticky="ew", pady=5)
        hint = ("Mengubah harga memindahkan produk di BST (hapus key lama, sisipkan key baru)."
                if editing else "Harga adalah key BST. Product ID harus unik.")
        ttk.Label(self, text=hint, style="CardSub.TLabel", wraplength=340).grid(
            row=6, column=0, columnspan=2, sticky="w", pady=(8, 12))
        buttons = ttk.Frame(self, style="Plain.TFrame")
        buttons.grid(row=7, column=0, columnspan=2, sticky="e")
        ttk.Button(buttons, text="Batal", command=self.destroy).pack(side="right")
        ttk.Button(buttons, text="Simpan", style="Accent.TButton",
                   command=self._submit).pack(side="right", padx=(0, 8))
        self.bind("<Return>", lambda _e: self._submit())
        self.bind("<Escape>", lambda _e: self.destroy())
        self.update_idletasks()
        self.grab_set()
        if first_entry is not None:
            first_entry.focus_set()

    def _submit(self) -> None:
        values = {k: v.get() for k, v in self.vars.items()}
        try:
            self._on_submit(values)
        except PriceTreeError as exc:
            report_error(exc, self)
            return
        self.destroy()


# ------------------------------------------------------- info node (klik pohon)
class NodeInfoDialog(tk.Toplevel):
    """Jendela kecil berisi daftar produk pada satu node harga (muncul saat node diklik)."""

    def __init__(self, master: tk.Misc, price: int, products: Sequence[Product], note: str = "") -> None:
        super().__init__(master)
        self.title(f"Node {format_rupiah(price)}")
        self.configure(background=COLORS["card"], padx=18, pady=14)
        self.transient(master.winfo_toplevel())
        ttk.Label(self, text=f"Harga {format_rupiah(price)}", style="Heading.TLabel").pack(anchor="w")
        count = len(products)
        summary = (f"{count} produk pada node ini" if count else "Tidak ada produk")
        if count > 1:
            summary += " (harga sama berbagi satu node)"
        ttk.Label(self, text=summary, style="CardSub.TLabel").pack(anchor="w", pady=(2, 8))
        table = ProductTable(self, height=max(2, min(count, 8)))
        for key, width in (("product_id", 90), ("name", 210), ("category", 120), ("price", 120), ("stock", 60)):
            table.tree.column(key, width=width)
        table.pack(fill="both", expand=True)
        table.set_products(products)
        if note:
            ttk.Label(self, text=note, style="CardSub.TLabel", wraplength=480,
                      justify="left").pack(anchor="w", pady=(8, 0))
        ttk.Button(self, text="Tutup", command=self.destroy).pack(anchor="e", pady=(10, 0))
        self.bind("<Escape>", lambda _e: self.destroy())
        self.update_idletasks()
        top = master.winfo_toplevel()
        x = top.winfo_rootx() + max(20, (top.winfo_width() - self.winfo_reqwidth()) // 2)
        y = top.winfo_rooty() + max(20, (top.winfo_height() - self.winfo_reqheight()) // 3)
        self.geometry(f"+{x}+{y}")
        self.focus_set()
