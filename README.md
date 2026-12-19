# Analisis Kinerja dan Kelayakan Algoritma Breadth-First Search (BFS) — 8-Puzzle (3×3)

Proyek **Ujian Akhir Semester (UAS)** Mata Kuliah **Desain dan Analisis Algoritma (DAA)**, Semester III, Tahun Akademik **2026/2027**, **Program Studi Teknik Informatika, Fakultas Sains dan Teknologi, Universitas Islam Negeri Sultan Syarif Kasim Riau, Pekanbaru**.

- **Judul Laporan**: *Analisis Kinerja dan Kelayakan Algoritma Breadth-First Search (BFS) dalam Penyelesaian Permasalahan 8-Puzzle pada Perangkat Laptop dan Android*
- **Dosen Pengampu**: Ibu Yusra, S.T., M.T.
- **Algoritma**: Breadth-First Search (BFS) — diimplementasikan secara mandiri dari nol
- **Masalah**: 8-Puzzle ukuran 3×3 dengan konfigurasi tujuan tetap `(1, 2, 3, 4, 5, 6, 7, 8, 0)`
- **Cakupan Pengujian**: 4 Laptop Windows (`L1`–`L4`) dan 1 Ponsel Android via Termux (`A1`) — **440 observasi terpadu** (17 Desember 2026)
- **Dokumen Laporan**: [`Laporan_Analisis_UAS_DAA_Kelompok1.pdf`](Laporan_Analisis_UAS_DAA_Kelompok1.pdf) · [`Laporan_Analisis_UAS_DAA_Kelompok1.docx`](Laporan_Analisis_UAS_DAA_Kelompok1.docx)
- **Repositori**: `https://github.com/muhammadrafiq1407-dot/bfs-8puzzle-daa-kelompok1`

---

## Anggota Kelompok 1 — Kelas 3B

| No | Nama | NIM | ID Perangkat | Tanggung Jawab Utama |
|---|---|---|---|---|
| 1 | Fatimah Azzahra | 12550120340 | `A1` | Moderator, koordinasi, perumusan masalah, metodologi, dan integrasi data Android (Termux) |
| 2 | Rafli Putra Armansyah | 12550111114 | `L3` | Pemodelan graf, perancangan algoritma, simulasi, dan penurunan kompleksitas |
| 3 | M. Ronald Albert | 12550110969 | `L1` | Implementasi Python, struktur data, antarmuka CLI/GUI, dan pengukuran |
| 4 | Muhammad Rafiq Al-ghifari | 12550111036 | `L4` | Validasi input, analisis inversi, optimalitas jalur, serta skenario pembatasan |
| 5 | Shelfia Rahmadani | 12550120335 | `L2` | Perbandingan waktu & memori, analisis kelayakan, dan perumusan kesimpulan |

---

## 1. Gambaran Umum & Tujuan Proyek

Permasalahan **8-Puzzle** menuntut pencarian urutan pergeseran legal dengan jumlah langkah minimum dari susunan awal menuju susunan tujuan `(1, 2, 3, 4, 5, 6, 7, 8, 0)`. Karena setiap perpindahan memiliki biaya seragam satu, **Breadth-First Search (BFS)** menjamin ditemukannya jalur terpendek dengan menelusuri simpul berdasarkan urutan kedalaman (*level-by-level*).

Proyek ini dirancang untuk:
1. Memodelkan papan 8-Puzzle 3×3 dan aturan pergeseran legal sebagai graf ruang keadaan tak berarah.
2. Mengimplementasikan BFS beserta antrean berantai **FIFO (`FIFOQueue`)** dan pencatatan induk (`records`) agar jalur solusi dapat direkonstruksi secara presisi.
3. Membuktikan kebenaran dan optimalitas BFS serta menurunkan kompleksitas waktu $O(V + E)$ dan ruang $O(V)$.
4. Mengukur dan membandingkan **waktu eksekusi inti (`perf_counter_ns`)** dan **puncak alokasi memori Python (`tracemalloc`)** secara terpisah pada lima perangkat berbeda (`L1`–`L4` dan `A1`).
5. Menilai kelayakan penggunaan BFS ketika dihadapkan pada batas waktu, batas jumlah state tersimpan, dan anggaran evaluasi memori (`256 MiB`).

> **Kemandirian Implementasi**: Seluruh komponen inti — algoritma **BFS**, antrean berantai **`FIFOQueue` ($O(1)$)**, validasi & pengurai teks input, pengurutan ***Merge Sort*** & perhitungan statistik manual, *parser* argumen CLI, serta penulis/pembaca CSV RFC 4180 — dibangun dari nol tanpa paket eksternal.

---

## 2. Fitur Utama

- **Satu Implementasi Inti BFS**: Digunakan secara konsisten oleh CLI, GUI, simulasi, *worker* benchmark, dan skrip eksperimen terpadu `uji_semua.py`.
- **Validasi Input Ketat & Analisis Inversi**: Menolak input tidak valid (panjang salah, duplikat, huruf, pecahan, boolean) dan mendeteksi konfigurasi berparitas ganjil (`UNSOLVABLE`) sebelum BFS dijalankan.
- **CLI Terminal Adaptif (`main.py`)**: Mendukung mode interaktif (menu `0`–`9`) dan non-interaktif lewat argumen baris perintah, dilengkapi opsi `--no-color` dan `--ascii`, serta berjalan penuh **tanpa Tkinter** (ramah Android Termux).
- **GUI Desktop 5 Tab (`main_gui.py`)**: Menggunakan Tkinter/ttk bertema terang akademik dengan lima tab fungsional:
  1. **Selesaikan Puzzle** — input papan, validasi, hasil metrik, dan pemutar langkah solusi.
  2. **Cara Kerja BFS (Simulasi)** — inspeksi bertahap antrean *frontier*, *records*, dan kandidat tetangga.
  3. **Uji Waktu & Memori (UAS)** — benchmark terisolasi yang berjalan non-blocking dan dapat dibatalkan.
  4. **Panduan Mudah** — ringkasan cara pakai, aturan permainan, dan penjelasan metrik.
  5. **Pohon Pencarian BFS (FIFO)** — visualisasi pohon pencarian vertikal (*Level 0 → Goal*) dinamis dengan kurva Bézier, animasi sapuan antrean FIFO, sorotan jalur solusi, *toggle* mode ringkas & simpul *visited*, *zoom/fit-to-screen*, panel detail `g(n)/h(n)/f(n)`, dan perbandingan cabang (`ui/gui/tree_tab.py`).
- **Pengukuran Formal Terpisah & Terisolasi**: Memisahkan sesi pengukuran waktu (`tracemalloc` nonaktif) dari sesi pengukuran memori (`tracemalloc` aktif dengan blok `finally`), baik melalui proses *worker* (`python -m services.benchmark_worker`) maupun skrip terpadu `uji_semua.py`.
- **Ekspor CSV Lengkap**: Menyimpan seluruh baris pengulangan mentah ke folder `results/` (atau `~/storage/downloads/` pada Termux bila tersedia) dengan penanda `NA` untuk metrik yang tidak berlaku.

---

## 3. Dataset Pengujian & Hasil Eksperimen Ringkas

Dataset versi `1.0.0` (`data/cases.json`) terdiri atas 9 kasus yang digunakan seragam pada seluruh perangkat:

| Kode | Papan Awal | Inversi | Target Status | Langkah Optimal | Fokus Pengujian |
|---|---|---|---|---|---|
| `C00` | `123 / 456 / 780` | 0 | `SOLVED` | 0 | Kasus batas (sudah tujuan) |
| `C01` | `123 / 456 / 708` | 0 | `SOLVED` | 1 | Satu gerakan `RIGHT` |
| `C02` | `123 / 456 / 078` | 0 | `SOLVED` | 2 | Contoh utama & simulasi pohon |
| `C03` | `123 / 506 / 478` | 2 | `SOLVED` | 4 | Percabangan ruang kosong di tengah |
| `C04` | `236 / 158 / 470` | 8 | `SOLVED` | 8 | Kedalaman menengah A |
| `C05` | `420 / 516 / 738` | 8 | `SOLVED` | 12 | Acak terkendali (kedalaman 12) |
| `C06` | `251 / 673 / 048` | 8 | `SOLVED` | 16 | Beban terberat & skenario batas `S1`–`S9` |
| `C07` | `123 / 456 / 870` | 1 | `UNSOLVABLE` | NA | Deteksi paritas inversi ganjil |
| `C08` | `123 / 456 / 770` | NA | `INVALID_INPUT` | NA | Deteksi angka 7 ganda & 8 hilang |

### Spesifikasi Lima Perangkat Uji

| ID | Anggota | Perangkat | CPU / SoC (Inti/Utas) | RAM | Sistem Operasi | Python | Lingkungan |
|---|---|---|---|---|---|---|---|
| `L1` | M. Ronald Albert | Lenovo IdeaPad 3 14ARE05 (81W3) | AMD Ryzen 3 4300U (4/4) | 12 GB | Windows 11 Home SL | 3.13.14 | VS Code |
| `L2` | Shelfia Rahmadani | ASUS Gaming V16 V3607VUd | Intel Core 7 240H (10/16) | 16 GB | Windows 11 Home SL | 3.13.7 | VS Code |
| `L3` | Rafli Putra Armansyah | MSI Thin 15 B12UC | Intel Core i7-12650H (10/16) | 24 GB | Windows 11 Home SL | 3.14.0 | VS Code |
| `L4` | Muhammad Rafiq Al-ghifari | Lenovo IdeaPad Slim 3 14IRH10 | Intel Core i7-13620H (10/16) | 16 GB | Windows 11 26H2 | 3.10.11 | VS Code |
| `A1` | Fatimah Azzahra | realme C75 RMX3941 | MediaTek Helio G92 Max (8/8) | 8 GB | Android 15 | 3.13.13 | Termux |

### Ringkasan Temuan Utama (440 Observasi, 17 Desember 2026)

Pengujian terpadu menghasilkan **88 baris per perangkat** (45 kebenaran, 175 waktu, 175 memori, dan 45 skenario pembatasan `C06`) dengan **2 pemanasan waktu, 5 ulangan waktu, dan 5 ulangan memori**:

- **Kebenaran & Optimalitas**: **45/45** uji kebenaran lulus sesuai target. Seluruh **400 jalur `SOLVED`** terverifikasi legal dan memiliki panjang minimum yang cocok dengan pencarian balik independen dari goal (181.440 susunan terjangkau, kedalaman maksimum 31).
- **Biaya Pencarian Identik di Semua Perangkat**:
  - `C02` (2 langkah): `discovered = 14`, `checked = 7`, `expanded = 6`, `generated = 18`, `max_frontier = 8`.
  - `C06` (16 langkah): `discovered = 15.758`, `checked = 10.437`, `expanded = 10.436`, `generated = 28.032`, `max_frontier = 5.322`.
- **Median Waktu Inti `C06` (ms)**:

  | Perangkat | `L3` | `L4` | `L2` | `L1` | `A1` |
  |---|---|---|---|---|---|
  | Median (ms) | **26,73** | 30,97 | 39,16 | 45,99 | 77,87 |

  Dibandingkan `A1`, `L3` menghemat **65,68%** waktu eksekusi pada `C06` (dan **13,70%** dibandingkan `L4`).
- **Median Puncak Alokasi Memori Python `C06` (MiB)**:
  - `L1`, `L2`, `A1`: **3,3372 MiB** · `L4`: **3,3377 MiB** · `L3`: **3,4578 MiB**.
  - Seluruh 175 pengukuran memori berada jauh di bawah anggaran evaluasi **256 MiB** (nilai tunggal tertinggi `3,457905 MiB` ≈ **1,35%** anggaran).
- **Kelayakan Terhadap Pembatasan (`C06`, Skenario `S1`–`S9`)**:
  - **Berhasil 5/5 perangkat**: tanpa batas (`S1`), batas waktu **100 ms** (`S8`), dan batas waktu **1.000 ms** (`S9`).
  - **Berhenti sebelum tujuan 5/5 perangkat**: batas state **10 / 100 / 1.000 / 10.000** (`S2`–`S5`) serta batas waktu **1 ms** (`S6`) dan **10 ms** (`S7`).

Rincian lengkap pembuktian, statistik deskriptif (`mean`, `median`, `min`, `max`, `std`), grafik logaritmik, tabel penerapan 16 gerakan `C06`, dan pembahasan keterbatasan tersedia di [`Laporan_Analisis_UAS_DAA_Kelompok1.pdf`](Laporan_Analisis_UAS_DAA_Kelompok1.pdf).

---

## 4. Struktur Direktori Proyek

| File / Folder | Tanggung Jawab |
|---|---|
| `main.py` | Titik masuk CLI terminal (menu interaktif `0`–`9` & argumen baris perintah) tanpa impor GUI. |
| `main_gui.py` | Titik masuk GUI desktop; memeriksa ketersediaan Tkinter secara aman sebelum membuka jendela. |
| `uji_semua.py` | Skrip eksperimen otomatis terpadu per perangkat (`L1`–`L4`, `A1`, `LOCAL_DEV`) yang menghasilkan 88 observasi CSV per sesi. |
| `domain/fifo_queue.py` | Struktur data antrean berantai `FIFOQueue` ($O(1)$ `append` & `popleft`) buatan sendiri. |
| `domain/puzzle.py` | Model 8-Puzzle 3×3, `GOAL_STATE`, `MOVE_ORDER`, validasi ketat, hitung inversi, solvability, pembangkitan tetangga, Manhattan, dan verifikasi solusi. |
| `domain/search_models.py` | Model data pencarian (`SearchStatus`, `SearchLimits`, `SearchRecord`, `SearchMetrics`, `BFSStepEvent`, `SearchResult`, `ConfigurationError`). |
| `algorithms/bfs.py` | Implementasi tunggal inti algoritma BFS (goal test saat *dequeue*, rekonstruksi jalur via `parent`, batas kooperatif, pembatalan, observer opsional). |
| `services/application.py` | Fasad layanan bersama (`ApplicationService`) untuk memuat kasus/konfigurasi, solve, simulasi, benchmark, dan ekspor CSV. |
| `services/measurement.py` | Sesi pengukuran waktu (`perf_counter_ns`), sesi memori (`tracemalloc` + `finally`), dan ringkasan statistik manual (*Merge Sort*). |
| `services/experiment.py` | Loader JSON, orkestrator `ExperimentRunner` (*subprocess* terisolasi atau *in-process*), dan konversi baris CSV. |
| `services/benchmark_worker.py` | Proses *worker* standalone tanpa GUI (`python -m services.benchmark_worker`). |
| `ui/console.py` | Antarmuka CLI terminal interaktif, pewarnaan lembut, fallback ASCII, simulasi, pemutar langkah, dan benchmark CLI. |
| `ui/gui/theme.py` | Palet warna terang akademik, font sistem, dan konfigurasi gaya `ttk`. |
| `ui/gui/board.py` | Widget kanvas papan 8-Puzzle 3×3 (`PuzzleBoardCanvas`) dengan sorotan ubin bergerak. |
| `ui/gui/app.py` | Aplikasi GUI desktop lengkap 5 tab dengan *worker thread*, `_ThreadSafeMailbox`, dan penutupan aman. |
| `ui/gui/tree_tab.py` | **Tab 5 GUI**: visualisasi interaktif Pohon Pencarian BFS (FIFO) vertikal dengan animasi sapuan antrean, *zoom*, panel detail `g(n)/h(n)/f(n)`, dan perbandingan cabang. |
| `storage/csv_writer.py` | Skema kolom CSV, pemformatan `NA`, pengumpul info sistem faktual, serta penulis/pembaca CSV RFC 4180 manual. |
| `data/cases.json` | Dataset 9 kasus pengujian & benchmark (`C00`–`C08`) beserta bukti optimalitas. |
| `config/experiment.json` | Konfigurasi default aplikasi (`tahap3-v1.0-dev`: goal, urutan gerakan, batas default, anggaran memori 256 MiB). |
| `config/devices_template.json` | Template spesifikasi 5 perangkat pengujian kelompok (`L1`–`L4`, `A1`) dan `LOCAL_DEV`. |
| `tests/` | Pengujian otomatis berbasis `unittest` (`test_puzzle.py`, `test_bfs.py`, `test_application.py`, `test_measurement.py`, `test_experiment.py`). |
| `results/` | Folder keluaran CSV hasil ekspor aplikasi maupun skrip `uji_semua.py`. |
| `docs/` | Dokumentasi pendukung (`MULAI_DI_SINI.md`, `PANDUAN_TAHAP_3.md`, `PANDUAN_DEMO.md`, `HASIL_UJI_LOKAL.md`). |
| `Laporan_Analisis_UAS_DAA_Kelompok1.pdf` | Laporan akhir proyek UAS DAA Kelompok 1 (format PDF, 38 halaman). |
| `Laporan_Analisis_UAS_DAA_Kelompok1.docx` | Dokumen sumber laporan akhir proyek UAS DAA Kelompok 1 (format Word). |

---

## 5. Teknologi

- **Bahasa**: Python 3 (tanpa instalasi dependensi eksternal / *third-party packages*).
- **Implementasi Mandiri**: `FIFOQueue` berantai satu arah (`domain/fifo_queue.py`), *Merge Sort* & statistik manual (`services/measurement.py`), pemecah token & validator teks (`domain/puzzle.py`), *parser* argumen CLI (`main.py`), serta pembaca/penulis CSV RFC 4180 (`storage/csv_writer.py`).
- **Modul Bawaan Python**: `time.perf_counter_ns`, `tracemalloc`, `tkinter`/`ttk` (opsional, khusus GUI desktop), `unittest`, `json`, `csv` (pada `uji_semua.py`), `statistics` (pada `uji_semua.py`), `platform`, `pathlib`, `subprocess`, dan `threading`.

---

## 6. Cara Menjalankan

> Gunakan `python`, `py`, atau `python3` sesuai konfigurasi perangkat Anda.

### A. Menjalankan CLI Terminal (Windows / Linux / macOS / Android Termux)

```bash
python main.py
```

Opsi fallback tanpa warna atau karakter kotak Unicode:

```bash
python main.py --no-color --ascii
```

Menjalankan satu kasus langsung dari baris perintah:

```bash
python main.py --case C02_STEP2
```

### B. Menjalankan GUI Desktop 5 Tab (Laptop)

Pastikan Tkinter tersedia (`python -m tkinter`), lalu jalankan:

```bash
python main_gui.py
```

### C. Menjalankan Pengujian Otomatis (`unittest`)

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

*(Pada lingkungan tanpa layar grafis, 37 pengujian ditemukan: 36 lulus dan 1 uji kesetaraan CLI–GUI dilewati secara otomatis.)*

### D. Menjalankan Eksperimen Terpadu 5 Perangkat (`uji_semua.py`)

```bash
python uji_semua.py
```

Lalu pilih ID perangkat (`L1`, `L2`, `L3`, `L4`, `A1`, atau `LOCAL_DEV`). Anda juga dapat mengirim ID langsung sebagai argumen, misalnya:

```bash
python uji_semua.py LOCAL_DEV
```

Untuk Android (Termux), jalankan `termux-setup-storage` terlebih dahulu bila ingin hasil CSV tersimpan otomatis ke `~/storage/downloads/`; jika tidak tersedia, berkas otomatis disimpan ke `results/`.

### E. Benchmark Formal Terpisah Lewat CLI

```bash
python main.py --benchmark time --device LOCAL_DEV --export
python main.py --benchmark memory --device LOCAL_DEV --export
```

---

## 7. Lokasi Output

- **Ekspor CLI/GUI**: folder `results/` (misalnya `results/solve_c02_step2_YYYYMMDD_HHMMSS.csv`, `results/benchmark_time_local_dev_YYYYMMDD_HHMMSS.csv`).
- **Ekspor `uji_semua.py`**: folder `results/` dengan pola `BFS_<ID>_<Nama>_<YYYYMMDD_HHMMSS>.csv` (contoh: `results/BFS_L4_Rafiq_20261217_164513.csv`), atau `~/storage/downloads/` khusus `A1` di Termux. Mode penulisan `x` mencegah penimpaan berkas yang sudah ada.

---

## 8. Batasan & Catatan Metodologi

1. Analisis berfokus pada algoritma **BFS** untuk **8-Puzzle 3×3** dengan satu papan per kedalaman hingga kedalaman 16 (dari maksimum 31 pada ruang keadaan `9!/2 = 181.440`).
2. Versi Python, sistem operasi, arsitektur prosesor, dan kapasitas RAM berbeda antarperangkat; beban latar belakang serta kebijakan daya tidak dikontrol secara ketat sehingga perbandingan waktu berlaku pada kombinasi perangkat dan perangkat lunak yang diuji.
3. Anggaran memori `256 MiB` adalah **anggaran evaluasi hasil** atas alokasi objek Python (`tracemalloc`), bukan batas RAM keras tingkat sistem operasi.
4. Pemeriksaan batas waktu (`max_seconds`) bersifat **kooperatif** sehingga durasi aktual dapat sedikit melewati ambang batas yang ditentukan.
5. `config/experiment.json` menetapkan `memory_runs: 3` sebagai default antarmuka aplikasi, sedangkan `uji_semua.py` menetapkan `MEMORY_REPETITIONS = 5` secara eksplisit untuk data laporan akhir.

---

## 9. Dokumentasi Tambahan

- [`Laporan_Analisis_UAS_DAA_Kelompok1.pdf`](Laporan_Analisis_UAS_DAA_Kelompok1.pdf) — Laporan akhir lengkap (PDF).
- [`Laporan_Analisis_UAS_DAA_Kelompok1.docx`](Laporan_Analisis_UAS_DAA_Kelompok1.docx) — Berkas Word laporan akhir.
- [`docs/MULAI_DI_SINI.md`](docs/MULAI_DI_SINI.md) — Panduan praktis dari instalasi hingga menjalankan eksperimen.
- [`docs/PANDUAN_TAHAP_3.md`](docs/PANDUAN_TAHAP_3.md) — Penjelasan arsitektur, pseudocode ↔ kode Python, dan pembuktian akademik.
- [`docs/PANDUAN_DEMO.md`](docs/PANDUAN_DEMO.md) — Urutan demonstrasi presentasi UAS Kelompok 1.
- [`docs/HASIL_UJI_LOKAL.md`](docs/HASIL_UJI_LOKAL.md) — Catatan verifikasi pengujian lokal (`LOCAL_DEV`).
