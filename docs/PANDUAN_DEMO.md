# Panduan Demonstrasi Presentasi — Kelompok 1 UAS DAA

Dokumen ini berisi urutan demonstrasi siap pakai agar presentasi Kelompok 1 berjalan runtut, jelas, dan mudah dipertanggungjawabkan di hadapan dosen serta audiens.

---

## Persiapan Sebelum Presentasi (2 Menit)

1. Buka folder proyek di VS Code dan pastikan terminal aktif berada di folder akar proyek.
2. Siapkan dua jendela yang mudah diakses:
   - Terminal VS Code (untuk menunjukkan uji otomatis & CLI).
   - Jendela GUI Desktop (`python main_gui.py`).
3. Pastikan file yang ingin ditunjukkan kode sumbernya sudah siap dibuka di tab VS Code:
   - `domain/puzzle.py`
   - `algorithms/bfs.py`
   - `services/measurement.py`
   - `services/benchmark_worker.py`

---

## Bagian 1 — Membuktikan Kebenaran Lewat Pengujian Otomatis

- **Tujuan demonstrasi**: Menunjukkan bahwa implementasi BFS, validasi, batas pencarian, isolasi worker, dan kemandirian CLI diverifikasi secara otomatis, bukan sekadar diklaim.
- **Aksi perintah**:
  ```bash
  python -m unittest discover -s tests -p "test_*.py" -v
  ```
- **Hal yang perlu diperhatikan audiens**: Seluruh 36 pengujian lulus (`OK`), termasuk pengujian struktur data `FIFOQueue` buatan sendiri, metrik eksak kasus 2 langkah, pengurutan *Merge Sort* & statistik manual, parser CSV manual, `max_states`, jam deterministik untuk `max_seconds`, dan pengujian CLI tanpa Tkinter.
- **Penjelasan singkat (lisan)**: *"Sebelum masuk ke tampilan, kami menjalankan 36 unit test otomatis untuk memastikan struktur data FIFOQueue buatan sendiri, kontrak BFS, validasi input, penanganan inversi ganjil, batas pencarian, pembatalan, statistik, dan ekspor CSV semuanya terverifikasi."*
- **File kode rujukan**: `tests/test_bfs.py`, `tests/test_application.py`.

---

## Bagian 2 — Demonstrasi GUI Desktop pada Kasus Acuan 2 Langkah (`C02_STEP2`)

- **Tujuan demonstrasi**: Memperlihatkan visualisasi 8-Puzzle, angka metrik eksak, dan pemutar langkah solusi nyata hasil BFS.
- **Aksi klik/perintah**:
  1. Jalankan `python main_gui.py`.
  2. Pada tab **Penyelesaian**, tunjukkan bahwa preset `C02_STEP2` (`1 2 3 4 5 6 0 7 8`) sudah terpilih dan klik **Validasi Input**.
  3. Klik **Jalankan BFS**.
  4. Setelah selesai, klik **Lihat Solusi** (atau tekan `Ber. >` dua kali) untuk memutar transisi langkah 0 → 1 → 2.
- **Hal yang perlu diperhatikan audiens**:
  - Angka `0` adalah ruang kosong.
  - Status `Terpecahkan (SOLVED)` dengan panjang solusi **2** (`Kanan / RIGHT`, `Kanan / RIGHT`).
  - Metrik eksak: `discovered = 14`, `checked = 7`, `expanded = 6`, `generated = 18`, `max_frontier = 8`.
  - Sorotan biru pada ubin yang bertukar tempat dengan ruang kosong (`7`, lalu `8`) hingga menjadi hijau saat mencapai goal.
- **Penjelasan singkat (lisan)**: *"Perhatikan bahwa panjang solusi hanya 2 langkah, tetapi BFS memeriksa 7 state dan menemukan 14 state unik. Ini bukti nyata perbedaan panjang solusi dengan luas pencarian BFS."*
- **File kode rujukan**: `algorithms/bfs.py` (metode `solve_core` dan `_reconstruct_solution`), `ui/gui/app.py`.

---

## Bagian 3 — Membedakan Urutan Pencarian BFS vs Jalur Solusi (Tab Simulasi BFS)

- **Tujuan demonstrasi**: Membantu audiens melihat isi antrean FIFO (`frontier`), kedalaman (`depth`), dan penyaringan duplikat secara konkret.
- **Aksi klik**:
  1. Pindah ke tab **Simulasi BFS**.
  2. Klik **Jalankan Simulasi BFS (Kasus Aktif)**.
  3. Klik **Langkah Berikutnya >** dari langkah 1 hingga langkah 7, berhenti sejenak pada **langkah 3** dan **langkah 7**.
- **Hal yang perlu diperhatikan audiens**:
  - Pada **langkah 2 dan 3**, kandidat yang kembali ke state awal ditandai `DUPLIKAT -> Sudah di records, diabaikan`.
  - Pada **langkah 3**, state Goal masuk ke antrean FIFO sebagai kandidat `RIGHT`, tetapi **belum** langsung menghentikan pencarian karena kontrak goal test dilakukan saat dequeue.
  - Pada **langkah 7**, state Goal akhirnya keluar dari antrean (`popleft()`) dan langsung dinyatakan selesai tanpa dikembangkan lagi.
- **Penjelasan singkat (lisan)**: *"Di sini terlihat jelas peran antrean berantai `FIFOQueue` buatan kami sendiri di `domain/fifo_queue.py` dan kamus `records` sebagai `markList`. State ditandai sebelum masuk antrean agar tidak terjadi duplikasi dan parent pertama tidak pernah ditimpa."*
- **File kode rujukan**: `domain/fifo_queue.py`, `algorithms/bfs.py` (loop `while frontier:` dan pemeriksaan `if neighbor in records:`).

---

## Bagian 4 — Menguji Kasus Khusus (Inversi Ganjil, Input Salah, & Batas State)

- **Tujuan demonstrasi**: Menunjukkan bahwa program menangani kasus non-ideal secara akademik dan tidak crash.
- **Aksi klik**:
  1. Kembali ke tab **Penyelesaian**.
  2. Pilih `C07_UNSOLVABLE` (`1 2 3 4 5 6 8 7 0`) → klik **Jalankan BFS**. Tunjukkan status `UNSOLVABLE` karena inversi ganjil (`1`), metrik `0`, dan waktu BFS `NA (BFS tidak dijalankan)`.
  3. Pilih `C08_INVALID_DUP` (`1 2 3 4 5 6 7 7 0`) → klik **Jalankan BFS**. Tunjukkan status `INVALID_INPUT` dan pesan penyebab (angka 7 duplikat, 8 hilang).
  4. Pilih kembali `C02_STEP2`, ubah *Batas state* menjadi `1`, klik **Jalankan BFS** → tunjukkan `STATE_LIMIT` (`discovered = 1`, `solution_length = NA`). Lalu pilih `C00_GOAL` dengan *Batas state* tetap `1` → tunjukkan tetap `SOLVED`! (Kembalikan batas state ke `200000` sesudahnya.)
- **Hal yang perlu diperhatikan audiens**: Program tidak pernah mengklaim BFS selesai `0 ms` saat BFS tidak dijalankan, dan `STATE_LIMIT` tidak disalahartikan sebagai `UNSOLVABLE`.
- **File kode rujukan**: `domain/puzzle.py` (`validate_state`, `count_inversions`, `is_solvable`), `algorithms/bfs.py`.

---

## Bagian 5 — Pengukuran Formal Terisolasi & Ekspor CSV

- **Tujuan demonstrasi**: Menunjukkan disiplin metodologi pengukuran waktu dan memori serta bukti file CSV nyata.
- **Aksi klik**:
  1. Buka tab **Benchmark**.
  2. Tunjukkan banner isolasi worker (`python -m services.benchmark_worker`) dan `Device ID = LOCAL_DEV`.
  3. Pilih mode **Waktu** → klik **Jalankan Benchmark Terisolasi** → perlihatkan progres naik per kasus nyata dan hasil median waktu (ms) untuk kedalaman 0, 1, 2, 4, 8, 12, dan 16.
  4. Klik **Ekspor CSV Benchmark**, tunjukkan jalur file di `results/`, lalu buka file CSV tersebut di VS Code untuk memperlihatkan kolom `elapsed_ns` terisi dan `peak_bytes = NA`.
  5. Ulangi singkat dengan mode **Memori** (`tracemalloc`) untuk memperlihatkan puncak alokasi Python dalam MiB dan evaluasi terhadap anggaran `256 MiB` (bukan batas RAM keras OS).
- **Penjelasan singkat (lisan)**: *"Pengukuran waktu dan memori dipisahkan agar overhead `tracemalloc` tidak mengotori waktu eksekusi, dan keduanya dijalankan di subprocess Python tanpa GUI agar Tkinter tidak memengaruhi angka benchmark."*
- **File kode rujukan**: `services/measurement.py`, `services/benchmark_worker.py`, `storage/csv_writer.py`.

---

## Bagian 6 — Konsistensi CLI Terminal (Siap untuk Android Termux)

- **Tujuan demonstrasi**: Membuktikan bahwa CLI menggunakan solver yang sama, menghasilkan angka metrik identik dengan GUI, dan siap dipakai di Android melalui Termux.
- **Aksi perintah**:
  ```bash
  python main.py --case C02_STEP2 --ascii --no-color
  ```
  (Atau buka `python main.py` untuk memperlihatkan menu 0–9 sekilas.)
- **Hal yang perlu diperhatikan audiens**: Hasil CLI menampilkan `discovered = 14`, `checked = 7`, `expanded = 6`, `generated = 18`, `max_frontier = 8`, sama persis dengan GUI, dan tetap rapi dalam mode ASCII tanpa warna.
- **File kode rujukan**: `main.py`, `ui/console.py`, `services/application.py`.
