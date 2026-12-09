# Panduan Teknis & Akademik Tahap 3 — BFS pada 8-Puzzle

Dokumen ini merangkum arsitektur perangkat lunak, model data, pseudocode yang sejajar dengan kode Python nyata, definisi metrik, pembuktian kebenaran BFS, analisis kompleksitas, serta metodologi pengukuran eksperimental proyek **Kelompok 1 UAS DAA**.

> **Catatan Sumber Acuan & Kemandirian Kode**: Seluruh keputusan teknis dan aturan akademik di bawah ini disusun mengikuti ketentuan **Slide Pertemuan (16) UAS DAA** dan spesifikasi Tahap 3 Kelompok 1. Struktur data antrean (`FIFOQueue`), algoritma pencarian (`BreadthFirstSearchSolver`), pengurutan *Merge Sort* & statistik (`measurement.py`), validasi token (`puzzle.py`), pengurai argumen CLI (`main.py`), serta penulis/pembaca CSV (`csv_writer.py`) diimplementasikan sendiri dari nol tanpa library siap pakai.

---

## 1. Arsitektur Sistem

Proyek dipisahkan menjadi 9 lapisan dengan tanggung jawab tunggal sehingga tidak ada duplikasi logika BFS antara CLI, GUI, simulasi, dan benchmark:

```text
+-------------------------------------------------------------------+
|  Antarmuka Pengguna                                               |
|  - main.py + ui/console.py        (CLI terminal, tanpa Tkinter)   |
|  - main_gui.py + ui/gui/*         (GUI desktop Tkinter/ttk)       |
+---------------------------------+---------------------------------+
                                  | memanggil layanan yang sama
                                  v
+-------------------------------------------------------------------+
|  Layanan Aplikasi & Eksperimen (services/)                        |
|  - application.py       : fasad solve, simulasi, benchmark, ekspor|
|  - experiment.py        : loader JSON, ExperimentRunner           |
|  - measurement.py       : sesi waktu vs sesi memori (tracemalloc) |
|  - benchmark_worker.py  : subprocess worker terisolasi tanpa GUI  |
+-------------------+-----------------------------+-----------------+
                    |                             |
                    v                             v
+-----------------------------------+   +---------------------------+
|  Inti Algoritma & Domain          |   |  Penyimpanan & Data       |
|  - algorithms/bfs.py (BFS tunggal)|   |  - storage/csv_writer.py  |
|  - domain/puzzle.py               |   |  - data/cases.json        |
|  - domain/search_models.py        |   |  - config/experiment.json |
+-----------------------------------+   +---------------------------+
```

Prinsip arsitektur utama:
1. **Satu implementasi BFS**: `BreadthFirstSearchSolver` pada `algorithms/bfs.py` tidak pernah diduplikasi di `ui/console.py` maupun `ui/gui/app.py`.
2. **Loop inti bersih**: Tidak ada `print()`, dialog Tkinter, atau penulisan CSV di dalam loop inti BFS.
3. **Kemandirian CLI**: `ui/__init__.py`, `services/__init__.py`, dan `main.py` tidak pernah mengimpor `tkinter` atau `ui.gui`.

---

## 2. Model 8-Puzzle, Validasi, dan Alasan Pemeriksaan Inversi

### A. Representasi State & Gerakan
- Papan berukuran **3 × 3** direpresentasikan sebagai `tuple[int, ...]` berisi **9 integer** unik `0..8` secara baris demi baris (kiri ke kanan, atas ke bawah).
- `0` adalah **ruang kosong**; `tuple` dipilih karena imutabel dan *hashable* sehingga dapat langsung menjadi kunci pada kamus `records` tanpa risiko mutasi state asal.
- **Goal tetap**: `(1, 2, 3, 4, 5, 6, 7, 8, 0)`.
- **Biaya perpindahan**: seragam sebesar `1` untuk setiap langkah legal.
- **Urutan pembangkitan tetangga wajib**: `UP` (Atas), `DOWN` (Bawah), `LEFT` (Kiri), `RIGHT` (Kanan).
- **Konvensi arah**: Arah gerakan selalu merujuk pada perpindahan **ruang kosong (`0`)**. Misalnya, *ruang kosong bergerak ke kanan (`RIGHT`)* berarti angka di sebelah kanannya bertukar posisi dengan ruang kosong.

### B. Validasi Sebelum BFS (`domain/puzzle.py`)
Sebelum BFS dijalankan, fungsi `validate_state()` dan `parse_state_text()` memeriksa:
1. Tepat 9 elemen.
2. Setiap elemen bertipe `int` murni — **boolean (`True`/`False`) ditolak secara eksplisit** meskipun di Python `bool` adalah subkelas `int`.
3. Rentang nilai `0..8`, tanpa duplikat dan tanpa angka hilang.

### C. Alasan Pemeriksaan Solvability (Inversion Count)
Sebuah **inversi** adalah pasangan `(i, j)` dengan `i < j`, `state[i] != 0`, `state[j] != 0`, dan `state[i] > state[j]`.

Pada papan berukuran ganjil $3 \times 3$:
- Menggeser ruang kosong secara **horizontal** (`LEFT`/`RIGHT`) tidak mengubah urutan linear ubin bernomor `1..8`, sehingga perubahan jumlah inversi = $0$.
- Menggeser ruang kosong secara **vertikal** (`UP`/`DOWN`) memindahkan satu ubin melewati tepat $2$ ubin lainnya dalam urutan baris-mayor. Hal ini mengubah jumlah inversi sebesar $-2$, $0$, atau $+2$.

Artinya, **paritas (genap/ganjil) jumlah inversi bersifat invarian** pada setiap langkah legal! Karena goal `(1, 2, 3, 4, 5, 6, 7, 8, 0)` memiliki $0$ inversi (**genap**):
- State dengan inversi **genap** berada pada komponen graf yang dapat mencapai goal.
- State dengan inversi **ganjil** (seperti `1 2 3 4 5 6 8 7 0` dengan 1 inversi pada pasangan `(8, 7)`) **tidak mungkin** mencapai goal.

Dengan memeriksa inversi sebelum BFS, program segera melaporkan `UNSOLVABLE` tanpa membuang waktu menelusuri $181.440$ state yang sia-sia; seluruh penghitung pencarian tetap `0` dan waktu BFS dicatat `NA` (bukan `0 ms`).

---

## 3. Pseudocode BFS dan Pemetaannya ke Kode Python

### Pseudocode Sesuai Implementasi Nyata

```text
FUNGSI BFS_CORE(start_state, goal_state, max_seconds, max_states):
  1. start_ns <- perf_counter_ns()
  2. frontier <- FIFOQueue()                  // antrean berantai head-tail O(1) buatan sendiri
  3. records  <- {}                           // markList + parent + move + depth
  4. records[start_state] <- SearchRecord(parent=None, move=None, depth=0)
  5. frontier.append(start_state)
  6. checked <- 0; expanded <- 0; generated <- 0; max_frontier <- 1

  7. SELAMA frontier tidak kosong:
  8.     JIKA diminta batal: kembalikan CANCELLED("Pencarian dibatalkan pengguna.")
  9.     JIKA max_seconds terlewati: kembalikan TIME_LIMIT
 10.     current <- frontier.popleft()
 11.     checked <- checked + 1

 12.     JIKA current == goal_state:          // goal test saat dequeue
 13.         (path, moves) <- REKONSTRUKSI(records, goal_state)
 14.         elapsed_ns <- perf_counter_ns() - start_ns
 15.         kembalikan SOLVED(path, moves, metrik, elapsed_ns)

 16.     expanded <- expanded + 1
 17.     next_depth <- records[current].depth + 1

 18.     UNTUK setiap (move, neighbor) dari GENERATE_NEIGHBORS(current)
         dalam urutan [UP, DOWN, LEFT, RIGHT]:
 19.         generated <- generated + 1
 20.         JIKA diminta batal: kembalikan CANCELLED
 21.         JIKA max_seconds terlewati: kembalikan TIME_LIMIT
 22.         JIKA neighbor sudah ada di records:
 23.             LANJUT                       // parent pertama tidak ditimpa
 24.         JIKA max_states != None DAN len(records) >= max_states:
 25.             kembalikan STATE_LIMIT       // cek hanya sebelum tambah state BARU
 26.         records[neighbor] <- SearchRecord(parent=current, move=move, depth=next_depth)
 27.         frontier.append(neighbor)
 28.         max_frontier <- max(max_frontier, len(frontier))

 29. kembalikan UNSOLVABLE("Antrean pencarian BFS habis...")
```

### Tabel Pemetaan Pseudocode ↔ Kode Python Nyata

| Langkah Pseudocode | File & Simbol Python Nyata |
|---|---|
| Pra-pemeriksaan input & inversi | `algorithms/bfs.py` → `BreadthFirstSearchSolver.solve()` memanggil `validate_state()` & `is_solvable()` di `domain/puzzle.py` |
| Baris 1–6 (inisialisasi timer, `FIFOQueue`, `records`) | `algorithms/bfs.py` → awal `BreadthFirstSearchSolver.solve_core()` & `domain/fifo_queue.py` |
| Baris 7–11 (cek batal/waktu, `popleft`, `checked += 1`) | `algorithms/bfs.py` → awal loop `while frontier:` di `solve_core()` |
| Baris 12–15 (goal test saat dequeue & rekonstruksi) | `algorithms/bfs.py` → blok `if current == goal:` dan `_reconstruct_solution()` |
| Baris 16–18 (`expanded += 1` & bangkitkan tetangga) | `algorithms/bfs.py` → `generate_neighbors(current)` dari `domain/puzzle.py` |
| Baris 19–28 (`generated`, duplikat, `max_states`, catat & enqueue) | `algorithms/bfs.py` → loop `for move, neighbor in generate_neighbors(current):` |
| Baris 29 (antrean habis) | `algorithms/bfs.py` → akhir `solve_core()` |

---

## 4. Class dan Metode Utama

- `BreadthFirstSearchSolver` (`algorithms/bfs.py`):
  - `solve(...)`: memvalidasi batas, input, dan paritas inversi sebelum mendelegasikan ke `solve_core()`.
  - `solve_core(...)`: inti algoritma BFS; setiap pemanggilan membuat struktur data baru sehingga 100% *stateless* antar-pencarian.
  - `_reconstruct_solution(...)`: menelusuri `parent` dari goal mundur ke start, lalu membalik daftar jalur dan gerakan.
- `ApplicationService` (`services/application.py`):
  - `solve_puzzle(...)`, `simulate_bfs(...)`, `run_benchmark(...)`, `export_search_result(...)`, `export_benchmark_report(...)`.
- `ExperimentRunner` (`services/experiment.py`):
  - `run_suite(...)`: menjalankan benchmark via subprocess `services/benchmark_worker.py` (default) atau in-process (untuk pengujian unit).
- `ConsoleApp` (`ui/console.py`) dan `BFSDesktopApp` (`ui/gui/app.py`):
  - Dua antarmuka berbeda yang sama-sama memanggil `ApplicationService`.

---

## 5. Definisi Metrik yang Konsisten

Seluruh metrik berikut digunakan dengan definisi identik di kode, CLI, GUI, dokumentasi, dan CSV:

| Metrik Teknis | Label Indonesia | Definisi Eksak |
|---|---|---|
| `discovered` | State ditemukan | Jumlah state unik dalam `records` (termasuk state awal). |
| `checked` | State diperiksa | Jumlah state yang di-dequeue dari `frontier` dan diperiksa apakah goal (termasuk goal). |
| `expanded` | State dikembangkan | Jumlah state bukan goal yang mulai dikembangkan (tetap terhitung jika berhenti di tengah ekspansi). |
| `generated` | Kandidat dibangkitkan | Total kandidat tetangga legal yang dibangkitkan, termasuk duplikat dan yang ditolak batas state. |
| `max_frontier` | Antrean maksimum | Ukuran maksimum `len(frontier)` sepanjang pencarian (antrean awal berukuran `1` ikut dihitung). |
| `solution_length` | Panjang solusi | Jumlah perpindahan solusi: `len(moves) = len(path) - 1` untuk `SOLVED`, dan `None`/`NA` selain itu. |
| `elapsed_ns` | Waktu inti BFS | Durasi inti BFS dalam nanodetik via `time.perf_counter_ns()` (`ms = ns / 1.000.000`). |
| `peak_bytes` | Puncak memori Python | Puncak alokasi memori Python dari `tracemalloc` (`MiB = bytes / 1.048.576`). |

> **Perhatian Akademik**: Jangan pernah menyamakan `solution_length` dengan `checked`, `generated` dengan `discovered`, `checked` dengan `expanded`, ataupun ukuran antrean akhir dengan `max_frontier`.

---

## 6. Penjelasan Akademik & Pembuktian Terstruktur

### Mengapa BFS Memakai FIFO, `records/markList`, `parent`, dan `depth`?
- **Antrean FIFO (`FIFOQueue` berantai buatan sendiri)**: Menggunakan pointer `_head` dan `_tail` sehingga `append` dan `popleft` berjalan dalam waktu konstan $O(1)$ serta memastikan semua state pada kedalaman $d$ diproses habis sebelum state mana pun pada kedalaman $d+1$ diperiksa.
- **`records` sebagai `markList`/visited**: Ruang keadaan 8-Puzzle merupakan graf siklik (menggeser kosong ke kanan lalu kiri kembali ke state semula). Tanpa pencatatan state yang sudah ditemukan, BFS akan terjebak mengulang state berkali-kali secara eksponensial.
- **Ditandai sebelum enqueue**: Jika penandaan ditunda sampai dequeue, state yang sama dapat masuk antrean berulang kali dari beberapa tetangga pada level yang sama, membengkakkan `frontier` dan berisiko menimpa `parent`.
- **Menyimpan `parent` bukan salinan jalur**: Setiap simpul hanya menyimpan satu referensi `parent` dan satu label `move` (memori $O(1)$ per simpul), alih-alih menyalin seluruh daftar state dari awal ($O(d)$ per simpul di antrean).
- **Pengaruh urutan tetangga (`UP, DOWN, LEFT, RIGHT`)**: Jika terdapat lebih dari satu solusi terpendek dengan panjang sama, mengubah urutan tetangga dapat mengubah solusi optimal mana yang lebih dulu keluar dari antrean, serta mengubah metrik `discovered`/`checked` pada level terakhir, namun **panjang solusi minimum tetap sama**.

### Lima Argumen Kebenaran BFS pada 8-Puzzle

1. **Invarian Validitas State**: State awal tervalidasi sebagai permutasi `0..8`. Fungsi `generate_neighbors()` hanya menukar `0` dengan satu elemen legal di dalam batas baris/kolom `0..2`. Penukaran dua elemen pada permutasi selalu menghasilkan permutasi valid baru tanpa mengubah state asal.
2. **Keunikan Penemuan**: Suatu state $s$ hanya dimasukkan ke `frontier` jika $s \notin \text{records}$, dan langsung dicatat di `records` sebelum `frontier.append(s)`. Karena entri di `records` tidak pernah dihapus atau ditimpa, setiap state unik masuk `frontier` paling banyak **satu kali**.
3. **Kemonotonan Kedalaman pada Antrean (FIFO)**: Basis: `frontier` awal hanya berisi `start` dengan $depth = 0$. Induksi: misalkan elemen dalam `frontier` selalu memiliki kedalaman tak-menurun $d_1 \le d_2 \le \dots \le d_k$ dengan $d_k \le d_1 + 1$. Saat elemen depan ($d_1$) dikeluarkan, semua tetangga barunya memiliki kedalaman $d_1 + 1 \ge d_k$ dan ditambahkan ke belakang antrean. Dengan demikian urutan dequeue selalu berurutan menurut kedalaman tak-menurun.
4. **Keleggalan Jalur `parent`**: Untuk setiap $s \neq \text{start}$ di `records`, $\text{records}[s].\text{parent} = p$ dicatat tepat saat $(move, s)$ dihasilkan dari `generate_neighbors(p)` dengan $\text{depth}(s) = \text{depth}(p) + 1$. Karena kedalaman turun tepat 1 setiap mengikuti `parent`, penelusuran mundur pasti berhenti di `start` (`depth=0`) dan kebalikannya adalah jalur perpindahan legal dari `start` ke $s$.
5. **Optimalitas Kedalaman Goal Pertama**: Karena setiap sisi memiliki bobot `1`, jarak terpendek dari `start` ke `goal` adalah kedalaman minimum $d^*$. Dengan argumen (3), tidak ada state dengan kedalaman $> d^*$ yang dapat dikeluarkan dari `frontier` sebelum seluruh state berjarak $\le d^*$ (termasuk `goal`) ditemukan dan dikeluarkan. Jadi goal pertama yang lolos goal test saat dequeue dijamin memiliki panjang jalur minimum $d^*$.

---

## 7. Analisis Kompleksitas & Contoh Hitungan Papan Tulis

### Definisi Graf Ruang Keadaan
- $V$: himpunan simpul (state unik yang dikunjungi/dijangkau dari `start`).
- $E$: himpunan sisi (transisi legal antar-state). Setiap state 8-Puzzle memiliki derajat $\deg(u) \in \{2, 3, 4\}$ (sudut = 2, tepi = 3, tengah = 4), sehingga $|E| \le 4|V|$.

### Kompleksitas Waktu dan Ruang
- **Kompleksitas Waktu**: $O(|V| + |E|)$ dengan asumsi operasi lookup/insert pada tabel hash (`records`) rata-rata $O(1)$ dan operasi `append`/`popleft` pada `FIFOQueue` berantai pasti $O(1)$. Setiap state di-dequeue paling banyak sekali ($O(|V|)$), dan setiap sisi diperiksa saat ekspansi ($O(|E|)$).
- **Kompleksitas Memori Tambahan**: $O(|V|)$ untuk menyimpan `records` (maksimal $|V|$ entri) dan `frontier` (himpunan bagian dari simpul yang telah ditemukan, ukuran puncak `max_frontier` $\le |V|$).
- **Biaya Rekonstruksi Solusi**: $O(d)$ waktu dan ruang, di mana $d$ adalah `solution_length` (menelusuri $d$ tautan `parent` lalu membalik daftar).
- **Ukuran Ruang Keadaan 8-Puzzle**: Total permutasi 9 ubin adalah $9! = 362.880$. Karena paritas inversi membagi ruang menjadi 2 komponen yang sama besar dan saling terpisah, komponen yang dapat mencapai goal tetap berisi tepat $9! / 2 = 181.440$ state.
  - **Penting**: BFS **tidak selalu mengunjungi seluruh 181.440 state** — untuk kasus dangkal seperti 2 langkah hanya 14 state yang ditemukan, tetapi pada kedalaman besar (misalnya kedalaman 20–31), jumlah state di `records` dan `frontier` tumbuh cepat secara eksponensial terhadap kedalaman karena faktor percabangan efektif.
- **Pemisahan Biaya**: Analisis $O(|V| + |E|)$ dan $O(|V|)$ hanya berlaku untuk algoritma inti BFS, terpisah dari biaya tampilan CLI/GUI, rekaman simulasi, dan ekspor CSV. Satu angka benchmark tidak pernah cukup untuk menyimpulkan kompleksitas asimtotik; analisis kompleksitas dibuktikan secara matematis dan diperkuat tren pertumbuhan pada beberapa kedalaman kasus.

### Contoh Hitungan Papan Tulis — Kasus Utama 2 Langkah (`1 2 3 4 5 6 0 7 8`)

Urutan pemeriksaan: `UP, DOWN, LEFT, RIGHT`, goal test saat dequeue.

1. **Inisialisasi**: `records = {s0 (d=0)}`, `frontier = [s0]`, `max_frontier = 1`.
2. **Dequeue 1 (`s0`, d=0, kosong di (2,0))**: `checked=1`, bukan goal → `expanded=1`. Tetangga legal: `UP -> s1`, `RIGHT -> s2` (`generated=2`, keduanya baru → `discovered=3`, `frontier=[s1, s2]`, `max_frontier=2`).
3. **Dequeue 2 (`s1`, d=1, kosong di (1,0))**: `checked=2`, `expanded=2`. Tetangga: `UP -> s3` (baru), `DOWN -> s0` (duplikat), `RIGHT -> s4` (baru). `generated=5`, `discovered=5`, `frontier=[s2, s3, s4]`, `max_frontier=3`.
4. **Dequeue 3 (`s2`, d=1, kosong di (2,1))**: `checked=3`, `expanded=3`. Tetangga: `UP -> s5` (baru), `LEFT -> s0` (duplikat), `RIGHT -> GOAL` (baru, masuk antrean!). `generated=8`, `discovered=7`, `frontier=[s3, s4, s5, GOAL]`, `max_frontier=4`.
5. **Dequeue 4 (`s3`, d=2, kosong di (0,0))**: `checked=4`, `expanded=4`. Tetangga: `DOWN -> s1` (duplikat), `RIGHT -> s7` (baru). `generated=10`, `discovered=8`, `frontier=[s4, s5, GOAL, s7]`, `max_frontier=4`.
6. **Dequeue 5 (`s4`, d=2, kosong di (1,1))**: `checked=5`, `expanded=5`. Tetangga: 4 legal (1 duplikat `s1`, 3 baru). `generated=14`, `discovered=11`, `frontier=[s5, GOAL, s7, s8, s9, s10]`, `max_frontier=6`.
7. **Dequeue 6 (`s5`, d=2, kosong di (1,1))**: `checked=6`, `expanded=6`. Tetangga: 4 legal (1 duplikat `s2`, 3 baru). `generated=18`, `discovered=14`, `frontier=[GOAL, s7..s13]`, `max_frontier=8`.
8. **Dequeue 7 (`GOAL`, d=2)**: `checked=7` → **GOAL TERCAPAI!** Tidak dikembangkan (`expanded` tetap `6`). Rekonstruksi: `GOAL <- s2 <- s0` → `moves = [RIGHT, RIGHT]`, `solution_length = 2`.

Hasil akhir papan tulis: **`discovered=14`, `checked=7`, `expanded=6`, `generated=18`, `max_frontier=8`, `solution_length=2`** — cocok 100% dengan keluaran program!

---

## 8. Metodologi Pengukuran & Penanganan Kegagalan

### Pemisahan Tiga Mode
1. **Mode Demonstrasi**: Interaktif (CLI menu 4–5, GUI tab Penyelesaian & Simulasi); boleh memakai observer, sorotan papan, dan animasi.
2. **Mode Waktu Formal**: Berjalan di proses worker terisolasi tanpa GUI (`services/benchmark_worker.py`). `tracemalloc` dipastikan nonaktif. Interval `perf_counter_ns()` hanya melingkupi `solve_core` (tanpa startup proses, import, JSON IPC, validasi, atau penulisan CSV). Warm-up dijalankan sebelum pengulangan terukur.
3. **Mode Memori Formal**: Sesi terpisah di proses worker terisolasi. Input dan konfigurasi disiapkan sebelum `tracemalloc.start()`; `tracemalloc.get_traced_memory()` diambil tepat setelah `solve_core` kembali; `tracemalloc.stop()` selalu berada di blok `finally`. Nilai `elapsed_ns` dicatat `NA` agar perlambatan akibat tracing tidak dikira waktu eksekusi formal.

### Ringkasan Statistik & Batas Memori
- Fungsi `summarize_measurements()` memisahkan run `SOLVED` dari run non-`SOLVED` (`TIME_LIMIT`, `STATE_LIMIT`, `UNSOLVABLE`, `INVALID_INPUT`, `CANCELLED`). Tidak pernah ada pencampuran keduanya ke dalam satu median atau rata-rata.
- `memory_evaluation_budget_mib` (`256 MiB`) pada `config/experiment.json` hanyalah **anggaran evaluasi hasil** pengukuran alokasi objek Python, **bukan** batas RAM keras sistem operasi.

### Penanganan Kegagalan & Status
- **Status Algoritma/Validasi**: `SOLVED`, `INVALID_INPUT`, `UNSOLVABLE` (dibedakan antara inversi ganjil sebelum BFS vs antrean habis), `TIME_LIMIT` (kooperatif, bukan bukti unsolvable), `STATE_LIMIT` (dicek hanya sebelum menambah state baru, bukan bukti unsolvable), dan `CANCELLED` (`"Pencarian dibatalkan pengguna."`).
- **Kesalahan Konfigurasi (`ConfigurationError`)**: File JSON hilang/rusak, `max_states < 1` atau boolean, `max_seconds <= 0` / `NaN` / `inf` / boolean dilaporkan tegas sebagai kesalahan konfigurasi, tidak pernah disembunyikan sebagai status algoritma.
