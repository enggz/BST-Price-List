"""Halaman-halaman GUI PriceTree. Seluruh logika data berada di ``controller``/``bst``."""
from __future__ import annotations

import sys
import tkinter as tk
import traceback
from functools import wraps
from tkinter import filedialog, messagebox, ttk
from typing import Any, Callable, Dict, List, Optional

from bst import OperationResult, Step
from controller import PriceTreeController
from gui_widgets import (COLORS, Legend, ProductDialog, ProductTable, StatCard, TreeCanvas, card,
                         money, report_error)
from product import PriceTreeError, format_rupiah


def guarded(func: Callable) -> Callable:
    """Dekorator handler tombol: galat domain -> dialog; galat tak terduga tidak membuat aplikasi crash."""

    @wraps(func)
    def wrapper(self, *args, **kwargs):
        try:
            return func(self, *args, **kwargs)
        except PriceTreeError as exc:
            report_error(exc, self)
        except Exception as exc:  # noqa: BLE001 - jaring pengaman terakhir untuk GUI
            traceback.print_exc(file=sys.stderr)
            messagebox.showerror("Kesalahan tak terduga", f"{type(exc).__name__}: {exc}", parent=self)
        return None

    return wrapper


class Page(ttk.Frame):
    """Basis halaman: menyimpan referensi ke app dan controller."""

    title = ""
    subtitle = ""

    def __init__(self, master: tk.Misc, app: "Any") -> None:
        super().__init__(master, padding=(26, 20, 26, 16))
        self.app = app
        self.ctrl: PriceTreeController = app.ctrl
        self.dirty = True
        head = ttk.Frame(self)
        head.pack(fill="x", pady=(0, 14))
        ttk.Label(head, text=self.title, style="Title.TLabel").pack(anchor="w")
        if self.subtitle:
            ttk.Label(head, text=self.subtitle, style="Sub.TLabel", wraplength=900,
                      justify="left").pack(anchor="w", pady=(2, 0))

    def new_canvas(self, parent: tk.Misc, **kwargs: Any) -> TreeCanvas:
        """TreeCanvas yang menampilkan daftar produk saat sebuah node diklik."""
        return TreeCanvas(parent, lookup=self.lookup_node, **kwargs)

    def lookup_node(self, price: int):
        """Produk pada node ``price`` di data saat ini: (produk, catatan) atau None."""
        node = self.ctrl.tree.find_node(price)
        if node is None:
            return None
        depth = self.ctrl.tree.depth(price)
        left = format_rupiah(node.left.price) if node.left else "-"
        right = format_rupiah(node.right.price) if node.right else "-"
        return list(node.products), f"Kedalaman {depth} · anak kiri: {left} · anak kanan: {right}"

    def refresh(self) -> None:  # diganti subclass
        self.dirty = False

    def on_hide(self) -> None:  # diganti subclass bila perlu
        pass


def _tree_states_for_search(res: OperationResult) -> Dict[int, str]:
    states = {p: "visited" for p in res.path}
    if res.ok and res.path:
        states[res.path[-1]] = "target"
    return states


# ---------------------------------------------------------------- Dashboard
class DashboardPage(Page):
    title = "PriceTree"
    subtitle = "Interactive Product Price Management and Search System"

    def __init__(self, master: tk.Misc, app: Any) -> None:
        super().__init__(master, app)
        grid = ttk.Frame(self)
        grid.pack(fill="x")
        names = [("products", "Total Produk"), ("nodes", "Unique Price Nodes"),
                 ("min", "Harga Minimum"), ("max", "Harga Maksimum"),
                 ("height", "Tinggi Tree"), ("status", "Status Sistem")]
        self.cards: Dict[str, StatCard] = {}
        for i, (key, label) in enumerate(names):
            c = StatCard(grid, label)
            c.grid(row=i // 3, column=i % 3, sticky="nsew", padx=(0 if i % 3 == 0 else 8, 0),
                   pady=(0 if i < 3 else 8, 0))
            self.cards[key] = c
        for col in range(3):
            grid.columnconfigure(col, weight=1, uniform="stat")

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, pady=(14, 0))
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        preview = card(body)
        preview.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        ttk.Label(preview, text="Pratinjau Struktur BST", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(preview, text="Posisi node: kiri = harga lebih kecil, kanan = harga lebih besar.",
                  style="CardSub.TLabel").pack(anchor="w", pady=(0, 8))
        self.canvas = self.new_canvas(preview, controls=False, min_height=220)
        self.canvas.pack(fill="both", expand=True)
        Legend(preview, roles=("root",)).pack(anchor="w", pady=(8, 0))

        info = card(body)
        info.grid(row=0, column=1, sticky="nsew")
        ttk.Label(info, text="Ringkasan Sistem", style="Heading.TLabel").pack(anchor="w")
        self.info_var = tk.StringVar()
        ttk.Label(info, textvariable=self.info_var, style="Step.TLabel", wraplength=250,
                  justify="left").pack(anchor="w", pady=(10, 0))
        self.valid_label = ttk.Label(info, text="", style="Ok.TLabel")
        self.valid_label.pack(anchor="w", pady=(12, 0))

    def refresh(self) -> None:
        stats = self.ctrl.stats()
        self.cards["products"].set(str(stats["products"]))
        self.cards["nodes"].set(str(stats["nodes"]))
        self.cards["min"].set(money(stats["min_price"]))
        self.cards["max"].set(money(stats["max_price"]))
        self.cards["height"].set("-" if stats["height"] < 0 else str(stats["height"]))
        self.cards["status"].set("Aktif" if stats["products"] else "Kosong")
        shared = stats["products"] - stats["nodes"]
        self.info_var.set(
            f"Leaf node: {stats['leaves']}\n"
            f"Produk berharga sama (berbagi node): {shared}\n"
            f"Penyimpanan: {self.ctrl.csv_path.name}\n\n"
            f"Aktivitas terakhir:\n{self.ctrl.status}")
        if stats["valid"]:
            self.valid_label.configure(text="✓ Struktur BST valid", style="Ok.TLabel")
        else:
            self.valid_label.configure(text="✗ Struktur BST tidak valid", style="Err.TLabel")
        self.canvas.show(self.ctrl.tree.snapshot())
        self.dirty = False


# ----------------------------------------------------------------- Products
class ProductsPage(Page):
    title = "Product Management"
    subtitle = "Kelola produk. Setiap perubahan langsung memperbarui BST, tabel, dan file CSV."

    def __init__(self, master: tk.Misc, app: Any) -> None:
        super().__init__(master, app)
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 10))
        ttk.Button(bar, text="＋ Add Product", style="Accent.TButton", command=self.add).pack(side="left")
        ttk.Button(bar, text="Edit Product", command=self.edit).pack(side="left", padx=6)
        ttk.Button(bar, text="Delete Product", style="Danger.TButton", command=self.delete).pack(side="left")
        ttk.Button(bar, text="Export CSV", command=self.export_csv).pack(side="right")
        ttk.Button(bar, text="Import CSV", command=self.import_csv).pack(side="right", padx=6)
        ttk.Button(bar, text="Refresh Data", command=self.reload).pack(side="right")

        holder = card(self, padding=6)
        holder.pack(fill="both", expand=True)
        holder.rowconfigure(0, weight=1)
        holder.columnconfigure(0, weight=1)
        self.table = ProductTable(holder, height=16)
        self.table.grid(row=0, column=0, sticky="nsew")
        self.table.tree.bind("<Double-1>", lambda _e: self.edit())
        self.count_var = tk.StringVar()
        ttk.Label(self, textvariable=self.count_var, style="Sub.TLabel").pack(anchor="w", pady=(8, 0))

    def refresh(self) -> None:
        products = self.ctrl.tree.all_products()
        selected = self.table.selected_id()
        self.table.set_products(products)
        if selected:
            self.table.select(selected)
        if products:
            nodes = self.ctrl.tree.count_nodes()
            self.count_var.set(f"{len(products)} produk · {nodes} node harga unik · "
                               "diurutkan menaik berdasarkan harga (traversal inorder BST)")
        else:
            self.count_var.set("Dataset kosong. Tambahkan produk atau import CSV.")
        self.dirty = False

    def _categories(self) -> List[str]:
        return sorted({p.category for p in self.ctrl.tree.all_products()})

    @guarded
    def add(self) -> None:
        def submit(v: Dict[str, str]) -> None:
            self.ctrl.add_product(v["product_id"], v["name"], v["category"], v["price"], v["stock"])
            self.app.after_change(f"Produk {v['product_id'].strip()} ditambahkan.")
            self.table.select(v["product_id"].strip())

        ProductDialog(self, "Tambah Produk", self._categories(), submit)

    @guarded
    def edit(self) -> None:
        pid = self.table.selected_id()
        if not pid:
            messagebox.showwarning("Belum ada pilihan", "Pilih produk pada tabel terlebih dahulu.", parent=self)
            return
        product = self.ctrl.tree.get_product(pid)
        if product is None:
            messagebox.showerror("Tidak ditemukan", f"Product ID '{pid}' tidak ditemukan.", parent=self)
            self.app.refresh_all()
            return

        def submit(v: Dict[str, str]) -> None:
            self.ctrl.edit_product(pid, name=v["name"], category=v["category"],
                                   price=v["price"], stock=v["stock"])
            self.app.after_change(f"Produk {pid} diperbarui.")
            self.table.select(pid)

        ProductDialog(self, f"Ubah Produk {pid}", self._categories(), submit, product)

    @guarded
    def delete(self) -> None:
        pid = self.table.selected_id()
        if not pid:
            messagebox.showwarning("Belum ada pilihan", "Pilih produk yang akan dihapus.", parent=self)
            return
        if not messagebox.askyesno("Konfirmasi hapus", f"Hapus produk {pid}?", parent=self):
            return
        result = self.ctrl.delete_product(pid)
        self.app.after_change(result.message)

    @guarded
    def reload(self) -> None:
        count = self.ctrl.reload_from_csv()
        self.app.after_change(f"Data dimuat ulang dari CSV ({count} produk).")

    @guarded
    def import_csv(self) -> None:
        path = filedialog.askopenfilename(parent=self, title="Import CSV",
                                          filetypes=[("CSV", "*.csv"), ("Semua file", "*.*")])
        if not path:
            return
        if self.ctrl.tree.count_products() and not messagebox.askyesno(
                "Ganti data", "Import akan MENGGANTI seluruh data saat ini. Lanjutkan?", parent=self):
            return
        count = self.ctrl.import_csv(path)
        self.app.after_change(f"Import CSV berhasil ({count} produk).")
        messagebox.showinfo("Import berhasil", f"{count} produk dimasukkan ke BST.", parent=self)

    @guarded
    def export_csv(self) -> None:
        if not self.ctrl.tree.count_products():
            messagebox.showwarning("Dataset kosong", "Tidak ada data untuk diekspor.", parent=self)
            return
        path = filedialog.asksaveasfilename(parent=self, title="Export CSV", defaultextension=".csv",
                                            filetypes=[("CSV", "*.csv")], initialfile="products_export.csv")
        if not path:
            return
        count = self.ctrl.export_csv(path)
        self.app.set_status(f"Ekspor {count} produk ke {path}")
        messagebox.showinfo("Export berhasil", f"{count} produk disimpan ke:\n{path}", parent=self)


# ------------------------------------------------------------------- Search
class SearchPage(Page):
    title = "Search Module"
    subtitle = "Cari produk berdasarkan harga (memanfaatkan BST) atau Product ID (pemindaian linear)."

    def __init__(self, master: tk.Misc, app: Any) -> None:
        super().__init__(master, app)
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=2, minsize=380)
        body.columnconfigure(1, weight=3)
        body.rowconfigure(0, weight=1)
        left = ttk.Frame(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        price_card = card(left)
        price_card.pack(fill="x")
        ttk.Label(price_card, text="Cari Berdasarkan Harga", style="Heading.TLabel").pack(anchor="w")
        row = ttk.Frame(price_card, style="Plain.TFrame")
        row.pack(fill="x", pady=(10, 8))
        ttk.Label(row, text="Target Price (Rp)", style="Card.TLabel").pack(side="left")
        self.price_var = tk.StringVar()
        entry = ttk.Entry(row, textvariable=self.price_var, width=16)
        entry.pack(side="left", padx=8)
        entry.bind("<Return>", lambda _e: self.search_price())
        ttk.Button(row, text="Cari", style="Accent.TButton", command=self.search_price).pack(side="left")
        ttk.Button(row, text="Simulasi ▶", command=self.to_simulation).pack(side="left", padx=6)
        self.status_label = ttk.Label(price_card, text="Masukkan harga lalu tekan Cari.", style="CardSub.TLabel",
                                      wraplength=360, justify="left")
        self.status_label.pack(anchor="w")
        self.detail_var = tk.StringVar()
        ttk.Label(price_card, textvariable=self.detail_var, style="Card.TLabel", wraplength=360,
                  justify="left").pack(anchor="w", pady=(6, 8))
        self.results = ProductTable(price_card, height=5)
        self.results.pack(fill="x")

        id_card = card(left)
        id_card.pack(fill="x", pady=(12, 0))
        ttk.Label(id_card, text="Cari Berdasarkan Product ID", style="Heading.TLabel").pack(anchor="w")
        row2 = ttk.Frame(id_card, style="Plain.TFrame")
        row2.pack(fill="x", pady=(10, 6))
        ttk.Label(row2, text="Product ID", style="Card.TLabel").pack(side="left")
        self.id_var = tk.StringVar()
        id_entry = ttk.Entry(row2, textvariable=self.id_var, width=14)
        id_entry.pack(side="left", padx=8)
        id_entry.bind("<Return>", lambda _e: self.search_id())
        ttk.Button(row2, text="Cari ID", command=self.search_id).pack(side="left")
        self.id_result = tk.StringVar()
        ttk.Label(id_card, textvariable=self.id_result, style="Card.TLabel", wraplength=360,
                  justify="left").pack(anchor="w")
        ttk.Label(id_card, style="CardSub.TLabel", wraplength=360, justify="left",
                  text="Catatan: key BST adalah harga, sehingga pencarian ID tidak dapat memanfaatkan "
                       "pengurutan BST. Aplikasi memindai seluruh node (inorder), kompleksitas O(n).").pack(
            anchor="w", pady=(6, 0))

        right = card(body)
        right.grid(row=0, column=1, sticky="nsew")
        ttk.Label(right, text="Visualisasi Jalur Pencarian", style="Heading.TLabel").pack(anchor="w")
        self.canvas = self.new_canvas(right, controls=True)
        self.canvas.pack(fill="both", expand=True, pady=(8, 8))
        Legend(right, roles=("root", "visited", "target")).pack(anchor="w")

    def refresh(self) -> None:
        self.canvas.show(self.ctrl.tree.snapshot())
        self.results.set_products([])
        self.dirty = False

    def to_simulation(self) -> None:
        self.app.open_simulation("search", price=self.price_var.get())

    @guarded
    def search_price(self) -> None:
        res = self.ctrl.search_price(self.price_var.get())
        path_text = " → ".join(format_rupiah(p) for p in res.path) if res.path else "(pohon kosong)"
        self.detail_var.set(f"Perbandingan: {res.comparisons}\nSearch path: {path_text}")
        self.results.set_products(res.products)
        self.canvas.show(self.ctrl.tree.snapshot(), _tree_states_for_search(res))
        if res.ok:
            self.status_label.configure(text=f"✓ DITEMUKAN: {len(res.products)} produk.", style="Ok.TLabel")
        else:
            self.status_label.configure(text="✗ TIDAK DITEMUKAN.", style="Err.TLabel")
            messagebox.showinfo("Harga tidak ditemukan", res.message, parent=self)
        self.app.set_status(res.message)

    @guarded
    def search_id(self) -> None:
        found = self.ctrl.search_id(self.id_var.get())
        product = found["product"]
        if product is None:
            self.id_result.set(f"Tidak ditemukan setelah memeriksa {found['comparisons']} produk.")
            self.canvas.show(self.ctrl.tree.snapshot())
            messagebox.showwarning("Product ID tidak ditemukan",
                                   f"Product ID '{self.id_var.get().strip()}' tidak ada.", parent=self)
            return
        self.id_result.set(f"Ditemukan setelah {found['comparisons']} pemeriksaan (pemindaian linear):\n{product}")
        node_path = self.ctrl.search_price(product.price)
        self.canvas.show(self.ctrl.tree.snapshot(), _tree_states_for_search(node_path))
        self.results.set_products([product])


# -------------------------------------------------------------------- Range
class RangePage(Page):
    title = "Range Search Module"
    subtitle = "Temukan semua produk dengan harga di antara minimum dan maksimum (inklusif)."

    def __init__(self, master: tk.Misc, app: Any) -> None:
        super().__init__(master, app)
        form = card(self)
        form.pack(fill="x")
        row = ttk.Frame(form, style="Plain.TFrame")
        row.pack(fill="x")
        self.low_var, self.high_var = tk.StringVar(), tk.StringVar()
        ttk.Label(row, text="Minimum Price (Rp)", style="Card.TLabel").pack(side="left")
        ttk.Entry(row, textvariable=self.low_var, width=14).pack(side="left", padx=(8, 18))
        ttk.Label(row, text="Maximum Price (Rp)", style="Card.TLabel").pack(side="left")
        high = ttk.Entry(row, textvariable=self.high_var, width=14)
        high.pack(side="left", padx=(8, 18))
        high.bind("<Return>", lambda _e: self.search())
        ttk.Button(row, text="Cari Rentang", style="Accent.TButton", command=self.search).pack(side="left")
        ttk.Button(row, text="Simulasi ▶", command=self.to_simulation).pack(side="left", padx=6)
        self.summary = tk.StringVar(value="Masukkan rentang harga.")
        ttk.Label(form, textvariable=self.summary, style="Card.TLabel").pack(anchor="w", pady=(10, 0))

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, pady=(12, 0))
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)
        body.rowconfigure(0, weight=1)
        left = card(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        ttk.Label(left, text="Hasil", style="Heading.TLabel").pack(anchor="w", pady=(0, 8))
        self.table = ProductTable(left, height=14)
        self.table.pack(fill="both", expand=True)
        right = card(body)
        right.grid(row=0, column=1, sticky="nsew")
        ttk.Label(right, text="Visualisasi rentang harga",
                  style="Heading.TLabel").pack(anchor="w")
        self.canvas = self.new_canvas(right)
        self.canvas.pack(fill="both", expand=True, pady=(8, 8))
        Legend(right, roles=("root", "visited", "range")).pack(anchor="w")

    def refresh(self) -> None:
        self.canvas.show(self.ctrl.tree.snapshot())
        self.table.set_products([])
        self.dirty = False

    def to_simulation(self) -> None:
        self.app.open_simulation("range", low=self.low_var.get(), high=self.high_var.get())

    @guarded
    def search(self) -> None:
        res = self.ctrl.range_search(self.low_var.get(), self.high_var.get())
        self.table.set_products(res.products)
        states = {p: "visited" for p in res.path}
        states.update({n.price: "range" for n in res.nodes})
        self.canvas.show(self.ctrl.tree.snapshot(), states)
        self.summary.set(f"Total hasil: {len(res.products)} produk pada {len(res.nodes)} node harga · "
                         f"{res.comparisons} node diperiksa (dari {self.ctrl.tree.count_nodes()}).")
        self.app.set_status(res.message)
        if not res.products:
            messagebox.showinfo("Tidak ada hasil", "Tidak ada produk pada rentang harga tersebut.", parent=self)


# --------------------------------------------------------------- Tree view
class TreePage(Page):
    title = "Tree Visualization"
    subtitle = ("Layout hierarkis: root di atas, anak kiri di kiri parent, anak kanan di kanan parent. "
                "Scroll/drag untuk menggeser, Ctrl + roda mouse untuk zoom.")

    def __init__(self, master: tk.Misc, app: Any) -> None:
        super().__init__(master, app)
        holder = card(self)
        holder.pack(fill="both", expand=True)
        self.canvas = self.new_canvas(holder)
        self.canvas.pack(fill="both", expand=True)
        foot = ttk.Frame(holder, style="Plain.TFrame")
        foot.pack(fill="x", pady=(8, 0))
        Legend(foot, roles=("root",)).pack(side="left")
        ttk.Button(foot, text="Validasi BST", command=self.validate).pack(side="right")
        self.info = tk.StringVar()
        ttk.Label(foot, textvariable=self.info, style="CardSub.TLabel").pack(side="right", padx=14)

    def refresh(self) -> None:
        stats = self.ctrl.stats()
        self.canvas.show(self.ctrl.tree.snapshot())
        h = stats["height"]
        self.info.set(f"{stats['nodes']} node · {stats['products']} produk · tinggi {'-' if h < 0 else h} · "
                      f"{stats['leaves']} leaf · badge ×N = jumlah produk berharga sama")
        self.dirty = False

    @guarded
    def validate(self) -> None:
        problems = self.ctrl.tree.validation_errors()
        if problems:
            messagebox.showerror("BST tidak valid", "\n".join(problems[:8]), parent=self)
        else:
            messagebox.showinfo("BST valid", "Seluruh invarian BST terpenuhi:\n"
                                "kiri < parent < kanan, tiap node berisi produk berharga sama, "
                                "dan Product ID unik.", parent=self)


# ---------------------------------------------------------------- Traversal
class TraversalPage(Page):
    title = "Traversal Module"
    subtitle = "Tampilkan urutan kunjungan node. Geser slider untuk melihat kunjungan langkah demi langkah."
    ORDERS = (("Inorder (kiri, node, kanan)", "inorder"), ("Preorder (node, kiri, kanan)", "preorder"),
              ("Postorder (kiri, kanan, node)", "postorder"), ("Level Order (per tingkat)", "levelorder"))

    def __init__(self, master: tk.Misc, app: Any) -> None:
        super().__init__(master, app)
        top = card(self)
        top.pack(fill="x")
        row = ttk.Frame(top, style="Plain.TFrame")
        row.pack(fill="x")
        ttk.Label(row, text="Jenis traversal", style="Card.TLabel").pack(side="left")
        self.order_var = tk.StringVar(value=self.ORDERS[0][0])
        combo = ttk.Combobox(row, state="readonly", width=32, textvariable=self.order_var,
                             values=[o[0] for o in self.ORDERS])
        combo.pack(side="left", padx=10)
        combo.bind("<<ComboboxSelected>>", lambda _e: self.run())
        ttk.Button(row, text="Tampilkan", style="Accent.TButton", command=self.run).pack(side="left")
        self.seq_var = tk.StringVar()
        ttk.Label(top, textvariable=self.seq_var, style="Card.TLabel", wraplength=1000,
                  justify="left").pack(anchor="w", pady=(10, 4))
        slider_row = ttk.Frame(top, style="Plain.TFrame")
        slider_row.pack(fill="x")
        ttk.Label(slider_row, text="Kunjungan ke-", style="Card.TLabel").pack(side="left")
        self.step_var = tk.IntVar(value=0)
        self.scale = ttk.Scale(slider_row, from_=0, to=1, orient="horizontal", command=self._on_scale)
        self.scale.pack(side="left", fill="x", expand=True, padx=10)
        self.step_label = ttk.Label(slider_row, text="0 / 0", style="Card.TLabel", width=10)
        self.step_label.pack(side="left")

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, pady=(12, 0))
        body.columnconfigure(0, weight=2)
        body.columnconfigure(1, weight=3)
        body.rowconfigure(0, weight=1)
        left = card(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        ttk.Label(left, text="Tabel urutan kunjungan", style="Heading.TLabel").pack(anchor="w", pady=(0, 8))
        cols = ("no", "price", "count", "products")
        self.table = ttk.Treeview(left, columns=cols, show="headings", height=14)
        for key, title, width, anchor in (("no", "No", 45, "e"), ("price", "Harga (node)", 110, "e"),
                                          ("count", "Produk", 60, "e"), ("products", "Product ID", 200, "w")):
            self.table.heading(key, text=title)
            self.table.column(key, width=width, anchor=anchor, stretch=key == "products")
        scroll = ttk.Scrollbar(left, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.table.pack(side="left", fill="both", expand=True)
        self.table.tag_configure("odd", background="#F8FAFD")
        right = card(body)
        right.grid(row=0, column=1, sticky="nsew")
        ttk.Label(right, text="Nomor pada node = urutan kunjungan", style="Heading.TLabel").pack(anchor="w")
        self.canvas = self.new_canvas(right)
        self.canvas.pack(fill="both", expand=True, pady=(8, 8))
        Legend(right, roles=("root", "visited", "current")).pack(anchor="w")
        self._nodes: list = []
        self._updating = False

    def _order_key(self) -> str:
        return dict(self.ORDERS)[self.order_var.get()]

    def refresh(self) -> None:
        self.run()
        self.dirty = False

    @guarded
    def run(self) -> None:
        self._nodes = self.ctrl.traversal(self._order_key())
        self.table.delete(*self.table.get_children())
        for i, node in enumerate(self._nodes, start=1):
            ids = ", ".join(p.product_id for p in node.products)
            self.table.insert("", "end", iid=str(i), values=(i, format_rupiah(node.price), len(node.products), ids),
                              tags=("odd",) if i % 2 == 0 else ())
        n = len(self._nodes)
        if n:
            shown = " → ".join(format_rupiah(x.price) for x in self._nodes[:12])
            self.seq_var.set(f"Urutan ({n} node): {shown}{' → …' if n > 12 else ''}")
        else:
            self.seq_var.set("Pohon kosong: tidak ada node untuk ditelusuri.")
        self._updating = True
        self.scale.configure(to=max(n, 1))
        self.scale.set(n)
        self._updating = False
        self._show_upto(n)

    def _on_scale(self, value: str) -> None:
        if self._updating:
            return
        self._show_upto(int(round(float(value))))

    def _show_upto(self, k: int) -> None:
        n = len(self._nodes)
        k = max(0, min(k, n))
        states = {node.price: "visited" for node in self._nodes[:k]}
        if k:
            states[self._nodes[k - 1].price] = "current"
        labels = {node.price: i for i, node in enumerate(self._nodes[:k], start=1)}
        self.step_label.configure(text=f"{k} / {n}")
        self.canvas.show(self.ctrl.tree.snapshot(), states, labels)
        if k and self.table.exists(str(k)):
            self.table.selection_set(str(k))
            self.table.see(str(k))


# --------------------------------------------------------------- Simulation
class SimulationPage(Page):
    title = "Algorithm Simulation"
    subtitle = ("Langkah demi langkah dari algoritma BST yang sebenarnya. Insert/Delete dijalankan pada salinan "
                "pohon; data baru berubah setelah menekan “Terapkan ke Data”.")
    KINDS = (("Search (cari harga)", "search"), ("Insert (tambah produk)", "insert"),
             ("Delete (hapus produk)", "delete"), ("Range Search", "range"))
    FIELDS = {
        "search": (("price", "Target Price (Rp)"),),
        "insert": (("product_id", "Product ID"), ("name", "Product Name"), ("category", "Category"),
                   ("price", "Price (Rp)"), ("stock", "Stock")),
        "delete": (("product_id", "Product ID"),),
        "range": (("low", "Minimum Price (Rp)"), ("high", "Maximum Price (Rp)")),
    }

    def __init__(self, master: tk.Misc, app: Any) -> None:
        super().__init__(master, app)
        self.result: Optional[OperationResult] = None
        self.steps: List[Step] = []
        self.index = 0
        self.params: Dict[str, Any] = {}
        self.running_kind = "search"
        self._play_job: Optional[str] = None
        self.vars: Dict[str, tk.StringVar] = {k: tk.StringVar() for k in
                                              ("price", "product_id", "name", "category", "stock", "low", "high")}

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=0, minsize=350)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        left = card(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        ttk.Label(left, text="Pengaturan", style="Heading.TLabel").pack(anchor="w")
        self.kind_var = tk.StringVar(value=self.KINDS[0][0])
        combo = ttk.Combobox(left, state="readonly", textvariable=self.kind_var,
                             values=[k[0] for k in self.KINDS])
        combo.pack(fill="x", pady=(8, 8))
        combo.bind("<<ComboboxSelected>>", lambda _e: self._on_kind_change())
        self.form = ttk.Frame(left, style="Plain.TFrame")
        self.form.pack(fill="x")
        self.id_combo: Optional[ttk.Combobox] = None

        btns = ttk.Frame(left, style="Plain.TFrame")
        btns.pack(fill="x", pady=(12, 4))
        self.btn_start = ttk.Button(btns, text="Start", style="Accent.TButton", command=self.start)
        self.btn_prev = ttk.Button(btns, text="◀ Previous", command=self.prev_step)
        self.btn_next = ttk.Button(btns, text="Next ▶", command=self.next_step)
        self.btn_reset = ttk.Button(btns, text="Reset", command=self.reset)
        self.btn_play = ttk.Button(btns, text="Auto Play", command=self.toggle_play)
        self.btn_start.grid(row=0, column=0, sticky="ew", padx=(0, 4), pady=2)
        self.btn_reset.grid(row=0, column=1, sticky="ew", padx=(4, 0), pady=2)
        self.btn_prev.grid(row=1, column=0, sticky="ew", padx=(0, 4), pady=2)
        self.btn_next.grid(row=1, column=1, sticky="ew", padx=(4, 0), pady=2)
        self.btn_play.grid(row=2, column=0, columnspan=2, sticky="ew", pady=2)
        btns.columnconfigure(0, weight=1)
        btns.columnconfigure(1, weight=1)
        speed = ttk.Frame(left, style="Plain.TFrame")
        speed.pack(fill="x")
        ttk.Label(speed, text="Kecepatan", style="CardSub.TLabel").pack(side="left")
        self.speed = tk.IntVar(value=900)
        ttk.Scale(speed, from_=1800, to=200, variable=self.speed, orient="horizontal").pack(
            side="left", fill="x", expand=True, padx=8)
        self.btn_apply = ttk.Button(left, text="Terapkan ke Data", command=self.apply)
        self.btn_apply.pack(fill="x", pady=(8, 8))
        ttk.Label(left, text="Riwayat langkah (klik untuk melompat)", style="CardSub.TLabel").pack(anchor="w")
        lst = ttk.Frame(left, style="Plain.TFrame")
        lst.pack(fill="both", expand=True, pady=(4, 0))
        self.listbox = tk.Listbox(lst, height=8, activestyle="none", borderwidth=0, highlightthickness=1,
                                  highlightbackground=COLORS["border"], selectbackground="#CFE0FF",
                                  selectforeground=COLORS["text"], exportselection=False)
        sb = ttk.Scrollbar(lst, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.listbox.pack(side="left", fill="both", expand=True)
        self.listbox.bind("<<ListboxSelect>>", self._on_pick)

        right = ttk.Frame(body)
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)
        info = card(right)
        info.grid(row=0, column=0, sticky="ew")
        self.counter_var = tk.StringVar(value="Belum dimulai")
        ttk.Label(info, textvariable=self.counter_var, style="Heading.TLabel").pack(anchor="w")
        self.message_var = tk.StringVar(value="Pilih operasi, isi parameter, lalu tekan Start.")
        ttk.Label(info, textvariable=self.message_var, style="Step.TLabel", wraplength=820,
                  justify="left").pack(anchor="w", pady=(6, 2))
        self.meta_var = tk.StringVar()
        ttk.Label(info, textvariable=self.meta_var, style="CardSub.TLabel").pack(anchor="w")
        view = card(right)
        view.grid(row=1, column=0, sticky="nsew", pady=(12, 0))
        self.canvas = self.new_canvas(view)
        self.canvas.pack(fill="both", expand=True, pady=(0, 8))
        Legend(view).pack(anchor="w")

        self._build_form()
        self._update_buttons()

    def lookup_node(self, price: int):
        found = super().lookup_node(price)
        if self.running_kind == "insert" and self.result is not None and self.result.products:
            new = self.result.products[0]
            if new.price == price:
                known = list(found[0]) if found else []
                if all(q.product_id != new.product_id for q in known):
                    known.append(new)
                note = "Produk baru hasil simulasi (belum diterapkan ke data) ikut ditampilkan."
                return known, note
        if found is None and self.running_kind == "delete":
            return None
        return found

    # ----------------------------------------------------------- form
    def _kind(self) -> str:
        return dict(self.KINDS)[self.kind_var.get()]

    def _build_form(self) -> None:
        for child in self.form.winfo_children():
            child.destroy()
        kind = self._kind()
        for r, (key, label) in enumerate(self.FIELDS[kind]):
            ttk.Label(self.form, text=label, style="Card.TLabel").grid(row=r, column=0, sticky="w", pady=4, padx=(0, 8))
            if kind == "delete" and key == "product_id":
                ids = [p.product_id for p in self.ctrl.tree.all_products()]
                widget: tk.Widget = ttk.Combobox(self.form, textvariable=self.vars[key], values=ids, width=18)
            else:
                widget = ttk.Entry(self.form, textvariable=self.vars[key], width=20)
            widget.grid(row=r, column=1, sticky="ew", pady=4)
        self.form.columnconfigure(1, weight=1)

    def _on_kind_change(self) -> None:
        self._stop_play()
        self._clear_simulation()
        self._build_form()

    def prefill(self, kind: str, **values: str) -> None:
        """Dipanggil halaman lain untuk membuka simulasi dengan parameter terisi."""
        label = next(lbl for lbl, key in self.KINDS if key == kind)
        self.kind_var.set(label)
        self._on_kind_change()
        for key, value in values.items():
            self.vars[key].set(value)

    # ------------------------------------------------------ simulation
    def _collect(self) -> Dict[str, Any]:
        return {key: self.vars[key].get() for key, _ in self.FIELDS[self._kind()]}

    @guarded
    def start(self) -> None:
        self._stop_play()
        kind = self._kind()
        params = self._collect()
        result = self.ctrl.simulate(kind, **params)
        if not result.steps:
            messagebox.showinfo("Tidak ada langkah", result.message, parent=self)
            return
        self.result, self.steps, self.params, self.running_kind = result, result.steps, params, kind
        self.listbox.delete(0, "end")
        for i, step in enumerate(self.steps, start=1):
            text = step.message if len(step.message) < 70 else step.message[:67] + "…"
            self.listbox.insert("end", f"{i:>2}. {text}")
        self.index = 0
        self._show_step()

    def _clear_simulation(self) -> None:
        self.result, self.steps, self.index = None, [], 0
        self.listbox.delete(0, "end")
        self.counter_var.set("Belum dimulai")
        self.message_var.set("Pilih operasi, isi parameter, lalu tekan Start.")
        self.meta_var.set("")
        self.canvas.show(self.ctrl.tree.snapshot())
        self._update_buttons()

    def _show_step(self) -> None:
        step = self.steps[self.index]
        total = len(self.steps)
        self.counter_var.set(f"Langkah {self.index + 1} dari {total}")
        self.message_var.set(step.message)
        meta = [f"Perbandingan sejauh ini: {step.comparisons}"]
        if step.direction:
            meta.append(f"Arah: {step.direction}")
        if self.index == total - 1 and self.result is not None:
            meta.append("SELESAI — " + self.result.message)
        self.meta_var.set("   ·   ".join(meta))
        self.canvas.show(step.snapshot, step.states)
        self.listbox.selection_clear(0, "end")
        self.listbox.selection_set(self.index)
        self.listbox.see(self.index)
        self._update_buttons()

    def _update_buttons(self) -> None:
        active = bool(self.steps)
        last = active and self.index >= len(self.steps) - 1
        self.btn_prev.state(["!disabled"] if active and self.index > 0 else ["disabled"])
        self.btn_next.state(["!disabled"] if active and not last else ["disabled"])
        self.btn_reset.state(["!disabled"] if active else ["disabled"])
        self.btn_play.state(["!disabled"] if active and (not last or self._play_job) else ["disabled"])
        applicable = (active and self.running_kind in ("insert", "delete") and self.result is not None
                      and self.result.ok)
        self.btn_apply.state(["!disabled"] if applicable else ["disabled"])

    def next_step(self) -> None:
        if self.steps and self.index < len(self.steps) - 1:
            self.index += 1
            self._show_step()

    def prev_step(self) -> None:
        self._stop_play()
        if self.steps and self.index > 0:
            self.index -= 1
            self._show_step()

    def reset(self) -> None:
        self._stop_play()
        if self.steps:
            self.index = 0
            self._show_step()

    def _on_pick(self, _event: tk.Event) -> None:
        selection = self.listbox.curselection()
        if self.steps and selection and selection[0] != self.index:
            self._stop_play()
            self.index = selection[0]
            self._show_step()

    # ------------------------------------------------------- autoplay
    def toggle_play(self) -> None:
        if self._play_job is not None:
            self._stop_play()
            return
        if not self.steps:
            return
        if self.index >= len(self.steps) - 1:
            self.index = 0
            self._show_step()
        self.btn_play.configure(text="Pause")
        self._play_job = self.after(int(self.speed.get()), self._tick)

    def _tick(self) -> None:
        self._play_job = None
        if self.index < len(self.steps) - 1:
            self.index += 1
            self._show_step()
            self._play_job = self.after(int(self.speed.get()), self._tick)
        else:
            self.btn_play.configure(text="Auto Play")
            self._update_buttons()

    def _stop_play(self) -> None:
        if self._play_job is not None:
            self.after_cancel(self._play_job)
            self._play_job = None
        self.btn_play.configure(text="Auto Play")
        self._update_buttons()

    def on_hide(self) -> None:
        self._stop_play()

    # ----------------------------------------------------------- apply
    @guarded
    def apply(self) -> None:
        if self.result is None or self.running_kind not in ("insert", "delete"):
            return
        self._stop_play()
        same = self.ctrl.apply_simulation(self.running_kind, self.result, **self.params)
        self.app.after_change(self.ctrl.status, skip=self)
        self._clear_simulation()
        self._build_form()
        if same:
            messagebox.showinfo("Diterapkan", "Operasi diterapkan ke data.\nStruktur akhir BST sama persis "
                                "dengan hasil simulasi.", parent=self)
        else:
            messagebox.showwarning("Perbedaan struktur", "Operasi diterapkan, tetapi struktur akhir berbeda "
                                   "dari simulasi. Mohon laporkan.", parent=self)

    def refresh(self) -> None:
        self._stop_play()
        self._clear_simulation()
        self._build_form()
        self.dirty = False
