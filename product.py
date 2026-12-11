"""Model data produk untuk PriceTree.

Modul ini hanya berisi representasi produk dan validasinya. Tidak ada logika
BST maupun GUI di sini sehingga dapat dipakai ulang oleh notebook, tes, dan GUI.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Dict


class PriceTreeError(Exception):
    """Kelas dasar seluruh galat domain PriceTree."""


class ValidationError(PriceTreeError, ValueError):
    """Dilempar ketika data produk tidak valid."""


def format_rupiah(value: int) -> str:
    """Format bilangan bulat menjadi string Rupiah, contoh: 450000 -> 'Rp 450.000'."""
    return "Rp " + f"{int(value):,}".replace(",", ".")


@dataclass
class Product:
    """Satu produk. ``price`` adalah KEY utama BST, ``product_id`` harus unik."""

    product_id: str
    name: str
    category: str
    price: int
    stock: int

    def __post_init__(self) -> None:
        self.product_id = self._clean_text(self.product_id, "Product ID")
        self.name = self._clean_text(self.name, "Product Name")
        self.category = self._clean_text(self.category, "Category")
        self.price = self.parse_price(self.price)
        self.stock = self.parse_stock(self.stock)

    # ---------------------------------------------------------------- validasi
    @staticmethod
    def _clean_text(value: Any, label: str) -> str:
        text = "" if value is None else str(value).strip()
        if not text:
            raise ValidationError(f"{label} tidak boleh kosong.")
        return text

    @staticmethod
    def parse_price(value: Any) -> int:
        """Ubah input menjadi harga bulat positif; tolak kosong, non-angka, dan <= 0."""
        if isinstance(value, bool):
            raise ValidationError("Harga harus berupa angka.")
        if isinstance(value, str):
            raw = value.strip().replace(".", "").replace(",", "")
            raw = raw.replace("Rp", "").replace("rp", "").strip()
            if not raw:
                raise ValidationError("Harga tidak boleh kosong.")
            value = raw
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise ValidationError("Harga harus berupa angka.") from None
        if number != number or number in (float("inf"), float("-inf")):
            raise ValidationError("Harga harus berupa angka yang valid.")
        if number != int(number):
            raise ValidationError("Harga harus berupa bilangan bulat (Rupiah).")
        if int(number) <= 0:
            raise ValidationError("Harga harus lebih besar dari nol.")
        return int(number)

    @staticmethod
    def parse_stock(value: Any) -> int:
        """Ubah input menjadi stok bulat >= 0."""
        if isinstance(value, bool):
            raise ValidationError("Stok harus berupa angka.")
        if isinstance(value, str):
            value = value.strip()
            if not value:
                raise ValidationError("Stok tidak boleh kosong.")
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise ValidationError("Stok harus berupa angka.") from None
        if number != number or number != int(number):
            raise ValidationError("Stok harus berupa bilangan bulat.")
        if int(number) < 0:
            raise ValidationError("Stok tidak boleh negatif.")
        return int(number)

    # --------------------------------------------------------------- utilitas
    def to_dict(self) -> Dict[str, Any]:
        """Kembalikan produk sebagai dict (urutan kolom CSV)."""
        return asdict(self)

    def copy(self) -> "Product":
        return Product(self.product_id, self.name, self.category, self.price, self.stock)

    def __str__(self) -> str:
        return (f"{self.product_id} | {self.name} | {self.category} | "
                f"{format_rupiah(self.price)} | stok {self.stock}")
