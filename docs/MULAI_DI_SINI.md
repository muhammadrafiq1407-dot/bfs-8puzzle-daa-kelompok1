# Mulai di Sini — Panduan Bertahap 14 Langkah

Panduan ini disusun agar setiap anggota **Kelompok 1** dapat langsung membuka arsip proyek, menjalankan program dari nol, memahami hasilnya, mengekspor CSV, hingga bersiap melakukan pengujian pada 4 laptop (`L1–L4`) dan 1 Android (`A1`).

---

## LANGKAH 1 — Menyiapkan Proyek

- **Tujuan**: Mengekstrak arsip ZIP proyek, membukanya di VS Code, dan memastikan terminal berada di folder proyek yang tepat.
- **Tindakan pengguna**:
  1. Ekstrak file ZIP proyek ke folder pilihan Anda (misalnya `D:\UAS_DAA\bfs_8puzzle_kelompok1`). Hindari mengekstrak langsung di dalam arsip ZIP tanpa *Extract All*.
  2. Buka **VS Code** → pilih menu **File → Open Folder...** → pilih folder hasil ekstraksi (folder yang di dalamnya langsung terlihat `main.py`, `main_gui.py`, `data/`, `config/`, dan `docs/`).
  3. Buka terminal VS Code melalui menu **Terminal → New Terminal** (atau pintasan `` Ctrl+` ``).
  4. Pastikan direktori terminal menunjuk ke folder akar proyek.
- **Perintah terminal**:
  - Windows PowerShell: `Get-Location` lalu `dir`
  - Linux / macOS / Termux: `pwd` lalu `ls`
  - Cek launcher Python yang tersedia:
    - Windows (umum): `python --version` atau `py --version`
    - Linux / macOS: `python3 --version`
    - Android (Termux): `python --version` atau `python3 --version`
- **Tampilan/hasil yang diharapkan**:
  - Daftar file menampilkan `main.py`, `main_gui.py`, `algorithms`, `domain`, `services`, `ui`, `storage`, `data`, `config`, `tests`, `docs`, `results`.
  - Salah satu perintah versi menampilkan misalnya `Python 3.10.x` atau lebih baru (disarankan Python 3.10+).
- **Arti hasil tersebut**: Folder proyek sudah utuh dan interpreter Python siap digunakan. Perhatikan bahwa tidak semua perangkat memakai perintah yang sama (`python`, `py`, atau `python3`); gunakan launcher yang berhasil di perangkat Anda untuk semua langkah berikutnya.
- **Langkah berikutnya**: Lanjut ke Langkah 2 untuk memeriksa kesiapan modul pengujian dan Tkinter.
- **Solusi jika terjadi kesalahan umum**:
  - *`python` tidak dikenali di Windows*: coba `py --version`. Jika keduanya tidak ada, pasang Python resmi dari [python.org](https://www.python.org/downloads/) dan centang **"Add python.exe to PATH"** saat instalasi.
  - *File `main.py` tidak ditemukan*: kemungkinan Anda berada satu level di luar folder proyek; jalankan `cd <nama_folder_proyek>`.

---

## LANGKAH 2 — Memeriksa Kesiapan (Unit Test & Tkinter)

- **Tujuan**: Memverifikasi bahwa seluruh komponen kode berjalan benar di perangkat Anda dan memeriksa apakah GUI Tkinter tersedia.
- **Tindakan pengguna**: Jalankan pengujian otomatis terlebih dahulu, lalu uji ketersediaan Tkinter (khusus laptop yang akan menjalankan GUI).
- **Perintah terminal** (sesuaikan `python` dengan `py` atau `python3` bila perlu):
  ```bash
  python --version
  python -m unittest discover -s tests -p "test_*.py" -v
  python -m tkinter
  ```
- **Tampilan/hasil yang diharapkan**:
  - Pengujian otomatis menampilkan seluruh kasus uji berstatus `ok` dan diakhiri `OK`.
  - Perintah `python -m tkinter` memunculkan jendela uji kecil bertuliskan versi Tcl/Tk (tutup jendela tersebut setelah muncul).
- **Arti hasil tersebut**: Implementasi BFS, validasi, layanan, worker terisolasi, dan ekspor CSV berfungsi normal di perangkat Anda, dan GUI desktop siap dijalankan.
- **Langkah berikutnya**: Lanjut ke Langkah 3 untuk mencoba antarmuka CLI terminal.
- **Solusi jika terjadi kesalahan umum**:
  - **`ModuleNotFoundError: No module named 'tkinter'`**:
    - **JANGAN** menjalankan `pip install tkinter` karena Tkinter bukan paket PyPI, melainkan bagian dari distribusi Python/sistem operasi (sesuai dokumentasi resmi Python untuk modul `tkinter`).
    - **Windows**: Jalankan ulang installer resmi Python → pilih **Modify** → centang **tcl/tk and IDLE** → selesaikan instalasi.
    - **Ubuntu / Debian Linux**: Pasang paket sistem dengan `sudo apt update && sudo apt install python3-tk`.
    - **Fedora**: `sudo dnf install python3-tkinter`.
    - **macOS (Homebrew)**: `brew install python-tk@3.x` (sesuai versi Python) atau gunakan installer resmi dari python.org.
    - **Android (Termux)**: GUI desktop tidak diperlukan; langsung gunakan CLI (`python main.py`).

---

## LANGKAH 3 — Membuka CLI Terminal

- **Tujuan**: Menjalankan antarmuka terminal interaktif dan mengenal struktur menunya.
- **Tindakan pengguna**: Jalankan `main.py` dari terminal pada folder akar proyek.
- **Perintah terminal**:
  ```bash
  python main.py
  ```
  Jika warna tampak berantakan atau garis kotak tidak tampil rapi pada terminal tertentu:
  ```bash
  python main.py --no-color --ascii
  ```
- **Tampilan/hasil yang diharapkan**:
  - Muncul judul **LABORATORIUM EKSPERIMEN BFS — 8-PUZZLE (3x3)**, ringkasan kasus aktif (`C02_STEP2`), batas pencarian, Device ID (`LOCAL_DEV`), dan menu bernomor `1` sampai `9` serta `0. Keluar`.
- **Arti hasil tersebut**: CLI siap digunakan. Setiap submenu memiliki opsi `0` untuk kembali ke menu utama, dan angka `0` pada menu utama menutup program dengan aman.
- **Contoh input yang diterima** (saat nanti memakai menu 3):
  - Dipisahkan spasi: `1 2 3 4 5 6 0 7 8`
  - Dipisahkan koma: `1,2,3,4,5,6,0,7,8`
- **Langkah berikutnya**: Coba membuka antarmuka GUI desktop pada Langkah 4 (khusus laptop).
- **Solusi jika terjadi kesalahan umum**:
  - *Terminal menampilkan karakter aneh di batas kotak*: tambahkan argumen `--ascii --no-color`.

---

## LANGKAH 4 — Membuka GUI Desktop (Khusus Laptop)

- **Tujuan**: Membuka antarmuka grafis desktop Tkinter/ttk dan mengenali 4 bagian utamanya.
- **Tindakan pengguna**: Jalankan `main_gui.py` pada laptop yang memiliki Tkinter dan tampilan desktop.
- **Perintah terminal**:
  ```bash
  python main_gui.py
  ```
- **Tampilan/hasil yang diharapkan**:
  - Terbuka jendela bertema terang akademik berjudul **Laboratorium BFS — 8-Puzzle** dengan 4 tab di bagian atas:
    1. **Penyelesaian** (Area Input & Goal Tetap di kiri, Papan 3×3 & Pemutar Solusi di tengah, Ringkasan Hasil & Metrik di kanan).
    2. **Simulasi BFS** (Visualisasi antrean FIFO, kedalaman, kandidat baru/duplikat).
    3. **Benchmark** (Pengukuran waktu dan memori formal pada proses worker terisolasi).
    4. **Panduan** (Referensi cepat di dalam aplikasi).
- **Arti hasil tersebut**: GUI desktop aktif dan terhubung ke `ApplicationService` serta `BreadthFirstSearchSolver` yang sama persis dengan CLI. Catatan: GUI desktop ditujukan untuk laptop (`L1–L4`), bukan Android.
- **Langkah berikutnya**: Lanjut ke Langkah 5 untuk memilih dan memvalidasi puzzle acuan dua langkah.
- **Solusi jika terjadi kesalahan umum**:
  - *Jendela tampak terlalu besar pada layar kecil*: tarik sudut jendela untuk mengubah ukurannya (layout mendukung resize) atau maksimalkan jendela.
  - *Muncul pesan `[TKINTER TIDAK TERSEDIA]`*: ikuti panduan perbaikan pada Langkah 2 atau gunakan CLI (`python main.py`).

---

## LANGKAH 5 — Memilih Puzzle (Kasus Utama 2 Langkah)

- **Tujuan**: Memuat kasus acuan utama `C02_STEP2` dengan papan:
  ```text
  1 2 3
  4 5 6
  0 7 8
  ```
  baik melalui preset maupun input manual, serta memahami arti angka `0` dan validasi.
- **Tindakan pengguna**:
  - **Di CLI**: Pilih menu `2` (*Pilih contoh puzzle*) → ketik nomor kasus `C02_STEP2` (`3`) → Enter. Atau pilih menu `3` (*Masukkan puzzle sendiri*) → ketik `1 2 3 4 5 6 0 7 8` → Enter.
  - **Di GUI**: Pada tab **Penyelesaian**, pastikan dropdown *Pilih contoh puzzle* menampilkan `C02_STEP2 — Dua Langkah — Contoh Utama (2 Langkah)` (atau ketik langsung angka pada grid 3×3 / kolom teks) → klik tombol **Validasi Input**.
- **Tampilan/hasil yang diharapkan**:
  - Muncul penanda hijau `[VALID]` yang menyatakan state valid dan jumlah inversi = `0` (genap → dapat diselesaikan).
  - Papan menampilkan ruang kosong (`0`) di pojok kiri bawah, sedangkan angka `7` dan `8` berada di sebelah kanannya.
- **Arti hasil tersebut**: Angka `0` selalu melambangkan **ruang kosong**. Karena inversi genap, puzzle termasuk komponen yang dapat mencapai goal `(1, 2, 3, 4, 5, 6, 7, 8, 0)`.
- **Langkah berikutnya**: Periksa batas pencarian dan konfigurasi aktif pada Langkah 6.
- **Solusi jika terjadi kesalahan umum**:
  - *Muncul `[INPUT SALAH]`*: periksa apakah semua angka `0` sampai `8` muncul tepat satu kali tanpa huruf atau pecahan. Gunakan tombol **Kembalikan Contoh** di GUI untuk memulihkan preset.

---

## LANGKAH 6 — Memeriksa Konfigurasi Aktif

- **Tujuan**: Memastikan pengguna mengetahui batas waktu, batas state, Device ID, serta perbedaan mode demonstrasi dan pengukuran formal.
- **Tindakan pengguna**:
  - **Di CLI**: Lihat ringkasan *Batas aktif* di bagian atas menu utama, atau buka menu `9` (*Pengaturan batas pencarian & Device ID*).
  - **Di GUI**: Lihat kolom *Batas waktu (dtk)* dan *Batas state* di panel kiri tab **Penyelesaian**, serta parameter *Warm-up*, *Pengulangan terukur*, dan *Device ID* pada tab **Benchmark**.
- **Tampilan/hasil yang diharapkan**:
  - Default dari `config/experiment.json`: `max_seconds = 30`, `max_states = 200000`, `Device ID = LOCAL_DEV`, `warmup_runs = 2`, `time_runs = 5`, `memory_runs = 3` (ditandai sebagai default pengembangan sementara).
- **Arti hasil tersebut**: Tab *Penyelesaian* dan *Simulasi BFS* (serta menu 4–5 CLI) berjalan dalam **mode demonstrasi/interaktif**, sedangkan pengukuran waktu dan memori formal dilakukan terpisah pada tab *Benchmark* (atau menu 7 CLI).
- **Langkah berikutnya**: Jalankan BFS pada kasus dua langkah di Langkah 7.
- **Solusi jika terjadi kesalahan umum**:
  - *Pesan `Kesalahan Konfigurasi`*: pastikan batas waktu berupa angka positif finite (bukan `0`, negatif, `NaN`, atau `inf`) dan batas state berupa bilangan bulat minimal `1` (atau kosong/`none` untuk tanpa batas).

---

## LANGKAH 7 — Menjalankan BFS

- **Tujuan**: Menjalankan algoritma BFS pada kasus acuan `C02_STEP2` dan membaca seluruh metrik hasilnya.
- **Tindakan pengguna**:
  - **Di CLI**: Pilih menu `4` (*Selesaikan dengan BFS*). Untuk membatalkan proses yang berjalan lama, tekan `Ctrl+C`.
  - **Di GUI**: Klik tombol **Jalankan BFS**. Saat proses berlangsung, bar progres *indeterminate* bergerak dan tombol **Batalkan** menjadi aktif sementara GUI tetap responsif.
- **Tampilan/hasil yang diharapkan**:
  - Status: `Terpecahkan (SOLVED)`
  - Panjang solusi (`solution_length`): `2`
  - State ditemukan (`discovered`): `14`
  - State diperiksa (`checked`): `7`
  - State dikembangkan (`expanded`): `6`
  - Kandidat dibangkitkan (`generated`): `18`
  - Antrean maksimum (`max_frontier`): `8`
  - Gerakan solusi: `Kanan (RIGHT), Kanan (RIGHT)`
- **Arti hasil tersebut**: Baik CLI maupun GUI menghasilkan angka metrik yang 100% identik karena memanggil satu implementasi `BreadthFirstSearchSolver` yang sama.
- **Langkah berikutnya**: Pelajari urutan gerakan solusi pada Langkah 8.
- **Solusi jika terjadi kesalahan umum**:
  - *Hasil berbeda dari angka `14 / 7 / 6 / 18 / 8`*: periksa apakah state awal benar-benar `1 2 3 4 5 6 0 7 8` dan tidak tertukar dengan kasus lain.

---

## LANGKAH 8 — Memahami Solusi

- **Tujuan**: Menelusuri ketiga state pada jalur solusi dan memahami perbedaan panjang solusi (`2`) dengan jumlah state diperiksa (`checked = 7`).
- **Tindakan pengguna**:
  - **Di CLI**: Pilih `1` (*Tampilkan langkah solusi*) setelah solve, atau menu `6` dari menu utama. Gunakan `n`/Enter (berikutnya), `p` (sebelumnya), `a` (daftar ringkas), `0` (kembali).
  - **Di GUI**: Pada bagian *Pemutar Langkah Solusi* di tab **Penyelesaian**, klik **Lihat Solusi** atau gunakan tombol `<< Awal`, `< Seb.`, `Putar`/`Jeda`, `Ber. >`, serta atur slider *Jeda putar (ms)*. Untuk membersihkan hasil, klik **Reset**.
- **Tampilan/hasil yang diharapkan**:
  1. **Langkah 0 (Awal)**: `(1, 2, 3, 4, 5, 6, 0, 7, 8)`
  2. **Langkah 1 (`Kanan / RIGHT`)**: `(1, 2, 3, 4, 5, 6, 7, 0, 8)` — ruang kosong bergerak ke kanan, bertukar tempat dengan angka `7`.
  3. **Langkah 2 (`Kanan / RIGHT`)**: `(1, 2, 3, 4, 5, 6, 7, 8, 0)` — ruang kosong bergerak ke kanan, bertukar tempat dengan angka `8` → **Goal Tercapai**.
- **Arti hasil tersebut**: Panjang solusi optimal adalah **2** perpindahan (3 state pada `path`), sedangkan BFS perlu memeriksa **7** state (`checked = 7`) sebelum goal yang berada pada kedalaman 2 keluar dari antrean FIFO.
- **Langkah berikutnya**: Buka simulasi BFS pada Langkah 9 untuk melihat mengapa 7 state diperiksa.
- **Solusi jika terjadi kesalahan umum**:
  - *Tombol pemutar nonaktif*: pastikan BFS sudah dijalankan dan berstatus `SOLVED`, serta input tidak diubah setelah pencarian selesai.

---

## LANGKAH 9 — Memahami Proses Pencarian (Simulasi BFS)

- **Tujuan**: Mengamati cara kerja antrean FIFO (`frontier`), kedalaman (`depth`), kandidat baru vs duplikat, dan membandingkan luasnya proses pencarian dengan pendeknya jalur solusi.
- **Tindakan pengguna**:
  - **Di CLI**: Pilih menu `5` (*Simulasi proses BFS*). Gunakan `n`, `p`, `j <nomor>`, `r`, `0`.
  - **Di GUI**: Buka tab **Simulasi BFS** (atau klik tombol **Simulasi BFS** di tab Penyelesaian) → klik **Jalankan Simulasi BFS (Kasus Aktif)** → telusuri langkah `1` sampai `7` dengan `< Langkah Sebelumnya` dan `Langkah Berikutnya >`.
- **Tampilan/hasil yang diharapkan**:
  - Langkah 1 (`depth=0`): state awal di-dequeue, menghasilkan 2 kandidat baru (`UP` dan `RIGHT`).
  - Langkah 2–3 (`depth=1`): dua tetangga kedalaman 1 di-dequeue; kandidat yang kembali ke state awal ditandai `DUPLIKAT -> Diabaikan` (tidak menimpa `parent` lama). Pada langkah 3, state goal ditemukan sebagai kandidat `RIGHT` lalu masuk antrean, tetapi **belum** langsung dinyatakan selesai sampai keluar dari antrean.
  - Langkah 4–6 (`depth=2`): tiga state kedalaman 2 lain diperiksa lebih dulu sesuai urutan FIFO.
  - Langkah 7 (`depth=2`): state goal akhirnya keluar dari antrean (`popleft()`) → langsung dikenali sebagai `GOAL` dan tidak dikembangkan lagi!
- **Arti hasil tersebut**: Visualisasi ini terhubung langsung ke loop `while frontier:` pada `algorithms/bfs.py` (`BreadthFirstSearchSolver.solve_core`). Proses pencarian melebar ke seluruh simpul kedalaman 0, 1, dan sebagian kedalaman 2 (`discovered=14`, `checked=7`), sedangkan jalur solusi yang direkonstruksi dari `parent` hanya melewati 3 simpul (`solution_length=2`).
- **Langkah berikutnya**: Uji seluruh kasus tepi dan kondisi khusus pada Langkah 10.
- **Solusi jika terjadi kesalahan umum**:
  - *Muncul peringatan log dibatasi*: untuk kasus yang dalam (misalnya `C06_STEP16`), log simulasi sengaja dibatasi 500 langkah pertama (`config/experiment.json`) agar memori tampilan tetap aman.

---

## LANGKAH 10 — Menguji Kondisi Lain

- **Tujuan**: Memverifikasi perilaku program pada kasus khusus selain kasus 2 langkah.
- **Tindakan pengguna & hasil yang semestinya**:
  1. **Kasus sudah goal (`C00_GOAL`: `1 2 3 4 5 6 7 8 0`)**:
     - Hasil: `SOLVED`, `solution_length = 0`, `discovered = 1`, `checked = 1`, `expanded = 0`, `generated = 0`, `max_frontier = 1`.
  2. **Input salah (`C08_INVALID_DUP` atau ketik manual `1 2 3 a 5 6 7 8 0`)**:
     - Hasil: `INVALID_INPUT`, pesan menjelaskan penyebabnya secara jelas, program **tidak tertutup**, seluruh metrik pencarian `0`, dan waktu BFS `NA`.
  3. **Puzzle inversi ganjil (`C07_UNSOLVABLE`: `1 2 3 4 5 6 8 7 0`)**:
     - Hasil: `UNSOLVABLE` karena inversi = `1` (ganjil), BFS **tidak dijalankan**, metrik pencarian `0`, waktu BFS `NA`, `solution_length = NA`.
  4. **Batas state (`max_states = 1`)**:
     - Uji pada `C02_STEP2` dengan `max_states = 1` → hasil `STATE_LIMIT`, `discovered = 1`, `solution_length = NA`.
     - Uji pada `C00_GOAL` dengan `max_states = 1` → tetap `SOLVED` karena goal ditemukan tanpa perlu menambah state baru!
     - Setelah uji selesai, kembalikan `max_states` ke `200000`.
  5. **Pembatalan (`CANCELLED`)**:
     - Pilih kasus yang lebih dalam (misalnya `C06_STEP16` atau masukkan state acak solvabel yang dalam), klik **Jalankan BFS** lalu segera klik **Batalkan** (atau tekan `Ctrl+C` di CLI).
     - Hasil: status `CANCELLED` dengan keterangan `"Pencarian dibatalkan pengguna."`, **bukan** `UNSOLVABLE`.
- **Arti hasil tersebut**: Setiap status memiliki makna dan batas penanganan yang tegas.
- **Langkah berikutnya**: Jalankan pengukuran waktu dan memori formal pada Langkah 11.

---

## LANGKAH 11 — Menjalankan Pengukuran Lokal (Waktu & Memori Terpisah)

- **Tujuan**: Mengukur waktu inti BFS (`perf_counter_ns`) dan puncak alokasi memori Python (`tracemalloc`) secara terpisah dan bersih.
- **Tindakan pengguna**:
  - **Di CLI**: Buka menu `7` (*Pengukuran waktu dan memori*) → pilih `3` untuk mode **WAKTU** seluruh kasus benchmark bawaan → kemudian ulangi menu `7` → pilih `4` untuk mode **MEMORI**.
  - **Atau via perintah langsung**:
    ```bash
    python main.py --benchmark time --device LOCAL_DEV --export
    python main.py --benchmark memory --device LOCAL_DEV --export
    ```
  - **Di GUI**: Buka tab **Benchmark** → pastikan `Device ID = LOCAL_DEV` → pilih mode **Waktu** → klik **Jalankan Benchmark Terisolasi** → setelah selesai, ganti ke mode **Memori** dan jalankan lagi.
- **Tampilan/hasil yang diharapkan**:
  - Bar progres naik sesuai jumlah kasus yang benar-benar selesai (`1/7`, `2/7`, ..., `7/7`).
  - Tabel ringkasan menampilkan metrik deterministik (`discovered`, `checked`, `max_frontier`), median/min/maks waktu inti BFS (ms) pada mode waktu, dan median/min/maks puncak alokasi Python (MiB) pada mode memori beserta evaluasi anggaran (`256 MiB`).
- **Arti hasil tersebut**:
  - Interval waktu diukur **hanya pada inti BFS** (`solve_core`), tanpa parsing, validasi, animasi, GUI, atau penulisan CSV, dan dijalankan pada proses worker terisolasi (`python -m services.benchmark_worker`).
  - Nilai waktu dan memori bergantung pada perangkat keras dan versi Python masing-masing perangkat, sehingga tidak ada satu angka baku yang dijanjikan.
- **Langkah berikutnya**: Ekspor dan verifikasi file CSV pada Langkah 12.
- **Solusi jika terjadi kesalahan umum**:
  - *Pengukuran berjalan lama jika memasukkan state sangat sulit*: tekan **Batalkan** (GUI) atau `Ctrl+C` (CLI); program hanya menghentikan proses worker miliknya sendiri.

---

## LANGKAH 12 — Mengekspor Hasil ke CSV

- **Tujuan**: Menyimpan seluruh hasil mentah pengulangan ke file CSV nyata dan memahami kolom-kolomnya.
- **Tindakan pengguna**:
  - **Di CLI**: Setelah benchmark pilih `y`, atau buka menu `8` (*Ekspor hasil ke CSV*) → pilih `1` atau `2`.
  - **Di GUI**: Klik tombol **Ekspor CSV** (tab Penyelesaian) atau **Ekspor CSV Benchmark** (tab Benchmark).
- **Tampilan/hasil yang diharapkan**:
  - Program menampilkan jalur absolut file yang benar-benar dibuat di folder `results/`, misalnya:
    `.../results/benchmark_time_local_dev_20261209_143000.csv`.
- **Memastikan file tersimpan**:
  - Windows PowerShell: `dir results\*.csv`
  - Linux / macOS / Termux: `ls -lh results/*.csv`
  - Buka file tersebut di VS Code atau Excel/LibreOffice Calc.
- **Arti kolom penting**:
  - `run_id`, `recorded_at`, `device_id`, `case_id`, `config_version`: identitas eksperimen.
  - `measurement_type`: `demo`, `time`, atau `memory`.
  - `repetition_no`: nomor pengulangan mentah (`1..N`).
  - `status`, `status_reason`, `solution_length`, `discovered`, `checked`, `expanded`, `generated`, `max_frontier`.
  - `elapsed_ns` & `elapsed_ms`: terisi pada mode `time`/`demo`, bernilai `NA` pada mode `memory` dan kasus yang tidak menjalankan BFS.
  - `peak_bytes` & `peak_mib`: terisi pada mode `memory`, bernilai `NA` pada mode `time`/`demo`.
- **Langkah berikutnya**: Pelajari cara menjalankan versi CLI pada Android (`A1`) di Langkah 13.

---

## LANGKAH 13 — Menjalankan pada Android (CLI via Termux)

> **Catatan Kejujuran**: Proyek Tahap 3 belum dijalankan secara fisik pada perangkat Android `A1`. Instruksi di bawah ini mengikuti dokumentasi resmi Termux dan didesain khusus agar CLI berjalan tanpa Tkinter maupun APK Android.

- **Tujuan**: Menyiapkan dan menjalankan pengujian serta CLI 8-Puzzle BFS pada perangkat Android (`A1`).
- **Tindakan pengguna**:
  1. Pasang aplikasi **Termux** dari sumber resmi (F-Droid atau GitHub Releases resmi Termux; hindari versi lama Play Store yang tidak lagi diperbarui).
  2. Buka Termux, perbarui paket, dan pasang Python + utilitas ekstrak bila diperlukan:
     ```bash
     pkg update && pkg upgrade -y
     pkg install python unzip -y
     python --version
     ```
  3. Pindahkan file ZIP proyek ke folder `Download` Android, lalu beri izin akses penyimpanan pada Termux dan salin proyek ke direktori home Termux (disarankan menjalankan di `$HOME` agar performa I/O dan izin file normal):
     ```bash
     termux-setup-storage
     mkdir -p ~/proyek_daa
     cp ~/storage/downloads/bfs_8puzzle_kelompok1_tahap3.zip ~/proyek_daa/
     cd ~/proyek_daa
     unzip bfs_8puzzle_kelompok1_tahap3.zip
     cd bfs_8puzzle_kelompok1
     ```
  4. Jalankan seluruh pengujian otomatis terlebih dahulu:
     ```bash
     python -m unittest discover -s tests -p "test_*.py" -v
     ```
     (Catatan: uji konsistensi GUI akan otomatis dilewati/`skipped` jika Tkinter tidak ada, sedangkan uji CLI tanpa Tkinter tetap berjalan dan lulus.)
  5. Jalankan CLI interaktif (gunakan `--ascii` bila garis kotak kurang rapi di layar ponsel):
     ```bash
     python main.py --ascii
     ```
  6. Jalankan benchmark formal untuk perangkat `A1` dan ekspor CSV:
     ```bash
     python main.py --benchmark time --device A1 --ascii --export
     python main.py --benchmark memory --device A1 --ascii --export
     ```
  7. Salin hasil CSV dari Termux ke folder `Download` Android agar mudah dikirim ke kelompok:
     ```bash
     cp results/*.csv ~/storage/downloads/
     ```
- **Arti hasil tersebut**: Android menjalankan implementasi BFS, dataset kasus, dan skema CSV yang **100% sama** dengan keempat laptop, tanpa perlu membangun aplikasi Android atau GUI khusus.
- **Solusi jika terjadi kesalahan umum**:
  - *`Permission denied` saat mengakses `~/storage/downloads`*: jalankan ulang `termux-setup-storage` dan setujui izin penyimpanan di Android.
  - *Jangan menjalankan `main_gui.py` di Termux*: gunakan selalu `main.py`.

---

## LANGKAH 14 — Menyiapkan Pengujian Lintas 5 Perangkat (Tahap Lanjutan)

- **Tujuan**: Memastikan data eksperimen dari 4 laptop (`L1`, `L2`, `L3`, `L4`) dan 1 Android (`A1`) sah untuk dibandingkan pada tahap berikutnya.
- **Tindakan pengguna**:
  1. Pastikan seluruh 5 perangkat memakai **versi source code, commit/ZIP, `data/cases.json`, urutan gerakan (`UP, DOWN, LEFT, RIGHT`), dan `config/experiment.json` yang identik**.
  2. Kunci nilai `warmup_runs`, `time_runs`, `memory_runs`, `max_seconds`, dan `max_states` bersama kelompok sebelum pengambilan data resmi, lalu ubah `is_temporary_dev_default` menjadi `false` dan naikkan `config_version` (misalnya `final-v1.0`).
  3. Salin `config/devices_template.json` menjadi catatan perangkat nyata kelompok dan isi spesifikasi CPU, RAM, OS, dan versi Python langsung dari masing-masing perangkat (`L1`, `L2`, `L3`, `L4`, `A1`) — **jangan mengarang spesifikasi**.
  4. Pada setiap perangkat, gunakan `--device L1`, `--device L2`, `--device L3`, `--device L4`, atau `--device A1` secara tepat (jangan memakai `LOCAL_DEV` untuk data akhir anggota).
  5. Simpan file CSV hasil setiap perangkat secara terpisah (misalnya folder `results/L1/`, `results/L2/`, ..., `results/A1/`) untuk diolah bersama pada laporan akhir dan presentasi UAS.
- **Catatan**: Pelaksanaan eksperimen pada kelima perangkat nyata, analisis perbandingannya, penyusunan PPT, dan laporan akhir UAS merupakan **langkah lanjutan setelah Tahap 3 selesai**.
