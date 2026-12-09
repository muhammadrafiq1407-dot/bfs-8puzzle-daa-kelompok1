# Laboratorium Eksperimen BFS — 8-Puzzle (3×3)

Proyek implementasi **Tahap 3 UAS Mata Kuliah Desain dan Analisis Algoritma (DAA)** oleh **Kelompok 1**.

- **Algoritma**: Breadth-First Search (BFS) — diimplementasikan sendiri dari awal.
- **Masalah**: 8-Puzzle ukuran 3 × 3 dengan goal tetap `(1, 2, 3, 4, 5, 6, 7, 8, 0)`.
- **Anggota Kelompok 1**:
  1. Fatimah Azzahra
  2. Rafli Putra Armansyah
  3. M. Ronald Albert
  4. Muhammad Rafiq Al-ghifari
  5. Shelfia Rahmadani
- **Target Pengujian Lintas Perangkat (Tahap Lanjutan)**: 4 Laptop (`L1`, `L2`, `L3`, `L4`) dan 1 Android (`A1`).
- **Batas Pengumpulan**: 23 Desember 2026.

> **Catatan Sumber Acuan & Kemandirian Implementasi**: Proyek ini disusun mengikuti ketentuan teknis **Slide Pertemuan (16) UAS Desain dan Analisis Algoritma** serta spesifikasi teknis Tahap 3 Kelompok 1. Seluruh algoritma dan struktur data utama — termasuk **BFS**, **antrean berantai `FIFOQueue` ($O(1)$)**, **validasi & pemecah token teks**, **pengurutan *Merge Sort* & perhitungan statistik (mean/median)**, **parser argumen CLI**, serta **penulis/pembaca CSV RFC 4180** — dirancang dan diimplementasikan sendiri dari nol tanpa library siap pakai.

---

## 1. Tujuan Proyek

1. Menunjukkan implementasi algoritma **BFS** yang benar secara teoretis dan empiris.
2. Membantu mahasiswa memahami struktur **frontier (antrean FIFO)**, **records/markList**, **parent**, **depth**, dan **rekonstruksi solusi**.
3. Menampilkan langkah penyelesaian 8-Puzzle secara jelas melalui **CLI terminal** dan **GUI desktop**.
4. Menyediakan fasilitas **pengukuran waktu (`perf_counter_ns`)** dan **pengukuran memori Python (`tracemalloc`)** secara terpisah dan terisolasi.
5. Menyiapkan satu basis kode yang konsisten untuk pengujian lanjutan lintas 5 perangkat (`L1–L4` dan `A1`).

---

## 2. Fitur Utama

- **Satu Implementasi Inti BFS**: Dipanggil bersama oleh CLI, GUI, simulasi, dan worker pengukuran.
- **Validasi Input Ketat & Pemeriksaan Inversi**: Menolak input tidak valid (termasuk boolean, pecahan, huruf, duplikat, panjang salah) dan mendeteksi state inversi ganjil (`UNSOLVABLE`) sebelum BFS dijalankan.
- **CLI Terminal Interaktif & Non-Interaktif**: Rapi, adaptif terhadap lebar terminal (termasuk Android Termux), mendukung fallback tanpa warna (`--no-color`) dan karakter ASCII murni (`--ascii`), serta berjalan penuh **tanpa Tkinter**.
- **GUI Desktop Tkinter/ttk**: Tema terang akademik yang lembut, 4 tab terpisah (*Penyelesaian*, *Simulasi BFS*, *Benchmark*, *Panduan*), papan 3×3 dengan sorotan gerakan, pemutar langkah solusi nyata, simulasi BFS terpisah dari solusi, worker non-blocking yang dapat dibatalkan, serta penutupan aman.
- **Pengukuran Formal Terisolasi**: Benchmark dijalankan di proses worker Python terpisah (`python -m services.benchmark_worker`) tanpa GUI, tanpa animasi, dan memisahkan sesi waktu (`tracemalloc` nonaktif) dari sesi memori (`tracemalloc` aktif dengan `finally`).
- **Ekspor CSV Lengkap**: Menyimpan seluruh baris mentah pengulangan dengan nilai `NA` untuk metrik yang tidak diukur ke folder `results/`.

---

## 3. Teknologi

- **Bahasa**: Python 3 (tanpa instalasi paket eksternal apa pun).
- **Struktur Data & Utilitas Buatan Sendiri (Tanpa Library Siap Pakai)**:
  - `FIFOQueue` berantai satu arah (`head` & `tail`, operasi `append` dan `popleft` $O(1)$) di `domain/fifo_queue.py` — menggantikan `collections.deque` dan `queue.Queue`.
  - Pengurutan *Merge Sort* ($O(n \log n)$) serta perhitungan *mean*, *median*, *min*, dan *max* manual di `services/measurement.py` — menggantikan `statistics`.
  - Pemecah token & pengklasifikasi angka manual di `domain/puzzle.py` — menggantikan `re`.
  - Class OOP murni & pemeriksaan *finite* IEEE-754 di `domain/` dan `services/` — menggantikan `dataclasses`, `enum`, `math`, dan `uuid`.
  - Penulis & pengurai CSV RFC 4180 manual di `storage/csv_writer.py` — menggantikan `csv`.
  - Pengurai argumen CLI manual di `main.py` — menggantikan `argparse`.
- **Antarmuka Sistem/Runtime Bawaan Python**: `time.perf_counter_ns` (pengukur waktu), `tracemalloc` (pengukur alokasi memori Python), `tkinter`/`ttk` (GUI desktop), `unittest` (pengujian otomatis), `json`, serta modul sistem dasar (`sys`, `os`, `platform`, `pathlib`, `subprocess`, `threading`).

---

## 4. Struktur File Proyek

| Nama File | Tanggung Jawab | Dipakai Oleh Bagian Mana |
|---|---|---|
| `main.py` | Titik masuk CLI terminal (menu interaktif & argumen baris perintah), tanpa impor GUI. | Pengguna terminal (Windows/Linux/macOS/Android Termux), `tests/test_application.py`. |
| `main_gui.py` | Titik masuk GUI desktop; memeriksa ketersediaan Tkinter secara aman sebelum membuka jendela. | Pengguna desktop (laptop). |
| `domain/__init__.py` | Mengekspor simbol utama paket `domain` termasuk `FIFOQueue`. | `algorithms`, `services`, `ui`, `storage`, `tests`. |
| `domain/fifo_queue.py` | Implementasi struktur data antrean berantai `FIFOQueue` ($O(1)$ `append` & `popleft`) buatan sendiri dari nol. | `algorithms/bfs.py`, `ui/gui/app.py`, `tests/test_puzzle.py`. |
| `domain/puzzle.py` | Model 8-Puzzle 3×3, `GOAL_STATE`, `MOVE_ORDER`, validasi ketat, parser teks, hitung inversi, solvability, pembangkitan tetangga, jarak Manhattan, format papan Unicode/ASCII, verifikasi solusi. | `algorithms/bfs.py`, `services/*`, `ui/*`, `storage/csv_writer.py`, `tests/test_puzzle.py`. |
| `domain/search_models.py` | Definisi `ConfigurationError`, `SearchStatus`, `SearchLimits`, `SearchRecord`, `SearchMetrics`, `NeighborCandidateEvent`, `BFSStepEvent`, `SearchResult`. | `algorithms/bfs.py`, `services/*`, `ui/*`, `storage/csv_writer.py`, `tests/*`. |
| `algorithms/__init__.py` | Mengekspor `BreadthFirstSearchSolver`. | `services/*`, `tests/test_bfs.py`. |
| `algorithms/bfs.py` | Implementasi tunggal inti algoritma BFS (`FIFOQueue` buatan sendiri, `records/markList`, goal test saat dequeue, rekonstruksi solusi via `parent`, batas waktu kooperatif, batas state, pembatalan, observer opsional). | `services/application.py`, `services/measurement.py`, `services/benchmark_worker.py`, `tests/test_bfs.py`. |
| `services/__init__.py` | Mengekspor fasad aplikasi dan layanan eksperimen (tidak mengimpor GUI). | `main.py`, `main_gui.py`, `ui/*`, `tests/*`. |
| `services/application.py` | Fasad layanan bersama (`ApplicationService`) untuk memuat kasus/konfigurasi, solve, simulasi, benchmark, dan ekspor CSV. | `main.py`, `main_gui.py`, `ui/console.py`, `ui/gui/app.py`, `tests/test_application.py`. |
| `services/measurement.py` | Sesi pengukuran waktu (`perf_counter_ns`, `tracemalloc` mati), sesi pengukuran memori (`tracemalloc` + `finally`), dan ringkasan statistik yang memisahkan `SOLVED` vs non-`SOLVED`. | `services/benchmark_worker.py`, `services/experiment.py`, `tests/test_measurement.py`. |
| `services/experiment.py` | Loader JSON (`experiment.json`, `cases.json`), orkestrator `ExperimentRunner` (worker terisolasi subprocess atau in-process), dan konversi ke baris CSV. | `services/application.py`, `ui/console.py`, `ui/gui/app.py`, `tests/test_experiment.py`. |
| `services/benchmark_worker.py` | Proses worker standalone tanpa GUI (`python -m services.benchmark_worker`) yang menerima payload JSON lewat `stdin` dan menulis hasil ke `stdout`. | Dipanggil sebagai subprocess oleh `services/experiment.py`. |
| `ui/__init__.py` | Inisialisasi paket `ui` (sengaja kosong dari impor GUI agar CLI aman tanpa Tkinter). | Python module loader. |
| `ui/console.py` | Antarmuka CLI terminal interaktif (menu 0–9), pewarnaan lembut, fallback ASCII/tanpa warna, tampilan tabel, simulasi berpindah halaman, pemutar langkah, dan benchmark CLI. | `main.py`, `tests/test_application.py`. |
| `ui/gui/__init__.py` | Mengekspor `BFSDesktopApp` dan `launch_gui`. | `main_gui.py`. |
| `ui/gui/theme.py` | Palet warna akademik terang, definisi font bawaan sistem, dan konfigurasi gaya `ttk`. | `ui/gui/board.py`, `ui/gui/app.py`. |
| `ui/gui/board.py` | Widget kanvas papan 8-Puzzle 3×3 (`PuzzleBoardCanvas`) dengan sorotan ubin bergerak dan pembedaan ruang kosong. | `ui/gui/app.py`. |
| `ui/gui/app.py` | Aplikasi GUI desktop lengkap 4 tab (*Penyelesaian*, *Simulasi BFS*, *Benchmark*, *Panduan*), thread worker + `_ThreadSafeMailbox` (`FIFOQueue` + `Lock`), `after()`, job ID, snapshot input, dan penutupan aman. | `main_gui.py`, `tests/test_application.py`. |
| `storage/__init__.py` | Mengekspor utilitas CSV. | `services/application.py`, `services/experiment.py`, `tests/test_experiment.py`. |
| `storage/csv_writer.py` | Definisi skema kolom CSV, pengumpul info Python/OS faktual, pemformatan `NA`, penulis dan pembaca file CSV nyata. | `services/application.py`, `services/experiment.py`, `tests/test_experiment.py`. |
| `data/cases.json` | Dataset 9 kasus pengujian & benchmark (termasuk `C00_GOAL` s.d. `C08_INVALID_DUP`) beserta bukti panjang optimal. | `services/experiment.py` → `services/application.py`. |
| `config/experiment.json` | Konfigurasi eksperimen (versi, goal, urutan gerakan, batas default, warm-up, pengulangan, anggaran evaluasi memori). | `services/experiment.py` → `services/application.py`. |
| `config/devices_template.json` | Template spesifikasi 5 perangkat kelompok (`L1`, `L2`, `L3`, `L4`, `A1`) dan `LOCAL_DEV` tanpa data fiktif. | Dokumentasi & persiapan pengujian lintas perangkat. |
| `tests/__init__.py` | Inisialisasi paket pengujian `unittest`. | Runner `unittest`. |
| `tests/test_puzzle.py` | Uji validasi input, parser teks, inversi, tetangga sudut/tepi/tengah, batas baris, imutabilitas, Manhattan, verifikasi jalur. | `python -m unittest`. |
| `tests/test_bfs.py` | Uji kasus wajib A–H, metrik eksak 2 langkah (`14/7/6/18/8`), `max_states`, `max_seconds` deterministik, pembatalan, validasi batas, reuse solver tanpa kebocoran. | `python -m unittest`. |
| `tests/test_application.py` | Uji konsistensi CLI/simulasi/GUI, ketahanan CLI tanpa Tkinter, input salah tidak menutup program, error JSON rusak. | `python -m unittest`. |
| `tests/test_measurement.py` | Uji pemisahan mode waktu/memori, `tracemalloc` mati saat exception, statistik tidak mencampur `SOLVED` dan terhenti. | `python -m unittest`. |
| `tests/test_experiment.py` | Uji worker terisolasi subprocess, round-trip CSV dan kolom `NA`, serta pembatalan benchmark. | `python -m unittest`. |
| `docs/MULAI_DI_SINI.md` | Panduan praktis pemula sekaligus panduan bertahap 14 langkah lengkap dari instalasi sampai persiapan 5 perangkat. | Seluruh anggota kelompok. |
| `docs/PANDUAN_TAHAP_3.md` | Penjelasan arsitektur, pseudocode ↔ kode Python, definisi metrik, pembuktian akademik, analisis kompleksitas $O(V+E)$, dan metodologi pengukuran. | Pembelajaran & bahan laporan/presentasi. |
| `docs/PANDUAN_DEMO.md` | Naskah urutan demonstrasi presentasi lengkap dengan aksi, hal yang disorot, narasi lisan, dan file kode rujukan. | Presentasi UAS Kelompok 1. |
| `docs/HASIL_UJI_LOKAL.md` | Catatan jujur hasil pengujian lokal (`LOCAL_DEV`), masalah yang ditemukan dan diperbaiki, serta checklist manual. | Verifikasi kualitas & audit proyek. |
| `results/` | Folder penyimpanan file CSV hasil ekspor nyata (dipertahankan dengan `.gitkeep`). | `storage/csv_writer.py`, pengguna. |
| `README.md` | Gambaran menyeluruh proyek, struktur file, dan perintah eksekusi cepat. | Pembaca repositori GitHub / dosen / anggota. |
| `.gitignore` | Mengecualikan `__pycache__`, `.venv`, hasil CSV lokal sementara, dan file `.zip` dari Git. | Git. |

---

## 5. Cara Menjalankan

> Catatan launcher Python: gunakan `python` pada sebagian besar lingkungan Windows/Termux, `py` pada Windows Python Launcher, atau `python3` pada Linux/macOS sesuai hasil pemeriksaan di perangkat Anda.

### A. Menjalankan Pengujian Otomatis (`unittest`)

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

### B. Menjalankan CLI Terminal Interaktif

```bash
python main.py
```

Opsi fallback jika terminal tidak mendukung warna atau kotak Unicode:

```bash
python main.py --no-color --ascii
```

Contoh menjalankan langsung satu kasus dari baris perintah:

```bash
python main.py --case C02_STEP2
```

### C. Menjalankan GUI Desktop (Laptop)

Pastikan Tkinter tersedia (`python -m tkinter`), lalu jalankan:

```bash
python main_gui.py
```

### D. Menjalankan Pengukuran Formal & Ekspor CSV

Mode pengukuran **waktu** (`perf_counter_ns`, `tracemalloc` nonaktif, proses worker terisolasi):

```bash
python main.py --benchmark time --device LOCAL_DEV --export
```

Mode pengukuran **memori** (`tracemalloc` sesi terpisah, proses worker terisolasi):

```bash
python main.py --benchmark memory --device LOCAL_DEV --export
```

Atau jalankan melalui **Menu 7** di CLI maupun tab **Benchmark** di GUI.

---

## 6. Lokasi Output

Seluruh file CSV yang diekspor disimpan di folder `results/` pada direktori akar proyek, misalnya:
- `results/solve_c02_step2_YYYYMMDD_HHMMSS.csv`
- `results/benchmark_time_local_dev_YYYYMMDD_HHMMSS.csv`
- `results/benchmark_memory_local_dev_YYYYMMDD_HHMMSS.csv`

---

## 7. Batasan Program

1. Program berfokus khusus pada eksperimen algoritma **BFS untuk 8-Puzzle 3×3**; tidak mencakup login, basis data, CRUD bisnis, atau server web.
2. Pada tahap ini pengujian baru dilakukan pada lingkungan pengembangan lokal (`LOCAL_DEV`). Pengujian pada 5 perangkat anggota (`L1`, `L2`, `L3`, `L4`, `A1`), analisis perbandingan lintas perangkat, PPT, dan laporan akhir merupakan langkah lanjutan.
3. Anggaran memori pada `config/experiment.json` (`256 MiB`) adalah **anggaran evaluasi hasil** pengukuran alokasi objek Python (`tracemalloc`), **bukan** batas RAM keras tingkat sistem operasi.
4. Pemeriksaan batas waktu (`max_seconds`) bersifat **kooperatif** sehingga waktu aktual dapat sedikit melewati batas konfigurasi.

Untuk panduan langkah demi langkah dari awal sampai memperoleh hasil CSV, silakan langsung buka **[docs/MULAI_DI_SINI.md](docs/MULAI_DI_SINI.md)**.
