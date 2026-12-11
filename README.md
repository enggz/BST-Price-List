# PriceTree

**Implementasi Binary Search Tree (BST) pada Sistem Pencarian dan Pengelolaan Harga Produk**
*Interactive Product Price Management and Search System*

Proyek akademis berbahasa Python yang terdiri dari dua komponen dengan **satu implementasi BST yang sama** (`bst.py`):

1. **Jupyter Notebook** (`main.ipynb`): teori, pseudocode, simulasi, eksperimen, dan analisis.
2. **Aplikasi desktop Tkinter** (`main.py`): manajemen produk, pencarian, visualisasi pohon, dan animasi algoritma langkah demi langkah.

## Anggota Kelompok

| No | Nama | NIM |
|---|---|---|
| 1 | Dhefio Alim Muzakki | 52250014 |
| 2 | Yosef Teofani Tamba | 52250007 |
| 3 | Christian Michael Juliano | 52250011 |
| 4 | Rafael Yogi Septiadi Putra | 52250019 |
| 5 | Refantanur Hunsul Haqib | 52250052 |

## Struktur Proyek

```
PriceTree/
├── main.ipynb          Dokumentasi akademis (23 bagian, sudah berisi output)
├── main.py             Entry point aplikasi Tkinter
├── bst.py              Seluruh operasi BST (manual, iteratif, dengan perekaman langkah)
├── product.py          Model Product, validasi, format Rupiah
├── visualizer.py       Visualisasi pohon (Matplotlib, layout hierarkis)
├── storage.py          Baca/tulis CSV (pandas)
├── controller.py       Lapisan logika: menjaga BST, tabel, dan CSV tetap sinkron
├── pages.py            Halaman-halaman GUI
├── gui_widgets.py      Tema ttk, TreeCanvas (Matplotlib di Tkinter), dialog, tabel
├── dataset/
│   ├── products.csv            CSV kerja (diubah aplikasi)
│   └── products_original.csv   Salinan dataset awal (40 produk, tidak diubah aplikasi)
├── tests/test_bst.py   61 unit test
├── assets/icons/       Ikon aplikasi
└── requirements.txt
```

## 1. Instalasi

Dibutuhkan **Python 3.9+** dengan Tkinter. Windows dan macOS (python.org) sudah menyertakan Tkinter. Pada Linux Debian/Ubuntu: `sudo apt install python3-tk`.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Membuka dan menjalankan Notebook

```bash
jupyter notebook
```

Buka `main.ipynb`, pilih **Kernel → Restart & Run All**. Notebook dijalankan dari folder proyek (otomatis mencari `bst.py`). Seluruh sel berjalan tanpa error; eksperimen ukuran hingga 10.000 data memerlukan sekitar 15-60 detik, terutama karena membangun pohon miring (skenario B) berkompleksitas O(n²).

## 3. Menjalankan aplikasi Tkinter

```bash
python main.py
# opsional: CSV kerja lain
python main.py --csv path/ke/file.csv
```

Saat dibuka, aplikasi memuat `dataset/products.csv` dan memasukkan setiap baris ke BST lewat *insertion*. Jika file tidak ada atau tidak valid, aplikasi tetap terbuka dengan data kosong dan menampilkan alasannya di status bar.

## 4. Fitur utama aplikasi

| Menu | Fungsi |
|---|---|
| **Dashboard** | Total produk, jumlah node harga unik, harga min/maks, tinggi pohon, status sistem, dan pratinjau pohon |
| **Product Management** | Tabel produk (Treeview); Add / Edit / Delete lewat pop-up dengan validasi; Refresh (muat ulang dari CSV), Import CSV, Export CSV |
| **Search** | Cari berdasarkan harga (status, produk, jumlah perbandingan, search path, jalur disorot pada pohon). Cari berdasarkan Product ID dengan pemindaian linear O(n), karena key BST adalah harga |
| **Range Search** | Produk dengan harga min-maks, total hasil, tabel, serta node hasil (oranye) pada pohon |
| **Tree Visualization** | Pohon hierarkis; **klik sebuah node untuk melihat daftar produk pada harga tersebut**, zoom (+/-, Ctrl+roda mouse), scroll/drag, mode "Sesuaikan jendela", pilihan label penuh/ringkas, validasi BST |
| **Traversal** | Inorder, Preorder, Postorder, Level Order; tabel urutan dan slider kunjungan ke-N pada pohon |
| **Simulation** | Animasi Search, Insert, Delete, dan Range: Start, Next, Previous, Reset, Auto Play, kecepatan, riwayat langkah yang dapat diklik |

**Klik node pada pohon** (di semua halaman yang menampilkan pohon) membuka jendela kecil berisi produk pada node itu beserta kedalaman dan anak kiri/kanannya. Kursor berubah menjadi tangan saat berada di atas node. Pada simulasi Insert, produk baru yang belum diterapkan ikut ditampilkan dengan catatan.

**Tentang simulasi.** Langkah-langkah yang ditampilkan adalah rekaman nyata dari algoritma di `bst.py` (bukan animasi terpisah). Insert dan Delete dijalankan pada *salinan* pohon; data asli baru berubah setelah menekan **Terapkan ke Data**, dan aplikasi memverifikasi bahwa struktur akhir sama persis dengan simulasi.

**Warna node:** kuning = root, biru = node sedang diperiksa, biru muda = sudah dilalui, hijau = target, ungu = node baru, merah = node yang dihapus, tosca = successor, oranye = dalam rentang. Badge `×N` pada node menandakan N produk berharga sama.

## 5. Menjalankan unit test

```bash
python -m unittest discover -s tests -v
# atau
pytest
```

## Keputusan Desain dan Koreksi atas Spesifikasi

* **Harga duplikat:** satu node = satu harga + daftar produk. Product ID tetap unik. Penghapusan hanya menghapus produk target; node dihapus bila daftarnya kosong.
* **Tinggi pohon** dihitung dalam jumlah sisi (pohon kosong = -1, hanya root = 0). *n* pada analisis kompleksitas adalah jumlah node harga unik.
* **Algoritma iteratif** (tanpa rekursi) agar aman pada pohon miring 10.000 node.
* **CSV disimpan dengan urutan preorder.** Menyimpan dengan urutan harga akan membuat pohon yang dimuat ulang berubah menjadi *linked list*. Urutan preorder menghasilkan bentuk pohon identik setelah dimuat ulang. Data tetap hanya berupa tabel produk biasa; CSV bukan struktur BST.
* **Tabel kompleksitas** dari spesifikasi dipertahankan. Catatan: semua operasi itu O(h); "rata-rata O(log n)" hanya berlaku bila pohon tidak miring, dan BST biasa **tidak** menyeimbangkan dirinya sendiri.
* **Pencarian Product ID** memakai pemindaian linear (jujur O(n)). Indeks hash internal (`_id_index`) hanya dipakai untuk menjaga keunikan ID serta menemukan harga produk saat delete/update.
* **Layout pohon** memakai metode kontur subtree (Reingold-Tilford), bukan spring layout. NetworkX dipakai di notebook untuk memverifikasi struktur graf.
* **Penyimpanan otomatis:** setiap perubahan ditulis ke `dataset/products.csv`. Untuk mengembalikan data awal, salin `products_original.csv` menjadi `products.csv`.
* Import CSV bersifat atomik: bila ada satu baris tidak valid, seluruh import dibatalkan dan data lama tetap utuh.

## Batasan

* Pengukuran waktu pada notebook bergantung pada mesin dan sebaiknya dibaca sebagai tren; jumlah perbandingan lebih stabil.
* Tampilan GUI diuji secara otomatis di lingkungan Linux tanpa layar (Xvfb). Tampilan font dan ukuran dapat sedikit berbeda di Windows/macOS.
* BST biasa tidak self-balancing; AVL/Red-Black Tree tidak diimplementasikan.
