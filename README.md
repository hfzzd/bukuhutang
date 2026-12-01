# BukuHutang

Pencatat hutang-piutang untuk warung dan UMKM Indonesia — lewat terminal, tanpa internet, tanpa ribet.

Banyak warung mencatat hutang pelanggan di buku tulis atau kertas yang mudah hilang. BukuHutang menggantikannya dengan catatan digital sederhana: siapa berhutang berapa, sudah dibayar berapa, dan berapa total piutang yang belum tertagih.

## Cara pakai

```bash
# Catat pelanggan berhutang Rp50.000 (piutang = orang itu berhutang ke saya)
python3 -m bukuhutang catat "Budi" 50000 --keterangan "belanja sembako"

# Catat saya berhutang ke pemasok
python3 -m bukuhutang catat "Pemasok Beras" 200000 --jenis hutang --tanggal 2026-12-01

# Lihat semua catatan
python3 -m bukuhutang daftar

# Lihat catatan satu orang / yang belum lunas saja
python3 -m bukuhutang daftar --nama Budi
python3 -m bukuhutang daftar --belum-lunas

# Ringkasan: total piutang & hutang yang belum lunas
python3 -m bukuhutang
```

## Perintah

| Perintah | Fungsi |
| --- | --- |
| `catat NAMA JUMLAH [--jenis hutang\|piutang] [--tanggal YYYY-MM-DD] [--keterangan TEKS]` | Catat hutang/piutang baru (bawaan: piutang, tanggal hari ini) |
| `daftar [--nama NAMA] [--jenis hutang\|piutang] [--belum-lunas]` | Lihat daftar catatan |
| `(tanpa perintah)` | Ringkasan total piutang & hutang belum lunas |
| `--version` | Tampilkan versi |

Data tersimpan sebagai JSON di `~/.config/bukuhutang/data.json` (atau berkas yang ditunjuk variabel lingkungan `BUKUHUTANG_DATA`).

## Rencana

- [x] Day-1: catat + daftar hutang/piutang, ringkasan
- [ ] Day-2: bayar/cicilan + pelunasan, ringkasan per orang

## Menjalankan test

```bash
python3 -m unittest discover -s tests
```

## Lisensi

MIT — bebas dipakai warung, UMKM, dan siapa pun.
