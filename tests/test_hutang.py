"""Unit test lapisan data BukuHutang (bukuhutang.hutang)."""

import json
import os
import tempfile
import unittest
from datetime import date

from bukuhutang.hutang import (
    bayar,
    daftar_catatan,
    format_rupiah,
    muat_catatan,
    normalisasi_nama,
    ringkasan,
    ringkasan_per_orang,
    simpan_catatan,
    sisa,
    tambah_catatan,
    validasi_tanggal,
)


class BasisTest(unittest.TestCase):
    """Berkas data sementara yang terisolasi per test."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.jalur = os.path.join(self.tmp.name, "data.json")

    def tearDown(self):
        self.tmp.cleanup()

    def isi(self, *catatan):
        """Tulis catatan langsung ke berkas (tanpa validasi)."""
        simpan_catatan(list(catatan), self.jalur)

    @staticmethod
    def buat(nama="budi", jumlah=50000, jenis="piutang", tanggal="2026-12-01",
             keterangan="", dibayar=0, lunas=False):
        return {
            "tanggal": tanggal,
            "nama": nama,
            "jenis": jenis,
            "jumlah": jumlah,
            "keterangan": keterangan,
            "dibayar": dibayar,
            "lunas": lunas,
        }


class TestTambahDanValidasi(BasisTest):
    def test_tambah_piutang_bawaan(self):
        c = tambah_catatan("Budi", 50000, jalur=self.jalur)
        self.assertEqual(c["nama"], "budi")
        self.assertEqual(c["jenis"], "piutang")
        self.assertEqual(c["jumlah"], 50000)
        self.assertEqual(c["dibayar"], 0)
        self.assertFalse(c["lunas"])
        self.assertEqual(c["tanggal"], date.today().isoformat())  # hari ini
        self.assertEqual(len(muat_catatan(self.jalur)), 1)

    def test_tambah_hutang_dengan_tanggal_dan_keterangan(self):
        c = tambah_catatan("Pemasok Beras", 200000, jenis="hutang",
                           tanggal="2026-12-01", keterangan="beras 50 kg",
                           jalur=self.jalur)
        self.assertEqual(c["nama"], "pemasok beras")
        self.assertEqual(c["jenis"], "hutang")
        self.assertEqual(c["tanggal"], "2026-12-01")
        self.assertEqual(c["keterangan"], "beras 50 kg")

    def test_jumlah_harus_bulat_lebih_dari_nol(self):
        for buruk in (0, -100, "50000", 12.5, True, None):
            with self.subTest(jumlah=buruk):
                with self.assertRaises(ValueError):
                    tambah_catatan("budi", buruk, jalur=self.jalur)

    def test_tanggal_harus_valid(self):
        for buruk in ("2026-13-40", "2026-02-30", "2026-12-2", "01-12-2026",
                      "kemarin", "2026/12/01"):
            with self.subTest(tanggal=buruk):
                with self.assertRaises(ValueError):
                    tambah_catatan("budi", 10000, tanggal=buruk, jalur=self.jalur)

    def test_jenis_harus_hutang_atau_piutang(self):
        with self.assertRaises(ValueError):
            tambah_catatan("budi", 10000, jenis="pinjaman", jalur=self.jalur)

    def test_nama_kosong_ditolak(self):
        for buruk in ("", "   "):
            with self.subTest(nama=buruk):
                with self.assertRaises(ValueError):
                    tambah_catatan(buruk, 10000, jalur=self.jalur)


class TestNormalisasiDanValidasiTanggal(unittest.TestCase):
    def test_normalisasi_nama_huruf_kecil_dan_spasi(self):
        self.assertEqual(normalisasi_nama("  Budi   Santoso "), "budi santoso")
        self.assertEqual(normalisasi_nama("PEMASOK BERAS"), "pemasok beras")
        self.assertEqual(normalisasi_nama("siti"), "siti")

    def test_validasi_tanggal(self):
        self.assertEqual(validasi_tanggal("2026-12-01"), "2026-12-01")
        self.assertEqual(validasi_tanggal("2024-02-29"), "2024-02-29")  # kabisat
        self.assertIsNone(validasi_tanggal("2026-02-29"))  # bukan kabisat
        self.assertIsNone(validasi_tanggal("2026-13-01"))
        self.assertIsNone(validasi_tanggal("2026-12-32"))
        self.assertIsNone(validasi_tanggal("2026-1-1"))
        self.assertIsNone(validasi_tanggal(""))


class TestDaftarDanFilter(BasisTest):
    def setUp(self):
        super().setUp()
        self.isi(
            self.buat("budi", 50000, "piutang", "2026-12-01"),
            self.buat("siti", 75000, "piutang", "2026-12-02"),
            self.buat("pemasok beras", 200000, "hutang", "2026-12-01"),
            self.buat("budi", 30000, "piutang", "2026-11-30",
                      dibayar=30000, lunas=True),
        )

    def test_daftar_terurut_tanggal_lalu_nama(self):
        hasil = daftar_catatan(jalur=self.jalur)
        self.assertEqual(
            [(c["tanggal"], c["nama"]) for c in hasil],
            [("2026-11-30", "budi"), ("2026-12-01", "budi"),
             ("2026-12-01", "pemasok beras"), ("2026-12-02", "siti")],
        )

    def test_filter_nama_cocok_sebagian_tanpa_peduli_huruf(self):
        hasil = daftar_catatan(nama="BUDI", jalur=self.jalur)
        self.assertEqual(len(hasil), 2)
        self.assertTrue(all("budi" in c["nama"] for c in hasil))
        hasil = daftar_catatan(nama="masok", jalur=self.jalur)
        self.assertEqual([c["nama"] for c in hasil], ["pemasok beras"])

    def test_filter_jenis(self):
        self.assertEqual(
            len(daftar_catatan(jenis="hutang", jalur=self.jalur)), 1)
        self.assertEqual(
            len(daftar_catatan(jenis="piutang", jalur=self.jalur)), 3)

    def test_filter_belum_lunas_saja(self):
        hasil = daftar_catatan(hanya_belum_lunas=True, jalur=self.jalur)
        self.assertEqual(len(hasil), 3)
        self.assertTrue(all(not c["lunas"] for c in hasil))

    def test_filter_gabungan(self):
        hasil = daftar_catatan(nama="budi", jenis="piutang",
                               hanya_belum_lunas=True, jalur=self.jalur)
        self.assertEqual(len(hasil), 1)
        self.assertEqual(hasil[0]["jumlah"], 50000)


class TestSimpanMuat(BasisTest):
    def test_round_trip(self):
        awal = [self.buat("budi", 50000, "piutang", "2026-12-01", "sembako"),
                self.buat("siti", 75000, "piutang", "2026-12-02")]
        simpan_catatan(awal, self.jalur)
        self.assertEqual(muat_catatan(self.jalur), awal)

    def test_berkas_belum_ada_kembalikan_kosong(self):
        self.assertEqual(muat_catatan(self.jalur), [])

    def test_berkas_rusak_kembalikan_kosong(self):
        with open(self.jalur, "w", encoding="utf-8") as f:
            f.write("{ini bukan json")
        self.assertEqual(muat_catatan(self.jalur), [])

    def test_berkas_bukan_daftar_kembalikan_kosong(self):
        with open(self.jalur, "w", encoding="utf-8") as f:
            json.dump({"nama": "budi"}, f)
        self.assertEqual(muat_catatan(self.jalur), [])

    def test_baris_bukan_dict_dilewati(self):
        with open(self.jalur, "w", encoding="utf-8") as f:
            json.dump([self.buat(), "rusak", 42], f)
        self.assertEqual(muat_catatan(self.jalur), [self.buat()])

    def test_simpan_buat_direktori_induk(self):
        dalam = os.path.join(self.tmp.name, "a", "b", "data.json")
        simpan_catatan([self.buat()], dalam)
        self.assertEqual(muat_catatan(dalam), [self.buat()])


class TestFormatRupiahDanSisa(unittest.TestCase):
    def test_format_rupiah(self):
        self.assertEqual(format_rupiah(0), "Rp0")
        self.assertEqual(format_rupiah(500), "Rp500")
        self.assertEqual(format_rupiah(50000), "Rp50.000")
        self.assertEqual(format_rupiah(1250000), "Rp1.250.000")

    def test_sisa(self):
        self.assertEqual(sisa({"jumlah": 50000, "dibayar": 20000}), 30000)
        self.assertEqual(sisa({"jumlah": 50000, "dibayar": 50000}), 0)
        self.assertEqual(sisa({"jumlah": 50000, "dibayar": 60000}), 0)  # tak negatif
        self.assertEqual(sisa({"jumlah": 50000}), 50000)


class TestRingkasan(BasisTest):
    def test_ringkasan_hitung_sisa_belum_lunas_saja(self):
        self.isi(
            self.buat("budi", 50000, "piutang", "2026-12-01", dibayar=20000),
            self.buat("siti", 75000, "piutang", "2026-12-02"),
            self.buat("pemasok beras", 200000, "hutang", "2026-12-01"),
            self.buat("budi", 30000, "piutang", "2026-11-30",
                      dibayar=30000, lunas=True),
        )
        r = ringkasan(self.jalur)
        self.assertEqual(r["jumlah_catatan"], 4)
        self.assertEqual(r["belum_lunas"], 3)
        # piutang belum lunas: 30000 (sisa Budi) + 75000 (Siti) = 105000
        self.assertEqual(r["total_piutang"], 105000)
        self.assertEqual(r["total_hutang"], 200000)

    def test_ringkasan_kosong(self):
        r = ringkasan(self.jalur)
        self.assertEqual(r, {"jumlah_catatan": 0, "belum_lunas": 0,
                             "total_piutang": 0, "total_hutang": 0})


class TestBayar(BasisTest):
    def test_bayar_sebagian(self):
        tambah_catatan("budi", 50000, jalur=self.jalur)
        hasil = bayar("Budi", 20000, jalur=self.jalur)
        self.assertEqual(hasil["dibayar"], 20000)
        self.assertEqual(hasil["sisa"], 30000)
        self.assertFalse(hasil["lunas"])
        self.assertEqual(hasil["catatan_dibayar"], 1)
        catatan = daftar_catatan(jalur=self.jalur)[0]
        self.assertEqual(catatan["dibayar"], 20000)
        self.assertFalse(catatan["lunas"])

    def test_bayar_lunas_pas(self):
        tambah_catatan("budi", 50000, jalur=self.jalur)
        hasil = bayar("budi", 50000, jalur=self.jalur)
        self.assertTrue(hasil["lunas"])
        self.assertEqual(hasil["sisa"], 0)
        self.assertTrue(daftar_catatan(jalur=self.jalur)[0]["lunas"])

    def test_bayar_fifo_tertua_dulu(self):
        tambah_catatan("budi", 50000, tanggal="2026-12-01", jalur=self.jalur)
        tambah_catatan("budi", 30000, tanggal="2026-12-02", jalur=self.jalur)
        hasil = bayar("budi", 60000, jalur=self.jalur)
        self.assertEqual(hasil["catatan_dibayar"], 2)
        self.assertEqual(hasil["sisa"], 20000)
        self.assertFalse(hasil["lunas"])
        tertua, terbaru = daftar_catatan(jalur=self.jalur)
        self.assertTrue(tertua["lunas"])
        self.assertEqual(tertua["dibayar"], 50000)
        self.assertEqual(terbaru["dibayar"], 10000)
        self.assertFalse(terbaru["lunas"])

    def test_bayar_fifo_lunasi_semua(self):
        tambah_catatan("budi", 50000, tanggal="2026-12-01", jalur=self.jalur)
        tambah_catatan("budi", 30000, tanggal="2026-12-02", jalur=self.jalur)
        hasil = bayar("budi", 80000, jalur=self.jalur)
        self.assertTrue(hasil["lunas"])
        self.assertEqual(hasil["sisa"], 0)
        self.assertTrue(all(c["lunas"] for c in daftar_catatan(jalur=self.jalur)))

    def test_bayar_hutang_jenis_terpisah(self):
        tambah_catatan("budi", 50000, jenis="piutang", jalur=self.jalur)
        tambah_catatan("budi", 40000, jenis="hutang", jalur=self.jalur)
        hasil = bayar("budi", 40000, jenis="hutang", jalur=self.jalur)
        self.assertTrue(hasil["lunas"])
        piutang = daftar_catatan(jenis="piutang", jalur=self.jalur)[0]
        self.assertFalse(piutang["lunas"])  # piutang tak ikut terbayar

    def test_bayar_melebihi_sisa_ditolak(self):
        tambah_catatan("budi", 50000, jalur=self.jalur)
        with self.assertRaises(ValueError):
            bayar("budi", 60000, jalur=self.jalur)
        # data tidak berubah
        self.assertEqual(daftar_catatan(jalur=self.jalur)[0]["dibayar"], 0)

    def test_bayar_tanpa_catatan_belum_lunas_ditolak(self):
        with self.assertRaises(ValueError):
            bayar("takada", 10000, jalur=self.jalur)
        tambah_catatan("budi", 50000, jalur=self.jalur)
        bayar("budi", 50000, jalur=self.jalur)
        with self.assertRaises(ValueError):
            bayar("budi", 10000, jalur=self.jalur)

    def test_bayar_jumlah_tidak_valid_ditolak(self):
        tambah_catatan("budi", 50000, jalur=self.jalur)
        for buruk in (0, -100, "10000", 12.5, True):
            with self.subTest(jumlah=buruk):
                with self.assertRaises(ValueError):
                    bayar("budi", buruk, jalur=self.jalur)

    def test_bayar_nama_dinormalisasi(self):
        tambah_catatan("Budi Santoso", 50000, jalur=self.jalur)
        hasil = bayar("  BUDI santoso ", 50000, jalur=self.jalur)
        self.assertEqual(hasil["nama"], "budi santoso")
        self.assertTrue(hasil["lunas"])


class TestRingkasanPerOrang(BasisTest):
    def setUp(self):
        super().setUp()
        tambah_catatan("Budi", 50000, tanggal="2026-12-01", jalur=self.jalur)
        tambah_catatan("Budi", 30000, tanggal="2026-12-02", jalur=self.jalur)
        tambah_catatan("Siti", 75000, tanggal="2026-12-02", jalur=self.jalur)
        tambah_catatan("Pemasok Beras", 200000, jenis="hutang",
                       tanggal="2026-12-01", jalur=self.jalur)
        bayar("budi", 20000, jalur=self.jalur)

    def test_angka_cocok(self):
        hasil = ringkasan_per_orang(jalur=self.jalur)
        self.assertEqual([o["nama"] for o in hasil],
                         ["budi", "pemasok beras", "siti"])  # terurut nama
        budi = hasil[0]
        self.assertEqual(budi["total_piutang"], 80000)
        self.assertEqual(budi["sisa_piutang"], 60000)  # 80000 - 20000
        self.assertEqual(budi["total_hutang"], 0)
        self.assertEqual(budi["sisa_hutang"], 0)
        self.assertEqual(budi["belum_lunas"], 2)
        pemasok = hasil[1]
        self.assertEqual(pemasok["total_hutang"], 200000)
        self.assertEqual(pemasok["sisa_hutang"], 200000)
        self.assertEqual(pemasok["total_piutang"], 0)
        siti = hasil[2]
        self.assertEqual(siti["total_piutang"], 75000)
        self.assertEqual(siti["sisa_piutang"], 75000)
        self.assertEqual(siti["belum_lunas"], 1)

    def test_filter_satu_nama(self):
        hasil = ringkasan_per_orang(nama="BUDI", jalur=self.jalur)
        self.assertEqual(len(hasil), 1)
        self.assertEqual(hasil[0]["nama"], "budi")
        self.assertEqual(hasil[0]["total_piutang"], 80000)

    def test_nama_tak_ada_kembalikan_kosong(self):
        self.assertEqual(ringkasan_per_orang(nama="takada", jalur=self.jalur), [])
        self.assertEqual(ringkasan_per_orang(jalur="/tmp/tidak-ada-bukuhutang.json"), [])

    def test_orang_lunas_tetap_muncul_dengan_sisa_nol(self):
        bayar("siti", 75000, jalur=self.jalur)
        hasil = ringkasan_per_orang(nama="siti", jalur=self.jalur)
        self.assertEqual(hasil[0]["total_piutang"], 75000)
        self.assertEqual(hasil[0]["sisa_piutang"], 0)
        self.assertEqual(hasil[0]["belum_lunas"], 0)


if __name__ == "__main__":
    unittest.main()
