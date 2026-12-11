"""Lapisan logika aplikasi PriceTree (tanpa Tkinter).

``PriceTreeController`` menjaga konsistensi antara BST, tabel di GUI, dan file
CSV. GUI hanya memanggil metode di sini, sehingga seluruh perilaku dapat diuji
tanpa antarmuka grafis.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from bst import (BinarySearchTree, BSTNode, OperationResult, same_shape)
from product import PriceTreeError, Product, ValidationError
from storage import (PathLike, StorageError, products_to_dataframe, read_products_csv,
                     write_products_csv)

DEFAULT_CSV = Path(__file__).resolve().parent / "dataset" / "products.csv"


class PriceTreeController:
    """Pemilik tunggal BST + file CSV kerja."""

    def __init__(self, csv_path: Optional[PathLike] = None, autosave: bool = True) -> None:
        self.csv_path = Path(csv_path) if csv_path else DEFAULT_CSV
        self.autosave = autosave
        self.tree = BinarySearchTree()
        self.status = "Siap"
        self.save_warning: Optional[str] = None   # terisi bila penyimpanan otomatis gagal

    # ----------------------------------------------------------------- loading
    def load_initial(self) -> str:
        """Muat CSV kerja saat aplikasi dibuka. Bila gagal, mulai dengan data kosong."""
        try:
            self._replace_tree(read_products_csv(self.csv_path))
            self.status = f"Dataset dimuat: {self.tree.count_products()} produk dari {self.csv_path.name}"
        except StorageError as exc:
            self.tree = BinarySearchTree()
            self.status = f"Dataset awal tidak dimuat ({exc})"
        return self.status

    def _replace_tree(self, products: List[Product]) -> None:
        """Bangun BST baru lewat insertion; pohon lama diganti hanya jika sukses."""
        new_tree = BinarySearchTree.from_products(products)
        self.tree = new_tree

    def import_csv(self, path: PathLike) -> int:
        """Ganti seluruh data dengan isi CSV (atomik) lalu simpan ke CSV kerja."""
        products = read_products_csv(path)       # StorageError jika tidak valid
        self._replace_tree(products)
        self.status = f"Import berhasil: {len(products)} produk"
        self._autosave()
        return len(products)

    def export_csv(self, path: PathLike) -> int:
        """Ekspor seluruh produk ke CSV (urutan preorder agar bentuk BST terjaga)."""
        products = self.tree.products_preorder()
        if not products:
            raise StorageError("Dataset kosong: tidak ada data untuk diekspor.")
        write_products_csv(path, products)
        self.status = f"Ekspor berhasil: {len(products)} produk"
        return len(products)

    def save(self) -> None:
        """Simpan data saat ini ke CSV kerja."""
        write_products_csv(self.csv_path, self.tree.products_preorder())

    def _autosave(self) -> None:
        """Simpan otomatis. Kegagalan tidak membatalkan operasi di memori; dicatat di ``save_warning``."""
        self.save_warning = None
        if self.autosave:
            try:
                self.save()
            except StorageError as exc:
                self.save_warning = str(exc)

    def reload_from_csv(self) -> int:
        """Muat ulang BST dari CSV kerja (sinkronisasi ulang). Data lama dipertahankan bila gagal."""
        products = read_products_csv(self.csv_path)
        self._replace_tree(products)
        self.status = f"Data dimuat ulang dari {self.csv_path.name}: {len(products)} produk"
        return len(products)

    # -------------------------------------------------------------- mutations
    @staticmethod
    def _build_product(product_id: Any, name: Any, category: Any, price: Any, stock: Any) -> Product:
        return Product(product_id, name, category, price, stock)

    def add_product(self, product_id: Any, name: Any, category: Any, price: Any, stock: Any,
                    trace: bool = False) -> OperationResult:
        result = self.tree.insert(self._build_product(product_id, name, category, price, stock), trace)
        self.status = result.message
        self._autosave()
        return result

    def edit_product(self, product_id: str, *, name: Any = None, category: Any = None,
                     price: Any = None, stock: Any = None, trace: bool = False) -> OperationResult:
        result = self.tree.update(product_id, name=name, category=category, price=price,
                                  stock=stock, trace=trace)
        self.status = result.message
        self._autosave()
        return result

    def delete_product(self, product_id: str, trace: bool = False) -> OperationResult:
        result = self.tree.delete(product_id, trace)
        self.status = result.message
        self._autosave()
        return result

    # ---------------------------------------------------------------- queries
    def search_price(self, price: Any, trace: bool = False) -> OperationResult:
        return self.tree.search(price, trace)

    def search_id(self, product_id: str) -> Dict[str, Any]:
        """Cari berdasarkan ID lewat pemindaian linear (BST berkey harga)."""
        pid = str(product_id).strip()
        if not pid:
            raise ValidationError("Product ID tidak boleh kosong.")
        product, comparisons = self.tree.find_by_id_scan(pid)
        return {"product": product, "comparisons": comparisons}

    def range_search(self, low: Any, high: Any, trace: bool = False) -> OperationResult:
        return self.tree.range_search(low, high, trace)

    def traversal(self, order: str) -> List[BSTNode]:
        return self.tree.traverse(order)

    # ------------------------------------------------------------- simulation
    def simulate(self, kind: str, **params: Any) -> OperationResult:
        """Jalankan algoritma nyata dengan perekaman langkah pada SALINAN pohon.

        Data asli tidak berubah; gunakan ``apply_simulation`` untuk menerapkan.
        """
        if kind == "search":
            return self.tree.search(params["price"], trace=True)
        if kind == "range":
            return self.tree.range_search(params["low"], params["high"], trace=True)
        scratch = self.tree.clone()
        if kind == "insert":
            product = self._build_product(params["product_id"], params["name"],
                                          params["category"], params["price"], params["stock"])
            return scratch.insert(product, trace=True)
        if kind == "delete":
            return scratch.delete(params["product_id"], trace=True)
        raise ValueError(f"Jenis simulasi tidak dikenal: {kind}")

    def apply_simulation(self, kind: str, simulated: OperationResult, **params: Any) -> bool:
        """Terapkan operasi insert/delete yang disimulasikan ke data asli.

        Mengembalikan True bila struktur akhir pohon sama persis dengan snapshot
        langkah terakhir simulasi.
        """
        if kind == "insert":
            self.add_product(params["product_id"], params["name"], params["category"],
                             params["price"], params["stock"])
        elif kind == "delete":
            self.delete_product(params["product_id"])
        else:
            raise ValueError("Hanya insert/delete yang dapat diterapkan.")
        final = simulated.steps[-1].snapshot if simulated.steps else None
        return same_shape(self.tree.snapshot(), final)

    # ------------------------------------------------------------ statistics
    def stats(self) -> Dict[str, Any]:
        tree = self.tree
        low, high = tree.find_min(), tree.find_max()
        return {
            "products": tree.count_products(),
            "nodes": tree.count_nodes(),
            "leaves": tree.count_leaves(),
            "min_price": low.price if low else None,
            "max_price": high.price if high else None,
            "height": tree.height(),
            "valid": tree.validate(),
        }

    def dataframe(self) -> pd.DataFrame:
        """Tabel produk terurut harga (hasil inorder BST)."""
        return products_to_dataframe(self.tree.all_products())
