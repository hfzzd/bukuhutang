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

Sesi lengkap di bawah ini dijalankan langsung di terminal (keluaran asli, 2 Desember 2026):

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

# Versi
$ python3 -m bukuhutang --version
bukuhutang 0.1.0
```

## Perintah

| Perintah | Fungsi |
| --- | --- |
| `catat NAMA JUMLAH [--jenis hutang\|piutang] [--tanggal YYYY-MM-DD] [--keterangan TEKS]` | Catat hutang/piutang baru (bawaan: piutang, tanggal hari ini) |
| `daftar [--nama NAMA] [--jenis hutang\|piutang] [--belum-lunas]` | Lihat daftar catatan (terurut tanggal) |
| `bayar NAMA JUMLAH [--jenis hutang\|piutang] [--tanggal YYYY-MM-DD]` | Bayar cicilan; dibayar dari catatan tertua dulu (FIFO), lunas otomatis bila sisa habis |
| `orang [--nama NAMA]` | Ringkasan hutang-piutang per orang (tanpa nama: semua orang, terurut nama) |
| `(tanpa perintah)` | Ringkasan total piutang & hutang belum lunas |
| `--version` | Tampilkan versi |

Catatan:

- Nama dinormalisasi ke huruf kecil, jadi `Budi`, `BUDI`, dan `budi` adalah orang yang sama.
- `bayar` menolak jumlah yang melebihi total sisa, dan menolak bila tidak ada catatan yang belum lunas — dengan pesan yang ramah, bukan traceback.
- Data tersimpan sebagai JSON di `~/.config/bukuhutang/data.json` (atau berkas yang ditunjuk variabel lingkungan `BUKUHUTANG_DATA`).

## Rencana

- [x] Day-1: catat + daftar hutang/piutang, ringkasan, bayar cicilan + pelunasan, ringkasan per orang, unit test (57 test)
- [ ] Day-2: pengingat jatuh tempo + ekspor CSV + laporan bulanan

## Menjalankan test

```bash
python3 -m unittest discover -s tests
```

57 test lolos (unit test lapisan data + test end-to-end CLI lewat subprocess, data test terisolasi di `/tmp`).

## Lisensi

MIT — bebas dipakai warung, UMKM, dan siapa pun.
