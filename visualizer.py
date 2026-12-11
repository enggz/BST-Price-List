"""Visualisasi struktur BST dengan Matplotlib.

Modul ini hanya menggambar. Ia membaca ``SnapshotNode`` (hasil
``BinarySearchTree.snapshot()``) dan tidak memiliki logika BST sendiri, sehingga
gambar selalu mencerminkan struktur pohon yang sebenarnya.

Algoritma tata letak (hierarkis, bukan spring layout)
-----------------------------------------------------
* y = -kedalaman node (root paling atas).
* x = posisi subtree ("tidy tree" ala Reingold-Tilford): setiap subtree dihitung
  kontur kiri/kanannya per kedalaman, subtree kanan digeser hingga jarak ke
  subtree kiri minimal satu slot di SETIAP kedalaman, lalu parent diletakkan di
  tengah kedua anaknya. Anak kiri selalu di kiri parent, anak kanan di kanan
  parent, dan tidak ada dua node yang bertumpuk. Pohon yang seimbang menjadi
  jauh lebih ramping daripada tata letak berbasis urutan inorder.
* Untuk pohon sangat besar (> ``TIDY_NODE_LIMIT`` node) dipakai cadangan berbasis
  urutan inorder (x = nomor urut inorder) yang juga bebas tumpang tindih.

Lebar slot dihitung dari lebar label sehingga kotak node tidak bertumpuk.
Satuan koordinat adalah inci, jadi ukuran gambar (inci) dan font (point) selalu
proporsional; zoom dilakukan dengan mengubah DPI.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from matplotlib.collections import LineCollection
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch, Patch

from bst import SnapshotNode
from product import format_rupiah

# --------------------------------------------------------------------- palette
BACKGROUND = "#FAFBFD"
EDGE_COLOR = "#8793A8"
EDGE_HIGHLIGHT = "#2F6FED"

# peran -> (warna isi, warna teks)
ROLE_COLORS: Dict[str, Tuple[str, str]] = {
    "default": ("#E9EDF4", "#1F2937"),
    "root": ("#F2C94C", "#1F2937"),
    "current": ("#2F6FED", "#FFFFFF"),
    "visited": ("#A8C7FA", "#1F2937"),
    "target": ("#1E9E5A", "#FFFFFF"),
    "inserted": ("#8E44AD", "#FFFFFF"),
    "deleted": ("#D64545", "#FFFFFF"),
    "successor": ("#0FA3B1", "#FFFFFF"),
    "range": ("#F2994A", "#1F2937"),
}

LEGEND_ITEMS: List[Tuple[str, str]] = [
    ("root", "Root"),
    ("current", "Current Node"),
    ("visited", "Visited Node"),
    ("target", "Target Node"),
    ("inserted", "Newly Inserted"),
    ("deleted", "Deleted Node"),
    ("successor", "Successor"),
    ("range", "In Range"),
]

HIGHLIGHT_ROLES = {"visited", "current", "target", "successor"}

# ------------------------------------------------------------- geometry (inci)
BOX_HEIGHT = 0.42
Y_STEP = 0.95
GAP = 0.14
MARGIN_X = 0.55
MARGIN_TOP = 0.55
MARGIN_BOTTOM = 0.4
FONT_SIZE = 9.0
AUTO_FULL_MAX_WIDTH_IN = 15.0   # mode auto: label penuh bila lebar gambar tidak melebihi ini
TIDY_NODE_LIMIT = 2000
LEGEND_MIN_WIDTH_IN = 9.0      # lebar minimum agar legenda tidak terpotong


def short_rupiah(value: int) -> str:
    """Format ringkas: 450000 -> '450rb', 1800000 -> '1,8jt'."""
    value = int(value)
    if value >= 1_000_000:
        text = f"{value / 1_000_000:.2f}".rstrip("0").rstrip(".")
        return text.replace(".", ",") + "jt"
    if value >= 1_000:
        text = f"{value / 1_000:.1f}".rstrip("0").rstrip(".")
        return text.replace(".", ",") + "rb"
    return str(value)


def node_label(price: int, label_mode: str) -> str:
    return format_rupiah(price) if label_mode == "full" else short_rupiah(price)


# ------------------------------------------------------------------- layout
@dataclass
class LayoutNode:
    node: SnapshotNode
    x: float            # posisi horizontal dalam satuan slot (min = 0)
    depth: int
    parent_key: Optional[int]
    key: int


@dataclass
class Metrics:
    label_mode: str
    box_w: float
    x_step: float
    width_in: float
    height_in: float
    count: int
    depth_max: int


def _tidy_x(order: List[Tuple[SnapshotNode, Optional[int]]]) -> Dict[int, float]:
    """Posisi x (satuan slot) tiap node dengan metode kontur subtree.

    ``order`` adalah daftar (node, key_parent) dalam urutan preorder.
    """
    contours: Dict[int, Tuple[List[float], List[float]]] = {}
    offset: Dict[int, float] = {}
    for node, _parent in reversed(order):          # anak selalu diproses sebelum parent
        key = id(node)
        left, right = node.left, node.right
        if left is None and right is None:
            contours[key] = ([0.0], [0.0])
        elif left is not None and right is not None:
            l_left, l_right = contours.pop(id(left))
            r_left, r_right = contours.pop(id(right))
            gap = 1.0
            for k in range(min(len(l_right), len(r_left))):
                gap = max(gap, l_right[k] - r_left[k] + 1.0)
            offset[id(left)], offset[id(right)] = -gap / 2, gap / 2
            new_left, new_right = [0.0], [0.0]
            for k in range(max(len(l_left), len(r_left))):
                lows: List[float] = []
                highs: List[float] = []
                if k < len(l_left):
                    lows.append(l_left[k] - gap / 2)
                    highs.append(l_right[k] - gap / 2)
                if k < len(r_left):
                    lows.append(r_left[k] + gap / 2)
                    highs.append(r_right[k] + gap / 2)
                new_left.append(min(lows))
                new_right.append(max(highs))
            contours[key] = (new_left, new_right)
        else:
            child = left if left is not None else right
            shift = -0.5 if left is not None else 0.5
            c_left, c_right = contours.pop(id(child))
            offset[id(child)] = shift
            contours[key] = ([0.0] + [v + shift for v in c_left], [0.0] + [v + shift for v in c_right])
    absolute: Dict[int, float] = {}
    for node, parent in order:
        key = id(node)
        absolute[key] = 0.0 if parent is None else absolute[parent] + offset[key]
    low = min(absolute.values())
    return {k: v - low for k, v in absolute.items()}


def compute_layout(root: Optional[SnapshotNode], mode: str = "auto") -> List[LayoutNode]:
    """Daftar node (urutan inorder) beserta kedalaman dan posisi x.

    ``mode``: ``tidy`` (kontur subtree), ``inorder`` (x = nomor urut inorder),
    atau ``auto`` (tidy bila node <= TIDY_NODE_LIMIT).
    """
    layout: List[LayoutNode] = []
    if root is None:
        return layout
    preorder: List[Tuple[SnapshotNode, Optional[int]]] = []
    stack: List[Tuple[SnapshotNode, Optional[int]]] = [(root, None)]
    while stack:
        node, parent = stack.pop()
        preorder.append((node, parent))
        if node.right is not None:
            stack.append((node.right, id(node)))
        if node.left is not None:
            stack.append((node.left, id(node)))
    use_tidy = mode == "tidy" or (mode == "auto" and len(preorder) <= TIDY_NODE_LIMIT)
    tidy = _tidy_x(preorder) if use_tidy else {}

    walk: List[Tuple[SnapshotNode, int, Optional[int]]] = []
    stack2: List[Tuple[SnapshotNode, int, Optional[int]]] = []
    cur: Optional[Tuple[SnapshotNode, int, Optional[int]]] = (root, 0, None)
    while stack2 or cur is not None:           # inorder iteratif
        while cur is not None:
            node, depth, parent = cur
            stack2.append(cur)
            cur = (node.left, depth + 1, id(node)) if node.left is not None else None
        node, depth, parent = stack2.pop()
        walk.append((node, depth, parent))
        cur = (node.right, depth + 1, id(node)) if node.right is not None else None
    for index, (node, depth, parent) in enumerate(walk):
        x = tidy[id(node)] if use_tidy else float(index)
        layout.append(LayoutNode(node, x, depth, parent, id(node)))
    return layout


def _span(layout: List[LayoutNode]) -> float:
    return max((n.x for n in layout), default=0.0)


def _metrics_for(layout: List[LayoutNode], mode: str) -> Metrics:
    longest = max((len(node_label(n.node.price, mode)) for n in layout), default=6)
    box_w = longest * 0.078 + 0.22
    x_step = box_w + GAP
    depth_max = max((n.depth for n in layout), default=0)
    width = max(3.2, _span(layout) * x_step + box_w + 2 * MARGIN_X)
    height = max(2.2, depth_max * Y_STEP + BOX_HEIGHT + MARGIN_TOP + MARGIN_BOTTOM)
    return Metrics(mode, box_w, x_step, width, height, len(layout), depth_max)


def compute_metrics(layout: List[LayoutNode], label_mode: str = "auto") -> Metrics:
    """Ukuran gambar. Mode ``auto``: label penuh bila gambar tidak terlalu lebar."""
    if label_mode in ("full", "short"):
        return _metrics_for(layout, label_mode)
    full = _metrics_for(layout, "full")
    return full if full.width_in <= AUTO_FULL_MAX_WIDTH_IN else _metrics_for(layout, "short")


def node_positions(layout: List[LayoutNode], m: Metrics) -> Dict[int, Tuple[float, float]]:
    """Titik tengah (x, y) tiap node dalam inci; dipakai oleh penggambaran dan hit-test klik."""
    return {n.key: (MARGIN_X + m.box_w / 2 + n.x * m.x_step, -n.depth * Y_STEP) for n in layout}


def node_boxes(root: Optional[SnapshotNode], label_mode: str = "auto"
               ) -> List[Tuple[int, float, float, float, float]]:
    """Daftar kotak node (harga, x_tengah, y_tengah, lebar, tinggi) dalam koordinat gambar (inci)."""
    layout = compute_layout(root)
    if not layout:
        return []
    m = compute_metrics(layout, label_mode)
    pos = node_positions(layout, m)
    return [(n.node.price, pos[n.key][0], pos[n.key][1], m.box_w, BOX_HEIGHT) for n in layout]


# ------------------------------------------------------------------ drawing
def draw_on_axes(ax, root: Optional[SnapshotNode],
                 states: Optional[Dict[int, str]] = None,
                 labels: Optional[Dict[int, int]] = None,
                 label_mode: str = "auto",
                 font_size: float = FONT_SIZE) -> Metrics:
    """Gambar pohon pada ``ax``. Satuan data = inci.

    ``states``: harga -> peran warna (lihat ROLE_COLORS).
    ``labels``: harga -> nomor urutan kunjungan (untuk traversal).
    """
    states = states or {}
    labels = labels or {}
    ax.clear()
    ax.set_facecolor(BACKGROUND)
    ax.axis("off")

    layout = compute_layout(root)
    if not layout:
        ax.set_xlim(0, 4)
        ax.set_ylim(0, 2)
        ax.text(2, 1, "Pohon kosong (tidak ada data)", ha="center", va="center",
                fontsize=12, color="#6B7280")
        return Metrics("full", 0, 0, 4, 2, 0, 0)

    m = compute_metrics(layout, label_mode)
    pos = node_positions(layout, m)
    role_of: Dict[int, str] = {n.key: states.get(n.node.price, "") for n in layout}

    # edge (anak terhubung ke parent: dari tepi bawah parent ke tepi atas anak)
    normal, highlighted = [], []
    for n in layout:
        if n.parent_key is None:
            continue
        px, py = pos[n.parent_key]
        cx, cy = pos[n.key]
        seg = [(px, py - BOX_HEIGHT / 2), (cx, cy + BOX_HEIGHT / 2)]
        if role_of[n.key] in HIGHLIGHT_ROLES and role_of[n.parent_key] in HIGHLIGHT_ROLES:
            highlighted.append(seg)
        else:
            normal.append(seg)
    if normal:
        ax.add_collection(LineCollection(normal, colors=EDGE_COLOR, linewidths=1.4, zorder=1))
    if highlighted:
        ax.add_collection(LineCollection(highlighted, colors=EDGE_HIGHLIGHT,
                                         linewidths=2.6, zorder=1.5))

    for n in layout:
        x, y = pos[n.key]
        price = n.node.price
        role = role_of[n.key]
        is_root = n.parent_key is None
        fill_role = role if role in ROLE_COLORS else ("root" if is_root else "default")
        fill, text_color = ROLE_COLORS[fill_role]
        patch = FancyBboxPatch(
            (x - m.box_w / 2, y - BOX_HEIGHT / 2), m.box_w, BOX_HEIGHT,
            boxstyle="round,pad=0,rounding_size=0.11",
            facecolor=fill,
            edgecolor="#111827" if is_root else "#5B667A",
            linewidth=2.2 if is_root else 1.0,
            linestyle="--" if role == "deleted" else "-",
            zorder=2)
        ax.add_patch(patch)
        ax.text(x, y, node_label(price, m.label_mode), ha="center", va="center",
                fontsize=font_size, color=text_color, zorder=3,
                fontweight="bold" if role in ("current", "target", "inserted") else "normal")
        if role == "deleted":
            ax.text(x - m.box_w / 2 + 0.02, y + BOX_HEIGHT / 2, "×", ha="center", va="center",
                    fontsize=font_size + 5, color="#D64545", fontweight="bold", zorder=5)
        if is_root:
            ax.text(x, y + BOX_HEIGHT / 2 + 0.07, "root", ha="center", va="bottom",
                    fontsize=font_size - 2.5, color="#6B7280", zorder=3)
        if n.node.count > 1:   # jumlah produk pada harga duplikat
            ax.text(x + m.box_w / 2 - 0.02, y + BOX_HEIGHT / 2 - 0.01, f"×{n.node.count}",
                    ha="center", va="center", fontsize=font_size - 2, color="white",
                    fontweight="bold", zorder=5,
                    bbox=dict(boxstyle="round,pad=0.18", fc="#374151", ec="white", lw=0.8))
        if price in labels:
            ax.text(x - m.box_w / 2 + 0.02, y - BOX_HEIGHT / 2 + 0.01, str(labels[price]),
                    ha="center", va="center", fontsize=font_size - 2, color="white",
                    fontweight="bold", zorder=5,
                    bbox=dict(boxstyle="circle,pad=0.2", fc="#1E3A8A", ec="white", lw=0.8))

    ax.set_xlim(0, m.width_in)
    ax.set_ylim(-m.depth_max * Y_STEP - BOX_HEIGHT / 2 - MARGIN_BOTTOM,
                BOX_HEIGHT / 2 + MARGIN_TOP)
    ax.set_aspect("equal", adjustable="box")
    return m


def render_tree(fig: Figure, root: Optional[SnapshotNode],
                states: Optional[Dict[int, str]] = None,
                labels: Optional[Dict[int, int]] = None,
                label_mode: str = "auto", title: Optional[str] = None,
                show_legend: bool = False, fit_width_in: Optional[float] = None,
                base_dpi: float = 100.0) -> Metrics:
    """Gambar pohon pada seluruh ``fig`` dan atur ukuran figure sesuai isi (1 unit = 1 inci).

    ``fit_width_in``: bila lebar alami lebih besar, DPI diturunkan agar muat
    (berguna di notebook). GUI mengatur DPI sendiri untuk zoom.
    """
    fig.clear()
    fig.set_facecolor(BACKGROUND)
    layout = compute_layout(root)
    m = compute_metrics(layout, label_mode) if layout else Metrics("full", 0, 0, 4, 2, 0, 0)
    extra_top = 0.35 if title else 0.0
    extra_bottom = 0.55 if show_legend else 0.0
    fig_width = max(m.width_in, LEGEND_MIN_WIDTH_IN) if show_legend else m.width_in
    fig.set_size_inches(fig_width, m.height_in + extra_top + extra_bottom)
    ax = fig.add_axes((0, extra_bottom / (m.height_in + extra_top + extra_bottom), 1,
                       m.height_in / (m.height_in + extra_top + extra_bottom)))
    draw_on_axes(ax, root, states, labels, label_mode)
    if title:
        fig.text(0.5, 1 - 0.18 / (m.height_in + extra_top + extra_bottom), title,
                 ha="center", va="center", fontsize=FONT_SIZE + 3, fontweight="bold",
                 color="#111827")
    if show_legend:
        add_legend(fig)
    dpi = base_dpi
    if fit_width_in is not None and fig_width > fit_width_in:
        dpi = max(20.0, base_dpi * fit_width_in / fig_width)
    fig.set_dpi(dpi)
    return m


def add_legend(fig: Figure, roles: Optional[List[str]] = None) -> None:
    """Tambahkan legenda warna di bagian bawah figure."""
    wanted = roles or [r for r, _ in LEGEND_ITEMS]
    handles = [Patch(facecolor=ROLE_COLORS[r][0], edgecolor="#5B667A", label=label)
               for r, label in LEGEND_ITEMS if r in wanted]
    fig.legend(handles=handles, loc="lower center", ncol=min(len(handles), 8),
               frameon=False, fontsize=FONT_SIZE - 1)
