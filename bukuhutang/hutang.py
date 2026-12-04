"""Lapisan data BukuHutang: simpan dan muat catatan hutang-piutang (JSON).

Satu catatan adalah dict:
    {
        "tanggal": "YYYY-MM-DD",
        "nama": "nama orang (huruf kecil, tanpa spasi berlebih)",
        "jenis": "hutang" | "piutang",
        "jumlah": int (rupiah, > 0),
        "keterangan": str (boleh kosong),
        "dibayar": int (rupiah yang sudah dibayar, mulai 0),
        "lunas": bool,
        "jatuh_tempo": "YYYY-MM-DD" (opsional, "" bila tidak ada batas waktu),
    }

Arti jenis:
- "piutang": orang itu berhutang ke saya (saya yang menagih). Ini yang paling
  sering terjadi di warung: pelanggan belanja dulu, bayar belakangan.
- "hutang": saya berhutang ke orang itu (saya yang harus bayar).
"""

from __future__ import annotations

import csv
import json
import os
import shutil
from datetime import date, datetime

JENIS_VALID = ("hutang", "piutang")

ENV_DATA = "BUKUHUTANG_DATA"


def jalur_data() -> str:
    """Berkas data: env BUKUHUTANG_DATA, atau ~/.config/bukuhutang/data.json."""
    env = os.environ.get(ENV_DATA)
    if env:
        return env
    return os.path.join(
        os.path.expanduser("~"), ".config", "bukuhutang", "data.json"
    )


def muat_catatan(jalur: str | None = None) -> list:
    """Muat semua catatan; berkas belum ada atau rusak -> daftar kosong."""
    jalur = jalur or jalur_data()
    try:
        with open(jalur, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return []
    if not isinstance(data, list):
        return []
    return [c for c in data if isinstance(c, dict)]


def simpan_catatan(catatan: list, jalur: str | None = None) -> None:
    """Simpan semua catatan (buat direktori induk bila perlu)."""
    jalur = jalur or jalur_data()
    induk = os.path.dirname(jalur)
    if induk:
        os.makedirs(induk, exist_ok=True)
    with open(jalur, "w", encoding="utf-8") as f:
        json.dump(catatan, f, ensure_ascii=False, indent=2)


def normalisasi_nama(nama: str) -> str:
    """Rapikan nama: buang spasi berlebih, huruf kecil (untuk pencocokan)."""
    return " ".join(nama.strip().lower().split())


def validasi_tanggal(teks: str) -> str | None:
    """Kembalikan tanggal apa adanya bila format YYYY-MM-DD valid, else None."""
    try:
        tahun, bulan, hari = (int(b) for b in teks.split("-"))
        date(tahun, bulan, hari)
    except (ValueError, AttributeError):
        return None
    if len(teks) != 10 or teks[4] != "-" or teks[7] != "-":
        return None
    return teks


def tambah_catatan(
    nama: str,
    jumlah: int,
    jenis: str = "piutang",
    tanggal: str | None = None,
    keterangan: str = "",
    jatuh_tempo: str | None = None,
    jalur: str | None = None,
) -> dict:
    """Tambah satu catatan baru. Raise ValueError bila masukan tidak valid."""
    nama = normalisasi_nama(nama)
    if not nama:
        raise ValueError("Nama tidak boleh kosong.")
    if jenis not in JENIS_VALID:
        raise ValueError("Jenis harus 'hutang' atau 'piutang'.")
    if not isinstance(jumlah, int) or isinstance(jumlah, bool) or jumlah <= 0:
        raise ValueError("Jumlah harus bilangan bulat lebih dari 0.")
    tanggal = tanggal or date.today().isoformat()
    if validasi_tanggal(tanggal) is None:
        raise ValueError("Tanggal harus format YYYY-MM-DD yang valid.")
    jatuh_tempo = jatuh_tempo or ""
    if jatuh_tempo and validasi_tanggal(jatuh_tempo) is None:
        raise ValueError("Jatuh tempo harus format YYYY-MM-DD yang valid.")
    catatan = {
        "tanggal": tanggal,
        "nama": nama,
        "jenis": jenis,
        "jumlah": jumlah,
        "keterangan": keterangan.strip(),
        "dibayar": 0,
        "lunas": False,
        "jatuh_tempo": jatuh_tempo,
    }
    semua = muat_catatan(jalur)
    semua.append(catatan)
    simpan_catatan(semua, jalur)
    return catatan


def daftar_catatan(
    nama: str | None = None,
    jenis: str | None = None,
    hanya_belum_lunas: bool = False,
    jalur: str | None = None,
) -> list:
    """Daftar catatan, terurut tanggal lalu nama; filter nama (cocok sebagian,
    tanpa peduli huruf besar/kecil), jenis, dan status belum lunas."""
    semua = muat_catatan(jalur)
    if nama:
        kunci = normalisasi_nama(nama)
        semua = [c for c in semua if kunci in c.get("nama", "")]
    if jenis:
        semua = [c for c in semua if c.get("jenis") == jenis]
    if hanya_belum_lunas:
        semua = [c for c in semua if not c.get("lunas", False)]
    semua.sort(key=lambda c: (c.get("tanggal", ""), c.get("nama", "")))
    return semua


def sisa(catatan: dict) -> int:
    """Sisa yang belum dibayar dari satu catatan."""
    return max(0, catatan.get("jumlah", 0) - catatan.get("dibayar", 0))


def bayar(
    nama: str,
    jumlah: int,
    jenis: str = "piutang",
    tanggal: str | None = None,
    jalur: str | None = None,
) -> dict:
    """Bayar cicilan untuk satu orang+jenis, FIFO dari catatan tertua.

    Bayar sebagian boleh; bayar melebihi total sisa ditolak (ValueError).
    Catatan yang sisanya habis ditandai lunas. Kembalikan ringkasan
    pembayaran: {"nama", "jenis", "dibayar", "sisa", "lunas",
    "catatan_dibayar"} — "lunas" True bila tidak ada lagi sisa orang itu.
    """
    nama = normalisasi_nama(nama)
    if not nama:
        raise ValueError("Nama tidak boleh kosong.")
    if jenis not in JENIS_VALID:
        raise ValueError("Jenis harus 'hutang' atau 'piutang'.")
    if not isinstance(jumlah, int) or isinstance(jumlah, bool) or jumlah <= 0:
        raise ValueError("Jumlah harus bilangan bulat lebih dari 0.")
    tanggal = tanggal or date.today().isoformat()
    if validasi_tanggal(tanggal) is None:
        raise ValueError("Tanggal harus format YYYY-MM-DD yang valid.")
    semua = muat_catatan(jalur)
    belum = [
        c
        for c in semua
        if c.get("nama") == nama and c.get("jenis") == jenis and not c.get("lunas", False)
    ]
    if not belum:
        kata = "piutang" if jenis == "piutang" else "hutang"
        raise ValueError(f"Tidak ada {kata} atas nama {nama} yang belum lunas.")
    total_sisa = sum(sisa(c) for c in belum)
    if jumlah > total_sisa:
        raise ValueError(
            f"Jumlah {format_rupiah(jumlah)} melebihi sisa "
            f"{format_rupiah(total_sisa)} atas nama {nama}."
        )
    belum.sort(key=lambda c: (c.get("tanggal", ""),))
    tersisa = jumlah
    kena = 0
    for c in belum:
        if tersisa <= 0:
            break
        bagian = min(sisa(c), tersisa)
        c["dibayar"] = c.get("dibayar", 0) + bagian
        tersisa -= bagian
        kena += 1
        if sisa(c) == 0:
            c["lunas"] = True
    simpan_catatan(semua, jalur)
    return {
        "nama": nama,
        "jenis": jenis,
        "dibayar": jumlah,
        "sisa": total_sisa - jumlah,
        "lunas": total_sisa - jumlah == 0,
        "catatan_dibayar": kena,
    }


def cari_catatan(
    nama: str,
    jenis: str | None = None,
    tanggal: str | None = None,
    jalur: str | None = None,
) -> list:
    """Cari catatan: nama cocok persis (setelah normalisasi), jenis dan
    tanggal opsional untuk mempersempit. Terurut tanggal."""
    nama = normalisasi_nama(nama)
    hasil = [c for c in muat_catatan(jalur) if c.get("nama") == nama]
    if jenis:
        hasil = [c for c in hasil if c.get("jenis") == jenis]
    if tanggal:
        hasil = [c for c in hasil if c.get("tanggal") == tanggal]
    hasil.sort(key=lambda c: (c.get("tanggal", ""),))
    return hasil


def hapus_catatan(
    nama: str,
    jenis: str | None = None,
    tanggal: str | None = None,
    jalur: str | None = None,
) -> dict:
    """Hapus SATU catatan yang cocok. Raise ValueError bila tidak ada yang
    cocok, atau lebih dari satu (minta persempit dengan --tanggal/--jenis).
    Kembalikan catatan yang dihapus."""
    nama = normalisasi_nama(nama)
    cocok = cari_catatan(nama, jenis=jenis, tanggal=tanggal, jalur=jalur)
    if not cocok:
        raise ValueError(f"Tidak ada catatan atas nama {nama} yang cocok.")
    if len(cocok) > 1:
        raise ValueError(
            f"Ada {len(cocok)} catatan atas nama {nama} yang cocok — "
            "persempit dengan --tanggal atau --jenis."
        )
    target = cocok[0]
    semua = muat_catatan(jalur)
    semua.remove(target)
    simpan_catatan(semua, jalur)
    return target


def _terapkan_perubahan(catatan: dict, perubahan: dict) -> dict:
    """Validasi lalu terapkan perubahan pada SALINAN catatan; kembalikan
    salinan itu (catatan asli tidak diubah — dipakai ubah_catatan dan
    pratinjau di CLI).

    Kunci perubahan yang didukung: "jumlah" (int > 0, tidak boleh lebih
    kecil dari yang sudah dibayar), "keterangan" (teks baru), "jatuh_tempo"
    (YYYY-MM-DD baru, atau "" untuk menghapus), "jenis" (hutang/piutang).
    Kunci lain ditolak (ValueError). Status lunas dihitung ulang dari
    sisa: jumlah baru yang sama dengan dibayar berarti lunas.
    """
    kunci_valid = ("jumlah", "keterangan", "jatuh_tempo", "jenis")
    for kunci in perubahan:
        if kunci not in kunci_valid:
            raise ValueError(
                f"Perubahan tidak dikenal: {kunci} "
                "(yang didukung: jumlah, keterangan, jatuh tempo, jenis)."
            )
    baru = dict(catatan)
    if "jumlah" in perubahan:
        jumlah = perubahan["jumlah"]
        if not isinstance(jumlah, int) or isinstance(jumlah, bool) or jumlah <= 0:
            raise ValueError("Jumlah baru harus bilangan bulat lebih dari 0.")
        if jumlah < baru.get("dibayar", 0):
            raise ValueError(
                f"Jumlah baru {format_rupiah(jumlah)} lebih kecil dari yang "
                f"sudah dibayar {format_rupiah(baru.get('dibayar', 0))}."
            )
        baru["jumlah"] = jumlah
    if "keterangan" in perubahan:
        baru["keterangan"] = str(perubahan["keterangan"]).strip()
    if "jatuh_tempo" in perubahan:
        tempo = perubahan["jatuh_tempo"]
        if tempo:
            if validasi_tanggal(tempo) is None:
                raise ValueError(
                    "Jatuh tempo baru harus format YYYY-MM-DD yang valid."
                )
            baru["jatuh_tempo"] = tempo
        else:
            baru["jatuh_tempo"] = ""
    if "jenis" in perubahan:
        jenis = perubahan["jenis"]
        if jenis not in JENIS_VALID:
            raise ValueError("Jenis baru harus 'hutang' atau 'piutang'.")
        baru["jenis"] = jenis
    baru["lunas"] = sisa(baru) == 0
    return baru


def ubah_catatan(
    nama: str,
    jenis: str | None = None,
    tanggal: str | None = None,
    perubahan: dict | None = None,
    jalur: str | None = None,
) -> dict:
    """Ubah SATU catatan yang cocok (dicari via cari_catatan). Raise
    ValueError bila tidak ada yang cocok, lebih dari satu, tidak ada
    perubahan, atau perubahan tidak valid. Kembalikan catatan baru."""
    perubahan = perubahan or {}
    if not perubahan:
        raise ValueError("Tidak ada perubahan yang diberikan.")
    nama = normalisasi_nama(nama)
    cocok = cari_catatan(nama, jenis=jenis, tanggal=tanggal, jalur=jalur)
    if not cocok:
        raise ValueError(f"Tidak ada catatan atas nama {nama} yang cocok.")
    if len(cocok) > 1:
        raise ValueError(
            f"Ada {len(cocok)} catatan atas nama {nama} yang cocok — "
            "persempit dengan --tanggal atau --jenis."
        )
    target = cocok[0]
    baru = _terapkan_perubahan(target, perubahan)
    semua = muat_catatan(jalur)
    semua[semua.index(target)] = baru
    simpan_catatan(semua, jalur)
    return baru


def ringkasan(jalur: str | None = None) -> dict:
    """Ringkasan: total piutang & hutang yang belum lunas + jumlah catatan."""
    semua = muat_catatan(jalur)
    belum = [c for c in semua if not c.get("lunas", False)]
    return {
        "jumlah_catatan": len(semua),
        "belum_lunas": len(belum),
        "total_piutang": sum(sisa(c) for c in belum if c.get("jenis") == "piutang"),
        "total_hutang": sum(sisa(c) for c in belum if c.get("jenis") == "hutang"),
    }


def ringkasan_per_orang(nama: str | None = None, jalur: str | None = None) -> list:
    """Ringkasan per orang, terurut nama.

    Tiap entri: {"nama", "total_piutang", "total_hutang", "sisa_piutang",
    "sisa_hutang", "belum_lunas"} — total = jumlah seluruh catatan jenis itu,
    sisa = jumlah sisa catatan yang belum lunas, belum_lunas = jumlah catatan
    yang belum lunas. Bila nama diisi, hanya orang itu (cocok persis setelah
    normalisasi); bila tidak ada yang cocok, kembalikan daftar kosong.
    """
    semua = muat_catatan(jalur)
    if nama:
        kunci = normalisasi_nama(nama)
        semua = [c for c in semua if c.get("nama") == kunci]
    per_orang: dict[str, dict] = {}
    for c in semua:
        entri = per_orang.setdefault(
            c.get("nama", ""),
            {
                "nama": c.get("nama", ""),
                "total_piutang": 0,
                "total_hutang": 0,
                "sisa_piutang": 0,
                "sisa_hutang": 0,
                "belum_lunas": 0,
            },
        )
        if c.get("jenis") == "piutang":
            entri["total_piutang"] += c.get("jumlah", 0)
            if not c.get("lunas", False):
                entri["sisa_piutang"] += sisa(c)
        elif c.get("jenis") == "hutang":
            entri["total_hutang"] += c.get("jumlah", 0)
            if not c.get("lunas", False):
                entri["sisa_hutang"] += sisa(c)
        if not c.get("lunas", False):
            entri["belum_lunas"] += 1
    return [per_orang[k] for k in sorted(per_orang)]


def jatuh_tempo_mendekat(
    dalam_hari: int = 7,
    hari_ini: str | None = None,
    jalur: str | None = None,
) -> list:
    """Catatan belum lunas yang jatuh temponya sudah lewat atau tinggal
    <= dalam_hari lagi, terurut jatuh tempo.

    Tiap entri adalah salinan catatan + "selisih_hari" (negatif = sudah lewat
    sekian hari, 0 = hari ini, positif = sekian hari lagi). Catatan tanpa
    jatuh tempo, yang sudah lunas, atau jatuh temponya rusak tidak masuk.
    """
    if not isinstance(dalam_hari, int) or isinstance(dalam_hari, bool) or dalam_hari < 0:
        raise ValueError("Jumlah hari harus bilangan bulat 0 atau lebih.")
    hari_ini = hari_ini or date.today().isoformat()
    if validasi_tanggal(hari_ini) is None:
        raise ValueError("Tanggal hari ini harus format YYYY-MM-DD yang valid.")
    acuan = date.fromisoformat(hari_ini)
    hasil = []
    for c in muat_catatan(jalur):
        if c.get("lunas") or not c.get("jatuh_tempo"):
            continue
        tempo = validasi_tanggal(c["jatuh_tempo"])
        if tempo is None:
            continue
        selisih = (date.fromisoformat(tempo) - acuan).days
        if selisih <= dalam_hari:
            entri = dict(c)
            entri["selisih_hari"] = selisih
            hasil.append(entri)
    hasil.sort(key=lambda c: (c.get("jatuh_tempo", ""), c.get("nama", "")))
    return hasil


def format_rupiah(jumlah: int) -> str:
    """Format angka jadi 'Rp12.500' (pemisah ribuan titik, gaya Indonesia)."""
    return "Rp" + f"{jumlah:,}".replace(",", ".")


KOLOM_CSV = (
    "tanggal",
    "nama",
    "jenis",
    "jumlah",
    "dibayar",
    "sisa",
    "lunas",
    "jatuh_tempo",
    "keterangan",
)


def validasi_bulan(teks: str) -> str | None:
    """Kembalikan bulan apa adanya bila format YYYY-MM valid, else None."""
    try:
        tahun, bulan = (int(b) for b in teks.split("-"))
        date(tahun, bulan, 1)
    except (ValueError, AttributeError):
        return None
    if len(teks) != 7 or teks[4] != "-":
        return None
    return teks


def laporan_bulanan(bulan: str | None = None, jalur: str | None = None) -> dict:
    """Laporan satu bulan (bawaan: bulan berjalan) dari catatan yang
    tanggalnya di bulan itu.

    Data tidak menyimpan riwayat bayar per tanggal, jadi "total dibayar"
    dihitung dari kolom dibayar pada catatan bulan itu — bukan dari tanggal
    pembayaran. Kembalikan dict: {"bulan", "jumlah_catatan",
    "total_piutang", "total_hutang", "total_dibayar", "lunas",
    "per_orang"} — per_orang terurut nama, tiap entri {"nama",
    "total_piutang", "total_hutang", "dibayar", "lunas"}.
    """
    bulan = bulan or date.today().strftime("%Y-%m")
    if validasi_bulan(bulan) is None:
        raise ValueError("Bulan harus format YYYY-MM yang valid, mis. 2026-12.")
    semua = [c for c in muat_catatan(jalur) if c.get("tanggal", "").startswith(bulan)]
    per_orang: dict[str, dict] = {}
    for c in semua:
        entri = per_orang.setdefault(
            c.get("nama", ""),
            {
                "nama": c.get("nama", ""),
                "total_piutang": 0,
                "total_hutang": 0,
                "dibayar": 0,
                "lunas": 0,
            },
        )
        if c.get("jenis") == "piutang":
            entri["total_piutang"] += c.get("jumlah", 0)
        elif c.get("jenis") == "hutang":
            entri["total_hutang"] += c.get("jumlah", 0)
        entri["dibayar"] += c.get("dibayar", 0)
        if c.get("lunas", False):
            entri["lunas"] += 1
    return {
        "bulan": bulan,
        "jumlah_catatan": len(semua),
        "total_piutang": sum(
            c.get("jumlah", 0) for c in semua if c.get("jenis") == "piutang"
        ),
        "total_hutang": sum(
            c.get("jumlah", 0) for c in semua if c.get("jenis") == "hutang"
        ),
        "total_dibayar": sum(c.get("dibayar", 0) for c in semua),
        "lunas": sum(1 for c in semua if c.get("lunas", False)),
        "per_orang": [per_orang[k] for k in sorted(per_orang)],
    }


def ekspor_csv(jalur_csv: str | None = None, jalur: str | None = None) -> dict:
    """Tulis semua catatan ke CSV (terurut tanggal lalu nama).

    Kolom: tanggal, nama, jenis, jumlah, dibayar, sisa, lunas (ya/tidak),
    jatuh_tempo, keterangan. Berkas yang sudah ada ditimpa. Kembalikan
    {"berkas": jalur_csv, "baris": jumlah catatan yang ditulis}.
    """
    jalur_csv = jalur_csv or "bukuhutang.csv"
    catatan = daftar_catatan(jalur=jalur)
    with open(jalur_csv, "w", encoding="utf-8", newline="") as f:
        tulis = csv.writer(f)
        tulis.writerow(KOLOM_CSV)
        for c in catatan:
            tulis.writerow(
                [
                    c.get("tanggal", ""),
                    c.get("nama", ""),
                    c.get("jenis", ""),
                    c.get("jumlah", 0),
                    c.get("dibayar", 0),
                    sisa(c),
                    "ya" if c.get("lunas") else "tidak",
                    c.get("jatuh_tempo", ""),
                    c.get("keterangan", ""),
                ]
            )
    return {"berkas": jalur_csv, "baris": len(catatan)}


def direktori_cadangan(jalur: str | None = None) -> str:
    """Direktori cadangan: <direktori data>/cadangan (ikut env
    BUKUHUTANG_DATA bila jalur tidak diisi)."""
    jalur = jalur or jalur_data()
    return os.path.join(os.path.dirname(jalur), "cadangan")


def cadangkan(jalur: str | None = None, ke: str | None = None) -> dict:
    """Salin data.json ke <direktori cadangan>/data-YYYYMMDD-HHMMSS.json
    (buat direktori bila perlu; bila nama sudah ada, tambah akhiran -2,
    -3, ...). Raise ValueError bila belum ada data untuk dicadangkan.
    Kembalikan {"berkas": jalur cadangan, "jumlah": jumlah catatan}."""
    jalur = jalur or jalur_data()
    if not os.path.isfile(jalur):
        raise ValueError("Belum ada data untuk dicadangkan.")
    tujuan_dir = ke or direktori_cadangan(jalur)
    os.makedirs(tujuan_dir, exist_ok=True)
    stempel = datetime.now().strftime("%Y%m%d-%H%M%S")
    nama = f"data-{stempel}.json"
    tujuan = os.path.join(tujuan_dir, nama)
    akhiran = 2
    while os.path.exists(tujuan):
        tujuan = os.path.join(tujuan_dir, f"data-{stempel}-{akhiran}.json")
        akhiran += 1
    shutil.copyfile(jalur, tujuan)
    return {"berkas": tujuan, "jumlah": len(muat_catatan(jalur))}


def daftar_cadangan(jalur: str | None = None, ke: str | None = None) -> list:
    """Daftar jalur berkas cadangan (data-*.json) terurut terbaru dulu
    (nama berkas memuat stempel waktu, jadi urutan nama sudah kronologis).
    Bila direktori belum ada, kembalikan daftar kosong."""
    direktori = ke or direktori_cadangan(jalur)
    if not os.path.isdir(direktori):
        return []
    nama = [
        f
        for f in os.listdir(direktori)
        if f.startswith("data-") and f.endswith(".json")
    ]
    nama.sort(reverse=True)
    return [os.path.join(direktori, f) for f in nama]


def pulihkan(
    berkas: str | None = None,
    jalur: str | None = None,
    ke: str | None = None,
) -> dict:
    """Pulihkan data dari satu berkas cadangan (bawaan: cadangan terbaru).

    SEBELUM menimpa, data yang sedang aktif dicadangkan dulu — jadi
    pulihkan tidak pernah menghilangkan data. Berkas cadangan rusak,
    bukan JSON, atau bukan daftar catatan ditolak (ValueError).
    Kembalikan {"berkas", "jumlah", "cadangan_sebelumnya"} — yang terakhir
    None bila belum ada data aktif yang dicadangkan.
    """
    direktori = ke or direktori_cadangan(jalur)
    if berkas is None:
        daftar = daftar_cadangan(jalur, ke)
        if not daftar:
            raise ValueError("Belum ada cadangan untuk dipulihkan.")
        berkas = daftar[0]
    if not os.path.isfile(berkas):
        raise ValueError(f"Berkas cadangan tidak ditemukan: {berkas}.")
    try:
        with open(berkas, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        raise ValueError(
            f"Berkas cadangan rusak atau bukan JSON yang valid: {berkas}."
        )
    if not isinstance(data, list) or not all(
        isinstance(c, dict) for c in data
    ):
        raise ValueError("Berkas cadangan bukan daftar catatan yang valid.")
    jalur = jalur or jalur_data()
    cadangan_sebelumnya = None
    if os.path.isfile(jalur):
        cadangan_sebelumnya = cadangkan(jalur=jalur, ke=direktori)["berkas"]
    simpan_catatan(data, jalur)
    return {
        "berkas": berkas,
        "jumlah": len(data),
        "cadangan_sebelumnya": cadangan_sebelumnya,
    }
