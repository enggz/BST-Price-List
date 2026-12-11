"""Penyimpanan CSV untuk PriceTree (memakai pandas).

CSV hanyalah media penyimpanan data produk, BUKAN representasi BST. Setiap kali
data dimuat, produk dimasukkan kembali ke BST melalui ``BinarySearchTree.insert``.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Iterable, List, Set, Union

import pandas as pd

from product import PriceTreeError, Product, ValidationError

COLUMNS = ["product_id", "name", "category", "price", "stock"]
_ALIASES = {
    "id": "product_id", "productid": "product_id", "product_id": "product_id",
    "product": "name", "product_name": "name", "productname": "name", "name": "name",
    "category": "category", "kategori": "category",
    "price": "price", "harga": "price",
    "stock": "stock", "stok": "stock",
}

PathLike = Union[str, Path]


class StorageError(PriceTreeError):
    """CSV tidak dapat dibaca/ditulis atau isinya tidak valid."""


def _normalize_header(name: str) -> str:
    key = str(name).strip().lower().replace(" ", "_")
    return _ALIASES.get(key, _ALIASES.get(key.replace("_", ""), key))


def read_products_csv(path: PathLike) -> List[Product]:
    """Baca CSV menjadi daftar ``Product``. Bersifat strict: satu baris salah = gagal.

    Raises:
        StorageError: file tidak ada/rusak, kolom tidak lengkap, dataset kosong,
            baris tidak valid, atau Product ID duplikat.
    """
    path = Path(path)
    if not path.is_file():
        raise StorageError(f"File CSV tidak ditemukan: {path}")
    try:
        frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError, OSError) as exc:
        raise StorageError(f"File CSV tidak valid atau tidak dapat dibaca: {exc}") from exc

    frame.columns = [_normalize_header(c) for c in frame.columns]
    missing = [c for c in COLUMNS if c not in frame.columns]
    if missing:
        raise StorageError("Kolom CSV tidak lengkap. Kolom yang hilang: " + ", ".join(missing))
    if frame.empty:
        raise StorageError("Dataset kosong: CSV tidak memiliki baris data.")

    products: List[Product] = []
    seen: Set[str] = set()
    problems: List[str] = []
    for line_no, row in enumerate(frame[COLUMNS].itertuples(index=False), start=2):
        try:
            product = Product(*row)
            if product.product_id in seen:
                raise ValidationError(f"Product ID '{product.product_id}' duplikat.")
            seen.add(product.product_id)
            products.append(product)
        except ValidationError as exc:
            problems.append(f"baris {line_no}: {exc}")
    if problems:
        shown = "; ".join(problems[:5])
        extra = f" (+{len(problems) - 5} masalah lain)" if len(problems) > 5 else ""
        raise StorageError(f"CSV memuat data tidak valid -> {shown}{extra}")
    return products


def products_to_dataframe(products: Iterable[Product]) -> pd.DataFrame:
    """Ubah produk menjadi DataFrame dengan urutan kolom standar."""
    return pd.DataFrame([p.to_dict() for p in products], columns=COLUMNS)


def write_products_csv(path: PathLike, products: Iterable[Product]) -> None:
    """Tulis CSV secara atomik (file sementara lalu ``os.replace``)."""
    path = Path(path)
    frame = products_to_dataframe(products)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(suffix=".csv", dir=str(path.parent))
        os.close(fd)
        try:
            frame.to_csv(tmp, index=False, encoding="utf-8")
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
    except OSError as exc:
        raise StorageError(f"Gagal menulis CSV: {exc}") from exc
