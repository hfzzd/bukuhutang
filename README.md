# BukuHutang

Pencatat hutang-piutang untuk warung dan UMKM Indonesia — lewat terminal, tanpa internet, tanpa ribet.

Banyak warung mencatat hutang pelanggan di buku tulis atau kertas yang mudah hilang. BukuHutang menggantikannya dengan catatan digital sederhana: siapa berhutang berapa, sudah dibayar berapa, dan berapa total piutang yang belum tertagih. Semua data tersimpan lokal di komputer sendiri sebagai JSON.

## Cara jalan

Python 3.9 ke atas, tanpa dependensi tambahan (stdlib saja):

```bash
git clone https://github.com/hfzzd/bukuhutang
cd bukuhutang
python3 -m bukuhutang --version
```

## Contoh pemakaian

Sesi lengkap di bawah ini dijalankan langsung di terminal (keluaran asli, 3 Desember 2026):

```bash
$ python3 -m bukuhutang
Belum ada catatan hutang-piutang.
Mulai dengan: bukuhutang catat "Budi" 50000 --keterangan "belanja sembako"

# Catat pelanggan berhutang Rp50.000 (piutang = orang itu berhutang ke saya)
$ python3 -m bukuhutang catat "Budi" 50000 --tanggal 2026-12-01 --keterangan "belanja sembako"
Tercatat: Piutang Rp50.000 atas nama budi (2026-12-01) — belanja sembako.

# Catat saya berhutang ke pemasok
$ python3 -m bukuhutang catat "Pemasok Beras" 200000 --jenis hutang --tanggal 2026-12-01
Tercatat: Hutang Rp200.000 atas nama pemasok beras (2026-12-01).

# Catat pelanggan lain
$ python3 -m bukuhutang catat "Siti" 75000 --tanggal 2026-12-02
Tercatat: Piutang Rp75.000 atas nama siti (2026-12-02).

# Lihat semua catatan (terurut tanggal)
$ python3 -m bukuhutang daftar
2026-12-01  Piutang     Rp50.000  budi  (sisa Rp50.000) — belanja sembako
2026-12-01  Hutang     Rp200.000  pemasok beras  (sisa Rp200.000)
2026-12-02  Piutang     Rp75.000  siti  (sisa Rp75.000)

# Budi bayar cicilan Rp20.000, lalu lunasi sisanya Rp30.000
$ python3 -m bukuhutang bayar Budi 20000
Terima kasih, piutang budi sudah dibayar Rp20.000, sisa Rp30.000.

$ python3 -m bukuhutang bayar Budi 30000
Lunas! Piutang budi sudah dibayar Rp30.000 — tidak ada sisa.

# Hanya yang belum lunas (Budi sudah tidak muncul)
$ python3 -m bukuhutang daftar --belum-lunas
2026-12-01  Hutang     Rp200.000  pemasok beras  (sisa Rp200.000)
2026-12-02  Piutang     Rp75.000  siti  (sisa Rp75.000)

# Ringkasan per orang
$ python3 -m bukuhutang orang
budi:
  Piutang: total Rp50.000, sisa Rp0
  Hutang : total Rp0, sisa Rp0
  Catatan belum lunas: 0
pemasok beras:
  Piutang: total Rp0, sisa Rp0
  Hutang : total Rp200.000, sisa Rp200.000
  Catatan belum lunas: 1
siti:
  Piutang: total Rp75.000, sisa Rp75.000
  Hutang : total Rp0, sisa Rp0
  Catatan belum lunas: 1

# Ringkasan keseluruhan
$ python3 -m bukuhutang
Catatan: 3 (2 belum lunas)
Piutang belum tertagih: Rp75.000
Hutang belum dibayar  : Rp200.000

# Day-2: catat dengan jatuh tempo — batas waktu bayar, opsional
$ python3 -m bukuhutang catat "Rina" 30000 --tanggal 2026-12-03 --jatuh-tempo 2026-12-10 --keterangan "belanja sayur"
Tercatat: Piutang Rp30.000 atas nama rina (2026-12-03) (jatuh tempo 2026-12-10) — belanja sayur.

$ python3 -m bukuhutang catat "Andi" 100000 --tanggal 2026-12-02 --jatuh-tempo 2026-12-05
Tercatat: Piutang Rp100.000 atas nama andi (2026-12-02) (jatuh tempo 2026-12-05).

$ python3 -m bukuhutang catat "Joko" 25000 --tanggal 2026-12-01 --jatuh-tempo 2026-12-01
Tercatat: Piutang Rp25.000 atas nama joko (2026-12-01) (jatuh tempo 2026-12-01).

# Daftar menampilkan jatuh tempo bila ada (Budi sudah lunas, tetap tampil)
$ python3 -m bukuhutang daftar
2026-12-01  Piutang     Rp50.000  budi  (lunas) — belanja sembako
2026-12-01  Piutang     Rp25.000  joko  (sisa Rp25.000) · jatuh tempo 2026-12-01
2026-12-01  Hutang     Rp200.000  pemasok beras  (sisa Rp200.000)
2026-12-02  Piutang    Rp100.000  andi  (sisa Rp100.000) · jatuh tempo 2026-12-05
2026-12-02  Piutang     Rp75.000  siti  (sisa Rp75.000)
2026-12-03  Piutang     Rp30.000  rina  (sisa Rp30.000) · jatuh tempo 2026-12-10 — belanja sayur

# Pengingat: siapa yang sudah lewat dan siapa yang jatuh tempo 7 hari ke depan
# (Budi lunas dan Siti/Pemasok tanpa tempo tidak muncul)
$ python3 -m bukuhutang ingatkan
Sudah lewat jatuh tempo:
  joko: piutang Rp25.000 — lewat 2 hari (jatuh tempo 2026-12-01)
Jatuh tempo dalam 7 hari ke depan:
  andi: piutang Rp100.000 — 2 hari lagi (jatuh tempo 2026-12-05)
  rina: piutang Rp30.000 — 7 hari lagi (jatuh tempo 2026-12-10)

# Jendela lebih sempit: hanya yang lewat dan yang jatuh tempo 2 hari lagi
$ python3 -m bukuhutang ingatkan --dalam 2
Sudah lewat jatuh tempo:
  joko: piutang Rp25.000 — lewat 2 hari (jatuh tempo 2026-12-01)
Jatuh tempo dalam 2 hari ke depan:
  andi: piutang Rp100.000 — 2 hari lagi (jatuh tempo 2026-12-05)

# Ekspor semua catatan ke CSV (bawaan: bukuhutang.csv di direktori kerja)
$ python3 -m bukuhutang ekspor
Berhasil! 6 catatan diekspor ke bukuhutang.csv.

$ cat bukuhutang.csv
tanggal,nama,jenis,jumlah,dibayar,sisa,lunas,jatuh_tempo,keterangan
2026-12-01,budi,piutang,50000,50000,0,ya,,belanja sembako
2026-12-01,joko,piutang,25000,0,25000,tidak,2026-12-01,
2026-12-01,pemasok beras,hutang,200000,0,200000,tidak,,
2026-12-02,andi,piutang,100000,0,100000,tidak,2026-12-05,
2026-12-02,siti,piutang,75000,0,75000,tidak,,
2026-12-03,rina,piutang,30000,0,30000,tidak,2026-12-10,belanja sayur

# Laporan bulanan Desember 2026
$ python3 -m bukuhutang laporan 2026-12
Laporan 2026-12:
  Catatan baru : 6
  Piutang dicatat: Rp280.000
  Hutang dicatat : Rp200.000
  Sudah dibayar  : Rp50.000
  Catatan lunas  : 1
  Per orang:
    andi: piutang Rp100.000, hutang Rp0, dibayar Rp0, lunas 0
    budi: piutang Rp50.000, hutang Rp0, dibayar Rp50.000, lunas 1
    joko: piutang Rp25.000, hutang Rp0, dibayar Rp0, lunas 0
    pemasok beras: piutang Rp0, hutang Rp200.000, dibayar Rp0, lunas 0
    rina: piutang Rp30.000, hutang Rp0, dibayar Rp0, lunas 0
    siti: piutang Rp75.000, hutang Rp0, dibayar Rp0, lunas 0
  (Total dibayar dihitung dari catatan bulan ini; riwayat bayar per tanggal belum disimpan.)

# Day-3: ringkasan kini mengingatkan otomatis, hapus & ubah catatan, backup data
# (Sesi di bawah ini dijalankan 4 Desember 2026, data terisolasi di /tmp/bh-day3)
$ python3 -m bukuhutang catat "Budi" 50000 --tanggal 2026-12-01 --keterangan "belanja sembako" --jatuh-tempo 2026-12-03
Tercatat: Piutang Rp50.000 atas nama budi (2026-12-01) (jatuh tempo 2026-12-03) — belanja sembako.

$ python3 -m bukuhutang catat "Siti" 75000 --tanggal 2026-12-02 --jatuh-tempo 2026-12-06
Tercatat: Piutang Rp75.000 atas nama siti (2026-12-02) (jatuh tempo 2026-12-06).

$ python3 -m bukuhutang catat "Pemasok Beras" 200000 --jenis hutang --tanggal 2026-12-01
Tercatat: Hutang Rp200.000 atas nama pemasok beras (2026-12-01).

# Ringkasan menampilkan pengingat otomatis: Budi sudah lewat 1 hari,
# Siti jatuh tempo 2 hari lagi (tanpa perlu menjalankan `ingatkan`)
$ python3 -m bukuhutang
Catatan: 3 (3 belum lunas)
Piutang belum tertagih: Rp125.000
Hutang belum dibayar  : Rp200.000

Pengingat jatuh tempo:
  budi: piutang Rp50.000 — lewat 1 hari (jatuh tempo 2026-12-03)
  siti: piutang Rp75.000 — 2 hari lagi (jatuh tempo 2026-12-06)

# Hapus: tanpa --ya hanya pratinjau, tidak ada yang terhapus
$ python3 -m bukuhutang hapus "Siti"
Catatan yang akan dihapus:
  2026-12-02  Piutang     Rp75.000  siti  (sisa Rp75.000) · jatuh tempo 2026-12-06
Jalankan lagi dengan --ya untuk menghapus.

$ python3 -m bukuhutang hapus "Siti" --ya
Dihapus: 2026-12-02  Piutang     Rp75.000  siti  (sisa Rp75.000) · jatuh tempo 2026-12-06

# Ubah: pratinjau dulu, lalu simpan dengan --ya
$ python3 -m bukuhutang ubah "Budi" --jumlah 60000 --keterangan "sembako + sayur"
Catatan lama:
  2026-12-01  Piutang     Rp50.000  budi  (sisa Rp50.000) · jatuh tempo 2026-12-03 — belanja sembako
Perubahan yang akan diterapkan:
  jumlah: Rp50.000 → Rp60.000
  keterangan: "belanja sembako" → "sembako + sayur"
Jalankan lagi dengan --ya untuk menyimpan perubahan.

$ python3 -m bukuhutang ubah "Budi" --jumlah 60000 --keterangan "sembako + sayur" --ya
Berhasil diubah:
  Sebelum: 2026-12-01  Piutang     Rp50.000  budi  (sisa Rp50.000) · jatuh tempo 2026-12-03 — belanja sembako
  Sesudah: 2026-12-01  Piutang     Rp60.000  budi  (sisa Rp60.000) · jatuh tempo 2026-12-03 — sembako + sayur

# Backup: cadangkan data ke berkas berstempel waktu
$ python3 -m bukuhutang cadangkan
Berhasil! 2 catatan dicadangkan ke /tmp/bh-day3/cadangan/data-20261204-061635.json.

$ python3 -m bukuhutang cadangan
Cadangan yang ada (1, terbaru dulu):
  /tmp/bh-day3/cadangan/data-20261204-061635.json

# Catat satu lagi, lalu pulihkan — Rina hilang, data lama kembali,
# dan data sebelum pulihkan ikut dicadangkan dulu (tidak ada yang hilang)
$ python3 -m bukuhutang catat "Rina" 30000 --tanggal 2026-12-03
Tercatat: Piutang Rp30.000 atas nama rina (2026-12-03).

$ python3 -m bukuhutang pulihkan
Berhasil! Data dipulihkan dari /tmp/bh-day3/cadangan/data-20261204-061635.json (2 catatan).
Data sebelumnya sudah dicadangkan ke /tmp/bh-day3/cadangan/data-20261204-061645.json.

$ python3 -m bukuhutang cadangan
Cadangan yang ada (2, terbaru dulu):
  /tmp/bh-day3/cadangan/data-20261204-061645.json
  /tmp/bh-day3/cadangan/data-20261204-061635.json

$ python3 -m bukuhutang daftar
2026-12-01  Piutang     Rp60.000  budi  (sisa Rp60.000) · jatuh tempo 2026-12-03 — sembako + sayur
2026-12-01  Hutang     Rp200.000  pemasok beras  (sisa Rp200.000)

# Versi
$ python3 -m bukuhutang --version
bukuhutang 0.3.0
```

## Perintah

| Perintah | Fungsi |
| --- | --- |
| `catat NAMA JUMLAH [--jenis hutang\|piutang] [--tanggal YYYY-MM-DD] [--keterangan TEKS] [--jatuh-tempo YYYY-MM-DD]` | Catat hutang/piutang baru (bawaan: piutang, tanggal hari ini); `--jatuh-tempo` opsional untuk pengingat |
| `daftar [--nama NAMA] [--jenis hutang\|piutang] [--belum-lunas]` | Lihat daftar catatan (terurut tanggal); jatuh tempo tampil bila ada |
| `bayar NAMA JUMLAH [--jenis hutang\|piutang] [--tanggal YYYY-MM-DD]` | Bayar cicilan; dibayar dari catatan tertua dulu (FIFO), lunas otomatis bila sisa habis |
| `hapus NAMA [--jenis hutang\|piutang] [--tanggal YYYY-MM-DD] [--ya]` | Hapus satu catatan; tanpa `--ya` hanya pratinjau; bila ada beberapa yang cocok, persempit dengan `--tanggal`/`--jenis` |
| `ubah NAMA [--jenis hutang\|piutang] [--tanggal YYYY-MM-DD] [--jumlah N] [--keterangan TEKS] [--jatuh-tempo YYYY-MM-DD] [--jenis-baru hutang\|piutang] [--ya]` | Ubah jumlah/keterangan/jatuh tempo/jenis satu catatan; tanpa `--ya` hanya pratinjau; jumlah baru tidak boleh lebih kecil dari yang sudah dibayar |
| `orang [--nama NAMA]` | Ringkasan hutang-piutang per orang (tanpa nama: semua orang, terurut nama) |
| `ingatkan [--dalam N]` | Pengingat jatuh tempo: yang sudah lewat + yang jatuh tempo ≤ N hari lagi (bawaan: 7); yang lunas, tanpa tempo, atau di luar jendela tidak muncul |
| `ekspor [--ke BERKAS]` | Ekspor semua catatan ke CSV (bawaan: `bukuhutang.csv` di direktori kerja; berkas lama ditimpa) |
| `laporan [YYYY-MM]` | Laporan bulanan: catatan baru, total piutang & hutang dicatat, total dibayar, jumlah lunas, per orang (bawaan: bulan berjalan) |
| `cadangkan [--ke DIREKTORI]` | Cadangkan data ke berkas berstempel waktu (`data-YYYYMMDD-HHMMSS.json`, bawaan: `<direktori data>/cadangan`) |
| `pulihkan [--dari BERKAS]` | Pulihkan data dari cadangan (bawaan: cadangan terbaru); data yang aktif dicadangkan dulu sebelum ditimpa |
| `cadangan` | Daftar cadangan yang ada (terbaru dulu) |
| `(tanpa perintah)` | Ringkasan total piutang & hutang belum lunas, plus pengingat jatuh tempo otomatis bila ada |
| `--version` | Tampilkan versi |

Catatan:

- Nama dinormalisasi ke huruf kecil, jadi `Budi`, `BUDI`, dan `budi` adalah orang yang sama.
- `bayar` menolak jumlah yang melebihi total sisa, dan menolak bila tidak ada catatan yang belum lunas — dengan pesan yang ramah, bukan traceback.
- Tanggal jatuh tempo harus format `YYYY-MM-DD` yang valid; catatan lama tanpa jatuh tempo tetap terbaca.
- `laporan` menghitung "Sudah dibayar" dari kolom dibayar pada catatan bulan itu — data belum menyimpan riwayat bayar per tanggal, jadi tidak ada riwayat yang dikarang.
- `hapus` dan `ubah` tidak pernah langsung mengubah data: tanpa `--ya` hanya menampilkan pratinjau. Bila ada lebih dari satu catatan yang cocok, keduanya menolak dan meminta dipersempit dengan `--tanggal` atau `--jenis`.
- `ubah` menolak jumlah baru yang lebih kecil dari yang sudah dibayar, dan menghitung ulang status lunas dari sisa (jumlah baru sama dengan dibayar berarti lunas).
- `pulihkan` selalu mencadangkan data yang sedang aktif dulu, jadi memulihkan tidak pernah menghilangkan data. Berkas cadangan yang rusak atau bukan daftar catatan ditolak.
- Data tersimpan sebagai JSON di `~/.config/bukuhutang/data.json` (atau berkas yang ditunjuk variabel lingkungan `BUKUHUTANG_DATA`).

## Rencana

- [x] Day-1: catat + daftar hutang/piutang, ringkasan, bayar cicilan + pelunasan, ringkasan per orang, unit test (57 test)
- [x] Day-2: pengingat jatuh tempo + ekspor CSV + laporan bulanan (91 test)
- [x] Day-3: pengingat otomatis saat membuka ringkasan + hapus & ubah catatan + backup data (145 test)

Rencana awal selesai — BukuHutang v0.3.0 sudah lengkap untuk kebutuhan warung sehari-hari.

## Menjalankan test

```bash
python3 -m unittest discover -s tests
```

145 test lolos (unit test lapisan data + test end-to-end CLI lewat subprocess, data test terisolasi di `/tmp`).

## Lisensi

MIT — bebas dipakai warung, UMKM, dan siapa pun.
