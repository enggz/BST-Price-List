"""Implementasi Binary Search Tree (BST) untuk PriceTree.

Seluruh algoritma ditulis manual (tanpa library BST). Key BST adalah ``price``.

Strategi harga duplikat
-----------------------
Satu node menyimpan SATU nilai harga dan sebuah daftar ``products`` yang berisi
semua produk dengan harga tersebut. Harga lebih kecil ke subtree kiri, harga
lebih besar ke subtree kanan, harga sama masuk ke daftar produk node yang sama.
Product ID tetap unik di seluruh pohon.

Catatan desain
--------------
* Semua algoritma bersifat iteratif (tanpa rekursi) agar tetap aman pada pohon
  yang sangat miring (misalnya 10.000 node dengan harga terurut menaik).
* ``n`` pada analisis kompleksitas = jumlah node harga unik, ``h`` = tinggi pohon.
* Tinggi pohon dihitung dalam jumlah sisi (edge): pohon kosong = -1,
  hanya root = 0. Kedalaman (depth) root = 0.
* ``_id_index`` adalah indeks hash tambahan (Product ID -> harga) yang hanya
  dipakai untuk menjamin keunikan ID dan menemukan harga sebuah produk saat
  dihapus/diubah. Pencarian harga tetap memakai BST; pencarian ID untuk
  demonstrasi (``find_by_id_scan``) sengaja berupa pemindaian linear.
* Operasi dapat merekam langkah-langkah nyata algoritma (``trace=True``) yang
  dipakai oleh animasi GUI dan notebook. Langkah dihasilkan oleh kode algoritma
  itu sendiri, bukan dibuat terpisah.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any, Deque, Dict, Iterable, List, Optional, Sequence, Tuple

from product import PriceTreeError, Product, ValidationError, format_rupiah

TRAVERSAL_ORDERS = ("inorder", "preorder", "postorder", "levelorder")


# --------------------------------------------------------------------- errors
class DuplicateProductIDError(PriceTreeError):
    """Product ID sudah ada di pohon."""


class ProductNotFoundError(PriceTreeError):
    """Product ID tidak ditemukan."""


class InvalidRangeError(PriceTreeError):
    """Rentang harga tidak valid (minimum lebih besar dari maksimum, dsb.)."""


class TreeConsistencyError(PriceTreeError):
    """Struktur internal tidak konsisten (seharusnya tidak pernah terjadi)."""


# ----------------------------------------------------------------- data types
class BSTNode:
    """Node BST: satu harga unik + daftar produk berharga sama."""

    __slots__ = ("price", "products", "left", "right")

    def __init__(self, product: Product) -> None:
        self.price: int = product.price
        self.products: List[Product] = [product]
        self.left: Optional[BSTNode] = None
        self.right: Optional[BSTNode] = None

    def is_leaf(self) -> bool:
        return self.left is None and self.right is None

    def __repr__(self) -> str:  # pragma: no cover - tampilan debug
        return f"BSTNode(price={self.price}, products={len(self.products)})"


@dataclass(eq=False)
class SnapshotNode:
    """Salinan ringan struktur pohon (harga + jumlah produk) untuk visualisasi."""

    price: int
    count: int
    left: Optional["SnapshotNode"] = None
    right: Optional["SnapshotNode"] = None


@dataclass
class Step:
    """Satu langkah algoritma.

    ``states`` memetakan harga node -> peran warna pada visualisasi. Peran yang
    dikenal: ``current``, ``visited``, ``target``, ``inserted``, ``deleted``,
    ``successor``, ``range``.
    """

    action: str
    message: str
    states: Dict[int, str] = field(default_factory=dict)
    direction: Optional[str] = None
    comparisons: int = 0
    snapshot: Optional[SnapshotNode] = None


@dataclass
class OperationResult:
    """Hasil operasi BST beserta jejak algoritmanya."""

    ok: bool
    message: str
    comparisons: int = 0
    path: List[int] = field(default_factory=list)
    steps: List[Step] = field(default_factory=list)
    products: List[Product] = field(default_factory=list)
    nodes: List[BSTNode] = field(default_factory=list)
    case: Optional[str] = None


class _Recorder:
    """Perekam langkah. Snapshot hanya dihitung ulang jika struktur berubah."""

    def __init__(self, tree: "BinarySearchTree", action: str) -> None:
        self.tree = tree
        self.action = action
        self.steps: List[Step] = []
        self._snap: Optional[SnapshotNode] = None
        self._snap_valid = False

    def add(self, message: str, states: Optional[Dict[int, str]] = None,
            direction: Optional[str] = None, comparisons: int = 0,
            changed: bool = False) -> None:
        if changed or not self._snap_valid:
            self._snap = self.tree.snapshot()
            self._snap_valid = True
        self.steps.append(Step(self.action, message, dict(states or {}), direction,
                               comparisons, self._snap))


def _states(visited: Iterable[int], current: Optional[int] = None,
            **extra: Optional[int]) -> Dict[int, str]:
    """Bangun peta peran node untuk satu langkah."""
    result: Dict[int, str] = {p: "visited" for p in visited}
    if current is not None:
        result[current] = "current"
    for role, price in extra.items():
        if price is not None:
            result[price] = role
    return result


def _parse_bound(value: Any, label: str) -> int:
    """Validasi batas rentang harga (boleh 0, tidak boleh negatif)."""
    if isinstance(value, bool):
        raise ValidationError(f"{label} harus berupa angka.")
    if isinstance(value, str):
        value = value.strip().replace(".", "").replace(",", "")
        if not value:
            raise ValidationError(f"{label} tidak boleh kosong.")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{label} harus berupa angka.") from None
    if number != number or number != int(number):
        raise ValidationError(f"{label} harus berupa bilangan bulat.")
    if int(number) < 0:
        raise InvalidRangeError(f"{label} tidak boleh negatif.")
    return int(number)


# ------------------------------------------------------------------------ BST
class BinarySearchTree:
    """BST berkey harga dengan penanganan harga duplikat."""

    def __init__(self) -> None:
        self.root: Optional[BSTNode] = None
        self._id_index: Dict[str, int] = {}

    # ------------------------------------------------------------ construction
    @classmethod
    def from_products(cls, products: Iterable[Product]) -> "BinarySearchTree":
        """Bangun BST dengan memasukkan produk satu per satu lewat ``insert``."""
        tree = cls()
        for product in products:
            tree.insert(product)
        return tree

    def clear(self) -> None:
        self.root = None
        self._id_index.clear()

    def clone(self) -> "BinarySearchTree":
        """Salinan dalam (struktur dan objek produk) tanpa rekursi."""
        other = BinarySearchTree()
        if self.root is None:
            return other
        other.root = self._copy_node(self.root)
        stack: List[Tuple[BSTNode, BSTNode]] = [(self.root, other.root)]
        while stack:
            src, dst = stack.pop()
            if src.left is not None:
                dst.left = self._copy_node(src.left)
                stack.append((src.left, dst.left))
            if src.right is not None:
                dst.right = self._copy_node(src.right)
                stack.append((src.right, dst.right))
        other._id_index = dict(self._id_index)
        return other

    @staticmethod
    def _copy_node(node: BSTNode) -> BSTNode:
        new = BSTNode(node.products[0].copy())
        new.products = [p.copy() for p in node.products]
        return new

    # --------------------------------------------------------------- insertion
    def insert(self, product: Product, trace: bool = False) -> OperationResult:
        """Sisipkan produk. Menolak Product ID duplikat.

        Kompleksitas: rata-rata O(log n), terburuk O(n).
        """
        if not isinstance(product, Product):
            raise TypeError("insert() membutuhkan objek Product.")
        if product.product_id in self._id_index:
            raise DuplicateProductIDError(
                f"Product ID '{product.product_id}' sudah digunakan.")

        price = product.price
        rec = _Recorder(self, "insert") if trace else None
        path: List[int] = []
        comparisons = 0
        if rec:
            if self.root is None:
                rec.add(f"Mulai menyisipkan {product.product_id} (key {format_rupiah(price)}). "
                        "Pohon masih kosong, sehingga node baru akan menjadi root.")
            else:
                rec.add(f"Mulai menyisipkan {product.product_id} (key {format_rupiah(price)}) "
                        f"dari root {format_rupiah(self.root.price)}.")

        parent: Optional[BSTNode] = None
        side: Optional[str] = None
        node = self.root
        duplicate_price = False
        while node is not None:
            comparisons += 1
            path.append(node.price)
            visited_before = path[:-1] if rec else []
            if price == node.price:
                duplicate_price = True
                if rec:
                    rec.add(f"Bandingkan {format_rupiah(price)} dengan {format_rupiah(node.price)}: "
                            "SAMA. Harga duplikat, produk ditambahkan ke daftar produk node ini.",
                            _states(visited_before, node.price), "sama", comparisons)
                break
            parent = node
            if price < node.price:
                side = "left"
                if rec:
                    rec.add(f"Bandingkan {format_rupiah(price)} dengan {format_rupiah(node.price)}: "
                            "lebih KECIL, bergerak ke KIRI.",
                            _states(visited_before, node.price), "kiri", comparisons)
                node = node.left
            else:
                side = "right"
                if rec:
                    rec.add(f"Bandingkan {format_rupiah(price)} dengan {format_rupiah(node.price)}: "
                            "lebih BESAR, bergerak ke KANAN.",
                            _states(visited_before, node.price), "kanan", comparisons)
                node = node.right

        if duplicate_price:
            assert node is not None
            node.products.append(product)
            self._id_index[product.product_id] = price
            message = (f"Produk {product.product_id} ditambahkan ke node harga "
                       f"{format_rupiah(price)} (kini {len(node.products)} produk).")
            if rec:
                rec.add(message, _states(path[:-1], inserted=price), None, comparisons, changed=True)
            return OperationResult(True, message, comparisons, path,
                                   rec.steps if rec else [], [product], [node], "duplicate-price")

        new_node = BSTNode(product)
        if parent is None:
            self.root = new_node
            where = "root"
        elif side == "left":
            parent.left = new_node
            where = f"anak kiri dari {format_rupiah(parent.price)}"
        else:
            parent.right = new_node
            where = f"anak kanan dari {format_rupiah(parent.price)}"
        self._id_index[product.product_id] = price
        message = f"Node baru {format_rupiah(price)} ditempatkan sebagai {where}."
        if rec:
            rec.add(message, _states(path, inserted=price), None, comparisons, changed=True)
            rec.add("Struktur akhir setelah penyisipan.", {}, None, comparisons)
        return OperationResult(True, message, comparisons, path,
                               rec.steps if rec else [], [product], [new_node], "new-node")

    # ------------------------------------------------------------------ search
    def find_node(self, price: int) -> Optional[BSTNode]:
        """Cari node dengan harga tertentu (tanpa jejak)."""
        node = self.root
        while node is not None:
            if price == node.price:
                return node
            node = node.left if price < node.price else node.right
        return None

    def search(self, price: Any, trace: bool = False) -> OperationResult:
        """Cari semua produk dengan harga ``price``.

        ``comparisons`` = jumlah node yang dibandingkan dengan target (satu
        perbandingan tiga arah per node). Kompleksitas O(h).
        """
        target = Product.parse_price(price)
        rec = _Recorder(self, "search") if trace else None
        path: List[int] = []
        comparisons = 0
        node = self.root
        if rec:
            if node is None:
                rec.add(f"Cari harga {format_rupiah(target)}. Pohon kosong.")
            else:
                rec.add(f"Cari harga {format_rupiah(target)}. Mulai dari root "
                        f"{format_rupiah(node.price)}.", {node.price: "current"})
        while node is not None:
            comparisons += 1
            path.append(node.price)
            visited_before = path[:-1] if rec else []
            if target == node.price:
                message = (f"Ditemukan {len(node.products)} produk dengan harga "
                           f"{format_rupiah(target)} setelah {comparisons} perbandingan.")
                if rec:
                    rec.add(f"Bandingkan {format_rupiah(target)} dengan {format_rupiah(node.price)}: "
                            "SAMA. Target ditemukan.",
                            _states(visited_before, target=node.price), "sama", comparisons)
                    rec.add(message, _states(visited_before, target=node.price), None, comparisons)
                return OperationResult(True, message, comparisons, path,
                                       rec.steps if rec else [], list(node.products), [node])
            if target < node.price:
                if rec:
                    rec.add(f"Bandingkan {format_rupiah(target)} dengan {format_rupiah(node.price)}: "
                            "lebih KECIL, bergerak ke KIRI.",
                            _states(visited_before, node.price), "kiri", comparisons)
                node = node.left
            else:
                if rec:
                    rec.add(f"Bandingkan {format_rupiah(target)} dengan {format_rupiah(node.price)}: "
                            "lebih BESAR, bergerak ke KANAN.",
                            _states(visited_before, node.price), "kanan", comparisons)
                node = node.right
        message = (f"Harga {format_rupiah(target)} tidak ditemukan "
                   f"({comparisons} perbandingan, mencapai node kosong).")
        if rec:
            rec.add("Mencapai node kosong (None). " + message, _states(path), None, comparisons)
        return OperationResult(False, message, comparisons, path, rec.steps if rec else [])

    def find_by_id_scan(self, product_id: str) -> Tuple[Optional[Product], int]:
        """Cari produk berdasarkan ID lewat pemindaian inorder, O(n).

        BST disusun berdasarkan harga, sehingga pencarian ID tidak bisa
        memanfaatkan sifat pengurutan BST.
        """
        wanted = str(product_id).strip()
        comparisons = 0
        for node in self.traverse("inorder"):
            for product in node.products:
                comparisons += 1
                if product.product_id == wanted:
                    return product, comparisons
        return None, comparisons

    def get_product(self, product_id: str) -> Optional[Product]:
        """Ambil produk lewat indeks ID + pencarian harga di BST."""
        price = self._id_index.get(str(product_id).strip())
        if price is None:
            return None
        node = self.find_node(price)
        if node is None:
            raise TreeConsistencyError("Indeks ID menunjuk ke harga yang tidak ada di pohon.")
        for product in node.products:
            if product.product_id == str(product_id).strip():
                return product
        raise TreeConsistencyError("Produk ada di indeks tetapi tidak ada di node.")

    # ---------------------------------------------------------------- deletion
    def delete(self, product_id: str, trace: bool = False) -> OperationResult:
        """Hapus produk berdasarkan Product ID.

        * Node berisi beberapa produk: hanya produk target yang dihapus.
        * Daftar produk menjadi kosong: node dihapus dengan salah satu kasus
          leaf / satu child / dua child (pengganti = inorder successor).
        Kompleksitas O(h).
        """
        pid = str(product_id).strip()
        if not pid:
            raise ValidationError("Product ID tidak boleh kosong.")
        if pid not in self._id_index:
            raise ProductNotFoundError(f"Product ID '{pid}' tidak ditemukan.")
        price = self._id_index[pid]
        rec = _Recorder(self, "delete") if trace else None
        if rec:
            rec.add(f"Hapus produk {pid}. Harganya {format_rupiah(price)}, "
                    "cari node dengan harga tersebut.")

        path: List[int] = []
        comparisons = 0
        parent: Optional[BSTNode] = None
        node = self.root
        while node is not None and node.price != price:
            comparisons += 1
            path.append(node.price)
            parent = node
            going_left = price < node.price
            if rec:
                rec.add(f"Bandingkan {format_rupiah(price)} dengan {format_rupiah(node.price)}: "
                        + ("lebih KECIL, ke KIRI." if going_left else "lebih BESAR, ke KANAN."),
                        _states(path[:-1], node.price), "kiri" if going_left else "kanan",
                        comparisons)
            node = node.left if going_left else node.right
        if node is None:
            raise TreeConsistencyError("Harga produk ada di indeks tetapi node tidak ditemukan.")
        comparisons += 1
        path.append(node.price)
        if rec:
            rec.add(f"Node {format_rupiah(price)} ditemukan.",
                    _states(path[:-1], target=node.price), "sama", comparisons)

        target_index = next((i for i, p in enumerate(node.products) if p.product_id == pid), None)
        if target_index is None:
            raise TreeConsistencyError("Produk tidak ada pada node yang diharapkan.")
        removed = node.products[target_index]

        # Kasus 0: node berisi beberapa produk -> hanya hapus produk target.
        if len(node.products) > 1:
            del node.products[target_index]
            del self._id_index[pid]
            message = (f"Node {format_rupiah(price)} berisi beberapa produk: hanya {pid} "
                       f"dihapus, node tetap ada ({len(node.products)} produk tersisa).")
            if rec:
                rec.add("Kasus: node berisi lebih dari satu produk. " + message,
                        _states(path[:-1], target=price), None, comparisons, changed=True)
            return OperationResult(True, message, comparisons, path,
                                   rec.steps if rec else [], [removed], [node], "shared-node")

        # Node hanya berisi produk target: node struktural harus dihapus.
        replacement_price: Optional[int] = None
        if node.left is not None and node.right is not None:
            case = "two-children"
            if rec:
                rec.add("Kasus 3: node punya DUA child. Pengganti = inorder successor "
                        "(node terkecil di subtree kanan).",
                        _states(path[:-1], target=price), None, comparisons)
            succ_parent = node
            succ = node.right
            succ_path = [succ.price]
            if rec:
                rec.add(f"Masuk ke subtree kanan: {format_rupiah(succ.price)}.",
                        _states(path[:-1] + [price], succ.price), "kanan", comparisons)
            while succ.left is not None:
                succ_parent = succ
                succ = succ.left
                succ_path.append(succ.price)
                comparisons += 1
                if rec:
                    rec.add(f"Terus ke KIRI: {format_rupiah(succ.price)}.",
                            _states(path[:-1] + [price] + succ_path[:-1], succ.price), "kiri",
                            comparisons)
            if rec:
                rec.add(f"Inorder successor ditemukan: {format_rupiah(succ.price)}. "
                        f"Node {format_rupiah(price)} akan diganti olehnya.",
                        {price: "deleted", succ.price: "successor"}, None, comparisons)
            # Lepas successor dari posisi lamanya, lalu gantikan node target.
            if succ_parent is not node:
                succ_parent.left = succ.right
                succ.right = node.right
            succ.left = node.left
            replacement: Optional[BSTNode] = succ
            replacement_price = succ.price
        elif node.left is None and node.right is None:
            case = "leaf"
            replacement = None
            if rec:
                rec.add("Kasus 1: node adalah LEAF (tanpa child). Cukup dilepas dari parent.",
                        {**_states(path[:-1]), price: "deleted"}, None, comparisons)
        else:
            case = "one-child"
            replacement = node.left if node.left is not None else node.right
            replacement_price = replacement.price if replacement else None
            if rec:
                side_name = "kiri" if node.left is not None else "kanan"
                rec.add(f"Kasus 2: node punya SATU child ({side_name}). Child langsung "
                        "menggantikan node di posisi parent.",
                        {**_states(path[:-1]), price: "deleted"}, None, comparisons)

        if parent is None:
            self.root = replacement
        elif parent.left is node:
            parent.left = replacement
        else:
            parent.right = replacement
        del self._id_index[pid]
        node.left = node.right = None
        message = (f"Produk {pid} dihapus; node {format_rupiah(price)} dihapus dari BST "
                   f"(kasus {case}).")
        if rec:
            extra = {} if replacement_price is None else {"target": replacement_price}
            rec.add("Struktur setelah penghapusan. " + message, _states([], **extra), None,
                    comparisons, changed=True)
        return OperationResult(True, message, comparisons, path,
                               rec.steps if rec else [], [removed], [], case)

    # ------------------------------------------------------------------ update
    def update(self, product_id: str, *, name: Optional[str] = None,
               category: Optional[str] = None, price: Any = None,
               stock: Any = None, trace: bool = False) -> OperationResult:
        """Ubah data produk. Jika harga berubah: delete key lama + insert key baru.

        Semua input divalidasi sebelum pohon diubah sehingga kegagalan validasi
        tidak merusak struktur.
        """
        pid = str(product_id).strip()
        current = self.get_product(pid)
        if current is None:
            raise ProductNotFoundError(f"Product ID '{pid}' tidak ditemukan.")
        candidate = Product(
            pid,
            current.name if name is None else name,
            current.category if category is None else category,
            current.price if price is None else price,
            current.stock if stock is None else stock,
        )
        if candidate.price == current.price:
            current.name, current.category, current.stock = (
                candidate.name, candidate.category, candidate.stock)
            return OperationResult(True, f"Produk {pid} diperbarui (harga tetap, struktur BST tidak berubah).",
                                   0, [], [], [current], [], "in-place")
        old_price = current.price
        old_copy = current.copy()
        deleted = self.delete(pid, trace=trace)
        try:
            inserted = self.insert(candidate, trace=trace)
        except Exception:
            self.insert(old_copy)  # pulihkan data lama bila terjadi kegagalan tak terduga
            raise
        message = (f"Produk {pid} diperbarui: harga {format_rupiah(old_price)} -> "
                   f"{format_rupiah(candidate.price)} (delete key lama + insert key baru).")
        return OperationResult(True, message, deleted.comparisons + inserted.comparisons,
                               deleted.path + inserted.path, deleted.steps + inserted.steps,
                               [candidate], inserted.nodes, "reinsert")

    # --------------------------------------------------------------- traversal
    def traverse(self, order: str = "inorder") -> List[BSTNode]:
        """Traversal iteratif. ``order``: inorder, preorder, postorder, levelorder. O(n)."""
        key = order.lower().replace("-", "").replace("_", "").replace(" ", "")
        if key == "inorder":
            return self._inorder()
        if key == "preorder":
            return self._preorder()
        if key == "postorder":
            return self._postorder()
        if key == "levelorder":
            return self._levelorder()
        raise ValueError(f"Traversal tidak dikenal: {order!r}. Pilihan: {TRAVERSAL_ORDERS}")

    def _inorder(self) -> List[BSTNode]:
        result: List[BSTNode] = []
        stack: List[BSTNode] = []
        node = self.root
        while stack or node is not None:
            while node is not None:
                stack.append(node)
                node = node.left
            node = stack.pop()
            result.append(node)
            node = node.right
        return result

    def _preorder(self) -> List[BSTNode]:
        result: List[BSTNode] = []
        stack: List[BSTNode] = [self.root] if self.root else []
        while stack:
            node = stack.pop()
            result.append(node)
            if node.right is not None:
                stack.append(node.right)
            if node.left is not None:
                stack.append(node.left)
        return result

    def _postorder(self) -> List[BSTNode]:
        result: List[BSTNode] = []
        stack: List[BSTNode] = []
        node = self.root
        last: Optional[BSTNode] = None
        while stack or node is not None:
            if node is not None:
                stack.append(node)
                node = node.left
            else:
                peek = stack[-1]
                if peek.right is not None and last is not peek.right:
                    node = peek.right
                else:
                    result.append(peek)
                    last = stack.pop()
        return result

    def _levelorder(self) -> List[BSTNode]:
        result: List[BSTNode] = []
        queue: Deque[BSTNode] = deque([self.root] if self.root else [])
        while queue:
            node = queue.popleft()
            result.append(node)
            if node.left is not None:
                queue.append(node.left)
            if node.right is not None:
                queue.append(node.right)
        return result

    def all_products(self) -> List[Product]:
        """Semua produk terurut menaik berdasarkan harga (inorder)."""
        return [p for node in self._inorder() for p in node.products]

    def products_preorder(self) -> List[Product]:
        """Semua produk dalam urutan preorder.

        Memasukkan produk dengan urutan ini ke BST kosong akan membentuk kembali
        pohon dengan bentuk yang IDENTIK. Urutan ini dipakai saat menyimpan CSV
        agar bentuk pohon tidak berubah setelah aplikasi dibuka ulang (menyimpan
        dalam urutan harga akan menghasilkan pohon yang melorot seperti linked list).
        """
        return [p for node in self._preorder() for p in node.products]

    # ----------------------------------------------------- min / max / neighbours
    def min_path(self) -> List[int]:
        """Jalur dari root ke node minimum (harga). O(h)."""
        path: List[int] = []
        node = self.root
        while node is not None:
            path.append(node.price)
            node = node.left
        return path

    def max_path(self) -> List[int]:
        """Jalur dari root ke node maksimum (harga). O(h)."""
        path: List[int] = []
        node = self.root
        while node is not None:
            path.append(node.price)
            node = node.right
        return path

    def find_min(self) -> Optional[BSTNode]:
        node = self.root
        while node is not None and node.left is not None:
            node = node.left
        return node

    def find_max(self) -> Optional[BSTNode]:
        node = self.root
        while node is not None and node.right is not None:
            node = node.right
        return node

    def successor(self, price: Any) -> Optional[BSTNode]:
        """Node dengan harga terkecil yang LEBIH BESAR dari ``price`` (harga tak harus ada)."""
        target = Product.parse_price(price)
        best: Optional[BSTNode] = None
        node = self.root
        while node is not None:
            if node.price > target:
                best = node
                node = node.left
            else:
                node = node.right
        return best

    def predecessor(self, price: Any) -> Optional[BSTNode]:
        """Node dengan harga terbesar yang LEBIH KECIL dari ``price`` (harga tak harus ada)."""
        target = Product.parse_price(price)
        best: Optional[BSTNode] = None
        node = self.root
        while node is not None:
            if node.price < target:
                best = node
                node = node.right
            else:
                node = node.left
        return best

    # ------------------------------------------------------------ range search
    def range_search(self, low: Any, high: Any, trace: bool = False) -> OperationResult:
        """Semua node dengan ``low <= harga <= high``, terurut menaik. O(h + k)."""
        lo = _parse_bound(low, "Harga minimum")
        hi = _parse_bound(high, "Harga maksimum")
        if lo > hi:
            raise InvalidRangeError("Harga minimum tidak boleh lebih besar dari harga maksimum.")
        rec = _Recorder(self, "range") if trace else None
        if rec:
            rec.add(f"Cari harga dalam rentang {format_rupiah(lo)} - {format_rupiah(hi)}. "
                    "Subtree yang pasti di luar rentang dilewati.")
        found: List[BSTNode] = []
        examined: List[int] = []
        comparisons = 0
        stack: List[BSTNode] = []
        node = self.root
        while stack or node is not None:
            while node is not None:
                comparisons += 1
                examined.append(node.price)
                if node.price >= lo:
                    if rec:
                        rec.add(f"Node {format_rupiah(node.price)} >= minimum: simpan, lanjut ke subtree kiri.",
                                {**_states(examined[:-1], node.price),
                                 **{n.price: "range" for n in found}}, "kiri", comparisons)
                    stack.append(node)
                    node = node.left
                else:
                    if rec:
                        rec.add(f"Node {format_rupiah(node.price)} < minimum: subtree kiri dilewati, ke KANAN.",
                                {**_states(examined[:-1], node.price),
                                 **{n.price: "range" for n in found}}, "kanan", comparisons)
                    node = node.right
            if stack:
                node = stack.pop()
                if node.price <= hi:
                    found.append(node)
                    if rec:
                        rec.add(f"Node {format_rupiah(node.price)} berada dalam rentang: dimasukkan ke hasil.",
                                {**_states(examined, None), **{n.price: "range" for n in found}},
                                "kanan", comparisons)
                    node = node.right
                else:
                    if rec:
                        rec.add(f"Node {format_rupiah(node.price)} > maksimum: subtree kanan dilewati.",
                                {**_states(examined, node.price),
                                 **{n.price: "range" for n in found}}, None, comparisons)
                    node = None
        products = [p for n in found for p in n.products]
        message = (f"{len(found)} node harga ({len(products)} produk) dalam rentang "
                   f"{format_rupiah(lo)} - {format_rupiah(hi)}; {comparisons} node diperiksa.")
        if rec:
            rec.add(message, {n.price: "range" for n in found}, None, comparisons)
        return OperationResult(bool(found), message, comparisons, examined,
                               rec.steps if rec else [], products, found)

    # ------------------------------------------------------------- statistics
    def is_empty(self) -> bool:
        return self.root is None

    def count_nodes(self) -> int:
        """Jumlah node harga unik."""
        return len(self._inorder())

    def count_products(self) -> int:
        """Jumlah seluruh produk."""
        return len(self._id_index)

    def count_leaves(self) -> int:
        return sum(1 for n in self._inorder() if n.is_leaf())

    def height(self) -> int:
        """Tinggi dalam jumlah edge; pohon kosong = -1, root saja = 0."""
        if self.root is None:
            return -1
        levels = 0
        queue: Deque[BSTNode] = deque([self.root])
        while queue:
            levels += 1
            for _ in range(len(queue)):
                node = queue.popleft()
                if node.left is not None:
                    queue.append(node.left)
                if node.right is not None:
                    queue.append(node.right)
        return levels - 1

    def depth(self, price: Any) -> Optional[int]:
        """Kedalaman node (jumlah edge dari root); ``None`` bila harga tidak ada."""
        target = Product.parse_price(price)
        depth = 0
        node = self.root
        while node is not None:
            if target == node.price:
                return depth
            node = node.left if target < node.price else node.right
            depth += 1
        return None

    # -------------------------------------------------------------- validation
    def validation_errors(self) -> List[str]:
        """Daftar pelanggaran invarian BST (kosong bila pohon valid)."""
        errors: List[str] = []
        seen_ids: Dict[str, int] = {}
        stack: List[Tuple[BSTNode, Optional[int], Optional[int]]] = []
        if self.root is not None:
            stack.append((self.root, None, None))
        while stack:
            node, lo, hi = stack.pop()
            if (lo is not None and node.price <= lo) or (hi is not None and node.price >= hi):
                errors.append(f"Node {node.price} melanggar batas ({lo}, {hi}).")
            if not node.products:
                errors.append(f"Node {node.price} tidak memiliki produk.")
            for product in node.products:
                if product.price != node.price:
                    errors.append(f"Produk {product.product_id} berharga {product.price} "
                                  f"tetapi berada di node {node.price}.")
                if product.product_id in seen_ids:
                    errors.append(f"Product ID duplikat: {product.product_id}.")
                seen_ids[product.product_id] = node.price
            if node.left is not None:
                stack.append((node.left, lo, node.price if hi is None else min(hi, node.price)))
            if node.right is not None:
                stack.append((node.right, node.price if lo is None else max(lo, node.price), hi))
        if seen_ids != self._id_index:
            errors.append("Indeks Product ID tidak sinkron dengan isi pohon.")
        return errors

    def validate(self) -> bool:
        """True bila pohon memenuhi seluruh invarian BST."""
        return not self.validation_errors()

    # ---------------------------------------------------------------- snapshot
    def snapshot(self) -> Optional[SnapshotNode]:
        """Salinan struktur (harga + jumlah produk) untuk visualisasi dan riwayat langkah."""
        if self.root is None:
            return None
        top = SnapshotNode(self.root.price, len(self.root.products))
        stack: List[Tuple[BSTNode, SnapshotNode]] = [(self.root, top)]
        while stack:
            src, dst = stack.pop()
            if src.left is not None:
                dst.left = SnapshotNode(src.left.price, len(src.left.products))
                stack.append((src.left, dst.left))
            if src.right is not None:
                dst.right = SnapshotNode(src.right.price, len(src.right.products))
                stack.append((src.right, dst.right))
        return top

    def __len__(self) -> int:
        return self.count_products()


# ------------------------------------------------------------------ utilities
def same_shape(a: Optional[SnapshotNode], b: Optional[SnapshotNode]) -> bool:
    """True bila dua snapshot memiliki bentuk, harga, dan jumlah produk yang sama."""
    stack: List[Tuple[Optional[SnapshotNode], Optional[SnapshotNode]]] = [(a, b)]
    while stack:
        x, y = stack.pop()
        if x is None and y is None:
            continue
        if x is None or y is None or x.price != y.price or x.count != y.count:
            return False
        stack.append((x.left, y.left))
        stack.append((x.right, y.right))
    return True


def linear_search_by_price(products: Sequence[Product], price: int,
                           find_all: bool = False) -> Tuple[List[Product], int]:
    """Pencarian linear pembanding. Mengembalikan (produk cocok, jumlah perbandingan).

    ``find_all=False`` berhenti pada kecocokan pertama; ``True`` memindai seluruh
    daftar. Kompleksitas O(N) dengan N = jumlah produk.
    """
    matches: List[Product] = []
    comparisons = 0
    for product in products:
        comparisons += 1
        if product.price == price:
            matches.append(product)
            if not find_all:
                break
    return matches, comparisons
