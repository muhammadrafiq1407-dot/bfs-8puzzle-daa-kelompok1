# Hasil Uji Lokal (`LOCAL_DEV`) — Tahap 3

Dokumen ini mencatat secara faktual dan jujur seluruh pengujian yang benar-benar dijalankan pada lingkungan pengembangan lokal (`LOCAL_DEV`), masalah yang ditemukan beserta perbaikannya, serta bagian yang belum dapat diverifikasi pada Tahap 3.

> **Penegasan Penting**: Seluruh angka waktu dan memori di bawah ini berasal dari lingkungan pengembangan `LOCAL_DEV` — **bukan** dari perangkat anggota `L1`, `L2`, `L3`, `L4`, atau `A1`.

---

## 1. Lingkungan Pengujian yang Benar-Benar Digunakan

| Atribut | Nilai Faktual |
|---|---|
| Device ID | `LOCAL_DEV` (lingkungan pengembangan lokal) |
| Sistem Operasi | Windows 10 (`AMD64`) |
| Versi Python | `3.10.11` |
| Versi Tcl/Tk (`tkinter.TkVersion`) | `8.6` |
| Versi Konfigurasi | `tahap3-v1.0-dev` (default pengembangan sementara) |

---

## 2. Pengujian Otomatis (`unittest`)

### Perintah yang Dijalankan
```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

### Ringkasan Hasil
- **Total pengujian dijalankan**: **37 pengujian** (`test_puzzle.py`, `test_bfs.py`, `test_application.py`, `test_measurement.py`, `test_experiment.py`).
- **Status**: **37 lulus (`OK`)**, 0 gagal, 0 error, 0 peringatan.
- **Verifikasi kunci yang lulus**:
  - Struktur data `FIFOQueue` berantai buatan sendiri ($O(1)$ `append` & `popleft`), pengurutan *Merge Sort* & statistik manual, parser argumen CLI manual, serta penulis/pembaca CSV RFC 4180 manual tanpa library siap pakai.
  - Kasus wajib `C00_GOAL` (0 langkah: `discovered=1, checked=1, expanded=0, generated=0, max_frontier=1`).
  - Kasus wajib `C01_STEP1` (1 langkah: `RIGHT`).
  - Kasus wajib utama `C02_STEP2` (2 langkah: `RIGHT, RIGHT`, `discovered=14, checked=7, expanded=6, generated=18, max_frontier=8`).
  - Kasus wajib `C03_STEP4` (4 langkah: `LEFT, DOWN, RIGHT, RIGHT`).
  - Kasus `C07_UNSOLVABLE` (inversi ganjil → `UNSOLVABLE`, `bfs_executed=False`, metrik `0`, waktu `NA`).
  - Validasi input salah (kurang/lebih elemen, duplikat, di luar rentang, pecahan, huruf, kosong, dan **boolean** pada input programatik).
  - Semantik `max_states=1` (`STATE_LIMIT` pada 2 langkah, tetap `SOLVED` pada goal) dan goal yang baru di antrean saat batas tercapai tidak dilaporkan `SOLVED`.
  - Uji `TIME_LIMIT` dengan jam deterministik yang diinjeksi (`DeterministicClock`).
  - Pembatalan mengembalikan `CANCELLED` (`"Pencarian dibatalkan pengguna."`), bukan `UNSOLVABLE`.
  - Reuse satu objek `BreadthFirstSearchSolver` tanpa kebocoran state.
  - Konsistensi metrik identik antara solver, simulasi, CLI, dan GUI (`BFSDesktopApp`).
  - CLI berjalan penuh dalam subprocess terpisah ketika modul `tkinter` diblokir (`sys.modules['tkinter'] = None`).
  - `tracemalloc` selalu dihentikan di blok `finally` bahkan ketika terjadi exception.
  - Ringkasan statistik tidak pernah mencampur `SOLVED` dan run yang terhenti (`TIME_LIMIT`).
  - Worker terisolasi (`python -m services.benchmark_worker`) dan ekspor/baca ulang CSV dengan kolom `NA`.

---

## 3. Pengujian Pengukuran Formal Lokal (`LOCAL_DEV`)

### Perintah yang Dijalankan
```bash
python main.py --benchmark time --device LOCAL_DEV --no-color --ascii --export
python main.py --benchmark memory --device LOCAL_DEV --no-color --ascii --export
```

Konfigurasi aktif: `warmup_runs = 2`, `time_runs = 5`, `memory_runs = 3`, `isolated_worker = true`, `memory_evaluation_budget_mib = 256.0`.

### Ringkasan Hasil Nyata (`LOCAL_DEV`)

| Case ID | Langkah | `discovered` | `checked` | `expanded` | `generated` | `max_frontier` | Median Waktu Inti BFS (ms) | Median Puncak Memori Python (MiB) | Evaluasi Anggaran 256 MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `C00_GOAL` | 0 | 1 | 1 | 0 | 0 | 1 | 0.0015 | 0.0020 | Di bawah anggaran |
| `C01_STEP1` | 1 | 8 | 4 | 3 | 9 | 5 | 0.0127 | 0.0044 | Di bawah anggaran |
| `C02_STEP2` | 2 | 14 | 7 | 6 | 18 | 8 | 0.0244 | 0.0063 | Di bawah anggaran |
| `C03_STEP4` | 4 | 60 | 33 | 32 | 90 | 28 | 0.1033 | 0.0196 | Di bawah anggaran |
| `C04_STEP8` | 8 | 292 | 165 | 164 | 466 | 128 | 0.5255 | 0.0681 | Di bawah anggaran |
| `C05_STEP12` | 12 | 2.492 | 1.568 | 1.567 | 4.226 | 928 | 4.7750 | 0.5189 | Di bawah anggaran |
| `C06_STEP16` | 16 | 15.758 | 10.437 | 10.436 | 28.032 | 5.322 | 33.3290 | 3.3377 | Di bawah anggaran |

Verifikasi file CSV nyata yang dihasilkan:
- Mode waktu: 35 baris mentah (7 kasus × 5 pengulangan), 25 kolom, `peak_bytes = NA`, `peak_mib = NA`.
- Mode memori: 21 baris mentah (7 kasus × 3 pengulangan), 25 kolom, `elapsed_ns = NA`, `elapsed_ms = NA`.

---

## 4. Pengujian Programatik GUI & Verifikasi Ukuran Layar

GUI (`ui/gui/app.py`) diuji secara programatik menggunakan `tk.Tk()` (Tk 8.6):
- Inisialisasi jendela utama + 4 tab berhasil tanpa error.
- Ukuran minimum yang diminta tiap tab: `Penyelesaian` (1081×618), `Simulasi BFS` (1070×568), `Benchmark` (1131×638), `Panduan` (564×426) — muat nyaman pada layar laptop 1366×768.
- Eksekusi tombol `Jalankan BFS` di thread worker non-blocking menghasilkan status `Terpecahkan (SOLVED)` dan metrik identik (`14/7/6/18/8`).
- Pemutar langkah (`_playback_next`) menampilkan langkah 1 dan 2 dengan penjelasan perpindahan ruang kosong yang tepat.
- Simulasi BFS merekam 7 langkah dequeue penuh, dan penutupan jendela (`_on_close`) bersih tanpa error Tcl.

---

## 5. Masalah yang Ditemukan Saat Uji Lokal & Perbaikannya

1. **Ketidaksejajaran judul papan berdampingan pada CLI dengan kode warna ANSI**:
   - *Penyebab*: Padding format string `:<28` dilakukan sesudah membungkus teks dengan kode warna ANSI di `ui/console.py`.
   - *Perbaikan*: Padding dilakukan pada teks polos terlebih dahulu (`f"{left_title:<20}"`) baru dibungkus gaya bold/warna.
2. **Lebar awal tab GUI melebihi layar 1366×768 (`1654×780`)**:
   - *Penyebab*: `uniform="solve_col"` pada `tab_solve` dan banner teks panjang pada `tab_sim` serta `tab_bench` tanpa `wraplength`.
   - *Perbaikan*: Menghapus `uniform`, menambahkan `wraplength=1040` pada banner, menata *Batas pencarian* berdampingan dengan *Goal Tetap*, dan menyetel ukuran jendela default `1180×685`.
3. **Peringatan `ResourceWarning: unclosed file` pada pipa subprocess worker**:
   - *Penyebab*: `process.stdout` dan `process.stderr` pada `services/experiment.py` belum ditutup eksplisit di blok `finally`.
   - *Perbaikan*: Menambahkan penutupan eksplisit `stdin`/`stdout`/`stderr` di blok `finally`.
4. **Deadlock buffer pipa OS (4 KB di Windows) saat worker mengembalikan JSON panjang (`C06_STEP16`)**:
   - *Penyebab*: `process.poll()` menunggu proses selesai sebelum membaca `process.stdout`, sehingga ketika respons JSON 5 pengulangan melebihi 4 KB, proses anak terhenti menunggu pipa dikuras.
   - *Perbaikan*: Menguras `stdout` dan `stderr` secara paralel pada thread pembaca daemon selama polling `process.poll()`, sekaligus tetap mendukung pembatalan pengguna secara responsif.

---

## 6. Bagian yang Belum Dapat Diverifikasi & Checklist Uji Manual

Bagian berikut **belum** diverifikasi secara langsung pada Tahap 3:
1. **Inspeksi visual manusia secara langsung pada jendela GUI** (kontras warna, kenyamanan tombol saat diklik langsung, dan resize manual di layar nyata).
2. **Pengujian fisik pada perangkat Android (`A1`) melalui Termux**.
3. **Pengujian fisik pada 4 laptop anggota (`L1`, `L2`, `L3`, `L4`)** serta kompilasi spesifikasi perangkat nyata.

### Checklist Uji Manual untuk Anggota Kelompok

- [ ] Buka `python main_gui.py` di laptop (resolusi 1366×768 atau lainnya) dan pastikan seluruh 4 tab terbaca tanpa terpotong.
- [ ] Coba resize jendela GUI dan pastikan panel menyesuaikan dengan rapi.
- [ ] Uji tombol **Putar / Jeda** pemutar solusi dan slider kecepatan pada `C03_STEP4` dan `C04_STEP8`.
- [ ] Uji tombol **Batalkan** saat menjalankan benchmark semua kasus di tab **Benchmark**.
- [ ] Uji `python main.py` secara interaktif (menu `1` s.d. `9` dan `0`) di terminal VS Code serta di Termux Android (`A1`).
- [ ] Verifikasi file CSV hasil ekspor di folder `results/` dapat dibuka normal di VS Code / Excel / LibreOffice.
