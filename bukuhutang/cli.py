"""CLI BukuHutang — pencatat hutang-piutang untuk warung dan UMKM Indonesia.

Perintah:
    catat NAMA JUMLAH [--jenis hutang|piutang] [--tanggal YYYY-MM-DD]
                      [--keterangan TEKS] [--jatuh-tempo YYYY-MM-DD]
    daftar [--nama NAMA] [--jenis hutang|piutang] [--belum-lunas]
    bayar NAMA JUMLAH [--jenis hutang|piutang] [--tanggal YYYY-MM-DD]
    hapus NAMA [--jenis hutang|piutang] [--tanggal YYYY-MM-DD] [--ya]
    orang [--nama NAMA]  ringkasan per orang (tanpa nama: semua orang)
    ingatkan [--dalam N]  pengingat jatuh tempo (bawaan: 7 hari ke depan)
    ekspor [--ke BERKAS]  ekspor semua catatan ke CSV (bawaan: bukuhutang.csv)
    laporan [YYYY-MM]     laporan bulanan (bawaan: bulan berjalan)
    (tanpa perintah)  ringkasan: total piutang & hutang belum lunas
    --version          tampilkan versi

Kode keluar: 0 sukses / bersih, 1 masukan tidak valid, 2 argumen tidak dikenal.
"""

from __future__ import annotations

import argparse
import os
import sys

from . import __version__
from .hutang import (
    bayar,
    cari_catatan,
    daftar_catatan,
    ekspor_csv,
    format_rupiah,
    hapus_catatan,
    jatuh_tempo_mendekat,
    laporan_bulanan,
    ringkasan,
    ringkasan_per_orang,
    sisa,
    tambah_catatan,
)


def _buat_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bukuhutang",
        description="Pencatat hutang-piutang untuk warung dan UMKM Indonesia.",
    )
    parser.add_argument("--version", action="version", version=f"bukuhutang {__version__}")
    sub = parser.add_subparsers(dest="perintah")

    p_catat = sub.add_parser("catat", help="Catat hutang atau piutang baru.")
    p_catat.add_argument("nama", help="Nama orang yang berhutang / memberi hutang.")
    p_catat.add_argument("jumlah", type=int, help="Jumlah dalam rupiah (bilangan bulat > 0).")
    p_catat.add_argument(
        "--jenis",
        choices=["hutang", "piutang"],
        default="piutang",
        help="hutang = saya berhutang ke orang itu; piutang = orang itu berhutang ke saya (bawaan).",
    )
    p_catat.add_argument("--tanggal", help="Tanggal YYYY-MM-DD (bawaan: hari ini).")
    p_catat.add_argument("--keterangan", default="", help="Keterangan singkat, mis. 'belanja sembako'.")
    p_catat.add_argument("--jatuh-tempo", help="Batas waktu bayar YYYY-MM-DD (opsional, untuk pengingat).")

    p_daftar = sub.add_parser("daftar", help="Lihat daftar catatan.")
    p_daftar.add_argument("--nama", help="Saring berdasarkan nama (cocok sebagian).")
    p_daftar.add_argument("--jenis", choices=["hutang", "piutang"], help="Saring berdasarkan jenis.")
    p_daftar.add_argument("--belum-lunas", action="store_true", help="Hanya yang belum lunas.")

    p_bayar = sub.add_parser("bayar", help="Bayar cicilan hutang atau piutang.")
    p_bayar.add_argument("nama", help="Nama orang yang membayar / dibayar.")
    p_bayar.add_argument("jumlah", type=int, help="Jumlah yang dibayar dalam rupiah (bilangan bulat > 0).")
    p_bayar.add_argument(
        "--jenis",
        choices=["hutang", "piutang"],
        default="piutang",
        help="piutang = orang itu membayar ke saya (bawaan); hutang = saya membayar ke orang itu.",
    )
    p_bayar.add_argument("--tanggal", help="Tanggal pembayaran YYYY-MM-DD (bawaan: hari ini).")

    p_hapus = sub.add_parser("hapus", help="Hapus satu catatan hutang-piutang.")
    p_hapus.add_argument("nama", help="Nama orang pada catatan yang dihapus.")
    p_hapus.add_argument(
        "--jenis",
        choices=["hutang", "piutang"],
        help="Persempit berdasarkan jenis (bila ada beberapa catatan atas nama itu).",
    )
    p_hapus.add_argument(
        "--tanggal",
        help="Tanggal catatan YYYY-MM-DD (untuk memilih bila ada beberapa).",
    )
    p_hapus.add_argument(
        "--ya",
        action="store_true",
        help="Hapus tanpa konfirmasi ulang (tanpa --ya hanya menampilkan catatan yang akan dihapus).",
    )

    p_orang = sub.add_parser("orang", help="Ringkasan hutang-piutang per orang.")
    p_orang.add_argument("--nama", help="Hanya orang ini (tanpa --nama: semua orang).")

    p_ingatkan = sub.add_parser(
        "ingatkan", help="Pengingat hutang-piutang yang jatuh temponya dekat."
    )
    p_ingatkan.add_argument(
        "--dalam",
        type=int,
        default=7,
        help="Jarak hari ke depan yang diingatkan (bawaan: 7; yang sudah lewat selalu masuk).",
    )

    p_ekspor = sub.add_parser("ekspor", help="Ekspor semua catatan ke CSV.")
    p_ekspor.add_argument(
        "--ke",
        default="bukuhutang.csv",
        help="Berkas tujuan (bawaan: bukuhutang.csv di direktori kerja; bila sudah ada, ditimpa).",
    )

    p_laporan = sub.add_parser("laporan", help="Laporan bulanan hutang-piutang.")
    p_laporan.add_argument(
        "bulan",
        nargs="?",
        help="Bulan YYYY-MM, mis. 2026-12 (bawaan: bulan berjalan).",
    )
    return parser


def _tampil_catat(args) -> int:
    try:
        catatan = tambah_catatan(
            nama=args.nama,
            jumlah=args.jumlah,
            jenis=args.jenis,
            tanggal=args.tanggal,
            keterangan=args.keterangan,
            jatuh_tempo=args.jatuh_tempo,
        )
    except ValueError as e:
        print(f"Maaf, tidak bisa dicatat: {e}", file=sys.stderr)
        return 1
    jenis_kata = "Piutang" if catatan["jenis"] == "piutang" else "Hutang"
    ket = f" — {catatan['keterangan']}" if catatan["keterangan"] else ""
    tempo = (
        f" (jatuh tempo {catatan['jatuh_tempo']})" if catatan.get("jatuh_tempo") else ""
    )
    print(
        f"Tercatat: {jenis_kata} {format_rupiah(catatan['jumlah'])} "
        f"atas nama {catatan['nama']} ({catatan['tanggal']}){tempo}{ket}."
    )
    return 0


def _baris_catatan(c) -> str:
    """Satu baris catatan, seperti di `daftar` (dipakai juga hapus/ubah)."""
    jenis_kata = "Piutang" if c["jenis"] == "piutang" else "Hutang"
    status = "lunas" if c.get("lunas") else f"sisa {format_rupiah(sisa(c))}"
    ket = f" — {c['keterangan']}" if c.get("keterangan") else ""
    tempo = f" · jatuh tempo {c['jatuh_tempo']}" if c.get("jatuh_tempo") else ""
    return (
        f"{c['tanggal']}  {jenis_kata:<7} {format_rupiah(c['jumlah']):>12}  "
        f"{c['nama']}  ({status}){tempo}{ket}"
    )


def _tampil_daftar(args) -> int:
    catatan = daftar_catatan(
        nama=args.nama, jenis=args.jenis, hanya_belum_lunas=args.belum_lunas
    )
    if not catatan:
        print("Belum ada catatan yang cocok.")
        return 0
    for c in catatan:
        print(_baris_catatan(c))
    return 0


def _tampil_bayar(args) -> int:
    try:
        hasil = bayar(
            nama=args.nama,
            jumlah=args.jumlah,
            jenis=args.jenis,
            tanggal=args.tanggal,
        )
    except ValueError as e:
        print(f"Maaf, tidak bisa dibayar: {e}", file=sys.stderr)
        return 1
    jenis_kata = "Piutang" if hasil["jenis"] == "piutang" else "Hutang"
    if hasil["lunas"]:
        print(
            f"Lunas! {jenis_kata} {hasil['nama']} sudah dibayar "
            f"{format_rupiah(hasil['dibayar'])} — tidak ada sisa."
        )
    else:
        print(
            f"Terima kasih, {jenis_kata.lower()} {hasil['nama']} sudah dibayar "
            f"{format_rupiah(hasil['dibayar'])}, sisa {format_rupiah(hasil['sisa'])}."
        )
    return 0


def _tampil_hapus(args) -> int:
    from .hutang import validasi_tanggal

    if args.tanggal and validasi_tanggal(args.tanggal) is None:
        print("Maaf, tanggal harus format YYYY-MM-DD yang valid.", file=sys.stderr)
        return 1
    try:
        cocok = cari_catatan(nama=args.nama, jenis=args.jenis, tanggal=args.tanggal)
    except ValueError as e:
        print(f"Maaf, tidak bisa menghapus: {e}", file=sys.stderr)
        return 1
    if not cocok:
        print(f"Tidak ada catatan atas nama {args.nama} yang cocok.")
        return 1
    if len(cocok) > 1:
        print(
            f"Ada {len(cocok)} catatan atas nama {args.nama} yang cocok — "
            "persempit dengan --tanggal atau --jenis.",
            file=sys.stderr,
        )
        return 1
    catatan = cocok[0]
    if not args.ya:
        print("Catatan yang akan dihapus:")
        print(f"  {_baris_catatan(catatan)}")
        print("Jalankan lagi dengan --ya untuk menghapus.")
        return 0
    try:
        dihapus = hapus_catatan(nama=args.nama, jenis=args.jenis, tanggal=args.tanggal)
    except ValueError as e:
        print(f"Maaf, tidak bisa menghapus: {e}", file=sys.stderr)
        return 1
    print(f"Dihapus: {_baris_catatan(dihapus)}")
    return 0


def _tampil_orang(args) -> int:
    orang = ringkasan_per_orang(nama=args.nama)
    if not orang:
        if args.nama:
            print(f"Belum ada catatan atas nama {args.nama}.")
        else:
            print("Belum ada catatan hutang-piutang.")
        return 0
    for o in orang:
        print(f"{o['nama']}:")
        print(f"  Piutang: total {format_rupiah(o['total_piutang'])}, sisa {format_rupiah(o['sisa_piutang'])}")
        print(f"  Hutang : total {format_rupiah(o['total_hutang'])}, sisa {format_rupiah(o['sisa_hutang'])}")
        print(f"  Catatan belum lunas: {o['belum_lunas']}")
    return 0


def _baris_pengingat(c) -> str:
    """Satu baris pengingat jatuh tempo (dipakai `ingatkan` dan ringkasan)."""
    jenis_kata = "Piutang" if c["jenis"] == "piutang" else "Hutang"
    if c["selisih_hari"] < 0:
        kapan = f"lewat {-c['selisih_hari']} hari"
    elif c["selisih_hari"] == 0:
        kapan = "hari ini"
    elif c["selisih_hari"] == 1:
        kapan = "besok"
    else:
        kapan = f"{c['selisih_hari']} hari lagi"
    return (
        f"  {c['nama']}: {jenis_kata.lower()} {format_rupiah(sisa(c))} — "
        f"{kapan} (jatuh tempo {c['jatuh_tempo']})"
    )


def _tampil_ingatkan(args) -> int:
    try:
        daftar = jatuh_tempo_mendekat(dalam_hari=args.dalam)
    except ValueError as e:
        print(f"Maaf, tidak bisa mengingatkan: {e}", file=sys.stderr)
        return 1
    if not daftar:
        print(f"Tidak ada hutang-piutang yang jatuh tempo dalam {args.dalam} hari ke depan. Aman!")
        return 0
    lewat = [c for c in daftar if c["selisih_hari"] < 0]
    dekat = [c for c in daftar if c["selisih_hari"] >= 0]
    if lewat:
        print("Sudah lewat jatuh tempo:")
        for c in lewat:
            print(_baris_pengingat(c))
    if dekat:
        print(f"Jatuh tempo dalam {args.dalam} hari ke depan:")
        for c in dekat:
            print(_baris_pengingat(c))
    return 0


def _tampil_ekspor(args) -> int:
    sudah_ada = os.path.exists(args.ke)
    try:
        hasil = ekspor_csv(jalur_csv=args.ke)
    except OSError as e:
        print(f"Maaf, tidak bisa mengekspor: {e}", file=sys.stderr)
        return 1
    if hasil["baris"] == 0:
        print(
            f"Belum ada catatan untuk diekspor — berkas {hasil['berkas']} "
            "dibuat berisi header saja."
        )
        return 0
    timpa = " (menimpa berkas lama)" if sudah_ada else ""
    print(
        f"Berhasil! {hasil['baris']} catatan diekspor ke {hasil['berkas']}{timpa}."
    )
    return 0


def _tampil_laporan(args) -> int:
    try:
        lap = laporan_bulanan(bulan=args.bulan)
    except ValueError as e:
        print(f"Maaf, tidak bisa menampilkan laporan: {e}", file=sys.stderr)
        return 1
    if lap["jumlah_catatan"] == 0:
        print(f"Belum ada catatan di bulan {lap['bulan']}.")
        return 0
    print(f"Laporan {lap['bulan']}:")
    print(f"  Catatan baru : {lap['jumlah_catatan']}")
    print(f"  Piutang dicatat: {format_rupiah(lap['total_piutang'])}")
    print(f"  Hutang dicatat : {format_rupiah(lap['total_hutang'])}")
    print(f"  Sudah dibayar  : {format_rupiah(lap['total_dibayar'])}")
    print(f"  Catatan lunas  : {lap['lunas']}")
    print("  Per orang:")
    for o in lap["per_orang"]:
        print(
            f"    {o['nama']}: piutang {format_rupiah(o['total_piutang'])}, "
            f"hutang {format_rupiah(o['total_hutang'])}, "
            f"dibayar {format_rupiah(o['dibayar'])}, lunas {o['lunas']}"
        )
    print(
        "  (Total dibayar dihitung dari catatan bulan ini; "
        "riwayat bayar per tanggal belum disimpan.)"
    )
    return 0


def _tampil_ringkasan() -> int:
    r = ringkasan()
    if r["jumlah_catatan"] == 0:
        print("Belum ada catatan hutang-piutang.")
        print("Mulai dengan: bukuhutang catat \"Budi\" 50000 --keterangan \"belanja sembako\"")
        return 0
    print(f"Catatan: {r['jumlah_catatan']} ({r['belum_lunas']} belum lunas)")
    print(f"Piutang belum tertagih: {format_rupiah(r['total_piutang'])}")
    print(f"Hutang belum dibayar  : {format_rupiah(r['total_hutang'])}")
    pengingat = jatuh_tempo_mendekat()
    if pengingat:
        print()
        print("Pengingat jatuh tempo:")
        for c in pengingat:
            print(_baris_pengingat(c))
    return 0


def jalankan(argv=None) -> int:
    """Titik masuk CLI; kembalikan kode keluar (0/1/2)."""
    parser = _buat_parser()
    args = parser.parse_args(argv)
    if args.perintah == "catat":
        return _tampil_catat(args)
    if args.perintah == "daftar":
        return _tampil_daftar(args)
    if args.perintah == "bayar":
        return _tampil_bayar(args)
    if args.perintah == "hapus":
        return _tampil_hapus(args)
    if args.perintah == "orang":
        return _tampil_orang(args)
    if args.perintah == "ingatkan":
        return _tampil_ingatkan(args)
    if args.perintah == "ekspor":
        return _tampil_ekspor(args)
    if args.perintah == "laporan":
        return _tampil_laporan(args)
    return _tampil_ringkasan()


def main() -> None:
    sys.exit(jalankan())


if __name__ == "__main__":
    main()
