"""Unit test lapisan data BukuHutang (bukuhutang.hutang)."""

import csv
import json
import os
import tempfile
import unittest
from datetime import date

from bukuhutang.hutang import (
    KOLOM_CSV,
    bayar,
    daftar_catatan,
    ekspor_csv,
    format_rupiah,
    jatuh_tempo_mendekat,
    laporan_bulanan,
    muat_catatan,
    normalisasi_nama,
    ringkasan,
    ringkasan_per_orang,
    simpan_catatan,
    sisa,
    tambah_catatan,
    validasi_bulan,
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
             keterangan="", dibayar=0, lunas=False, jatuh_tempo=""):
        return {
            "tanggal": tanggal,
            "nama": nama,
            "jenis": jenis,
            "jumlah": jumlah,
            "keterangan": keterangan,
            "dibayar": dibayar,
            "lunas": lunas,
            "jatuh_tempo": jatuh_tempo,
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


class TestJatuhTempo(BasisTest):
    def test_tambah_dengan_jatuh_tempo_valid(self):
        c = tambah_catatan("budi", 50000, tanggal="2026-12-01",
                           jatuh_tempo="2026-12-10", jalur=self.jalur)
        self.assertEqual(c["jatuh_tempo"], "2026-12-10")
        self.assertEqual(muat_catatan(self.jalur)[0]["jatuh_tempo"], "2026-12-10")

    def test_tambah_tanpa_jatuh_tempo_disimpan_kosong(self):
        c = tambah_catatan("budi", 50000, jalur=self.jalur)
        self.assertEqual(c["jatuh_tempo"], "")

    def test_jatuh_tempo_tidak_valid_ditolak(self):
        for buruk in ("2026-13-40", "2026-02-30", "2026-12-2",
                      "10-12-2026", "kemarin", "2026/12/10"):
            with self.subTest(jatuh_tempo=buruk):
                with self.assertRaises(ValueError):
                    tambah_catatan("budi", 10000, jatuh_tempo=buruk,
                                   jalur=self.jalur)
        self.assertEqual(muat_catatan(self.jalur), [])  # tak ada yang tersimpan

    def test_catatan_lama_tanpa_jatuh_tempo_tetap_terbaca(self):
        # Catatan dari Day-1 tidak punya kunci "jatuh_tempo" sama sekali.
        lama = self.buat("budi", 50000, "piutang", "2026-12-01")
        del lama["jatuh_tempo"]
        self.isi(lama)
        hasil = daftar_catatan(jalur=self.jalur)
        self.assertEqual(len(hasil), 1)
        self.assertEqual(hasil[0]["nama"], "budi")
        # Pengingat tidak error dan tidak memasukkan catatan tanpa tempo.
        self.assertEqual(
            jatuh_tempo_mendekat(hari_ini="2026-12-03", jalur=self.jalur), [])


class TestIngatkan(BasisTest):
    """Hari acuan tetap 2026-12-03, jendela bawaan 7 hari."""

    def setUp(self):
        super().setUp()
        self.isi(
            self.buat("lewat", 50000, "piutang", "2026-12-01",
                      jatuh_tempo="2026-12-01"),   # selisih -2
            self.buat("hari ini", 10000, "piutang", "2026-12-01",
                      jatuh_tempo="2026-12-03"),   # selisih 0
            self.buat("besok", 20000, "piutang", "2026-12-02",
                      jatuh_tempo="2026-12-04"),   # selisih 1
            self.buat("lima hari", 30000, "piutang", "2026-12-02",
                      jatuh_tempo="2026-12-08"),   # selisih 5
            self.buat("jauh", 40000, "piutang", "2026-12-02",
                      jatuh_tempo="2026-12-20"),   # selisih 17, di luar jendela
            self.buat("tanpa tempo", 60000, "piutang", "2026-12-02"),
            self.buat("lunas", 70000, "piutang", "2026-11-01",
                      dibayar=70000, lunas=True, jatuh_tempo="2026-11-01"),
        )

    def test_masuk_lewat_hari_ini_besok_dan_dalam_jendela(self):
        hasil = jatuh_tempo_mendekat(hari_ini="2026-12-03", jalur=self.jalur)
        self.assertEqual(
            [(c["nama"], c["selisih_hari"]) for c in hasil],
            [("lewat", -2), ("hari ini", 0), ("besok", 1), ("lima hari", 5)],
        )

    def test_lunas_tanpa_tempo_dan_luar_jendela_tidak_masuk(self):
        hasil = jatuh_tempo_mendekat(hari_ini="2026-12-03", jalur=self.jalur)
        nama = [c["nama"] for c in hasil]
        self.assertNotIn("lunas", nama)
        self.assertNotIn("tanpa tempo", nama)
        self.assertNotIn("jauh", nama)

    def test_dalam_n_kecil_menyaring(self):
        hasil = jatuh_tempo_mendekat(dalam_hari=1, hari_ini="2026-12-03",
                                     jalur=self.jalur)
        self.assertEqual([c["nama"] for c in hasil],
                         ["lewat", "hari ini", "besok"])

    def test_dalam_nol_hanya_lewat_dan_hari_ini(self):
        hasil = jatuh_tempo_mendekat(dalam_hari=0, hari_ini="2026-12-03",
                                     jalur=self.jalur)
        self.assertEqual([c["nama"] for c in hasil], ["lewat", "hari ini"])

    def test_dalam_negatif_ditolak(self):
        with self.assertRaises(ValueError):
            jatuh_tempo_mendekat(dalam_hari=-1, hari_ini="2026-12-03",
                                 jalur=self.jalur)

    def test_tempo_rusak_dilewati_bukan_error(self):
        rusak = self.buat("rusak", 90000, "piutang", "2026-12-01",
                          jatuh_tempo="2026-13-40")
        self.isi(*muat_catatan(self.jalur), rusak)
        hasil = jatuh_tempo_mendekat(hari_ini="2026-12-03", jalur=self.jalur)
        self.assertNotIn("rusak", [c["nama"] for c in hasil])

    def test_terurut_jatuh_tempo(self):
        hasil = jatuh_tempo_mendekat(dalam_hari=30, hari_ini="2026-12-03",
                                     jalur=self.jalur)
        tempo = [c["jatuh_tempo"] for c in hasil]
        self.assertEqual(tempo, sorted(tempo))
        self.assertIn("jauh", [c["nama"] for c in hasil])  # jendela besar


class TestEksporCSV(BasisTest):
    def setUp(self):
        super().setUp()
        tambah_catatan("Budi", 50000, tanggal="2026-12-01",
                       keterangan="sembako", jatuh_tempo="2026-12-10",
                       jalur=self.jalur)
        bayar("budi", 20000, jalur=self.jalur)
        tambah_catatan("Siti", 75000, tanggal="2026-12-02", jalur=self.jalur)
        bayar("siti", 75000, jalur=self.jalur)  # lunas
        tambah_catatan("Pemasok Beras", 200000, jenis="hutang",
                       tanggal="2026-12-01", jalur=self.jalur)
        self.csv = os.path.join(self.tmp.name, "keluar.csv")

    def _baca_csv(self):
        with open(self.csv, "r", encoding="utf-8", newline="") as f:
            return list(csv.reader(f))

    def test_isi_kolom_dan_jumlah_baris_cocok(self):
        hasil = ekspor_csv(self.csv, self.jalur)
        self.assertEqual(hasil["baris"], 3)
        self.assertEqual(hasil["berkas"], self.csv)
        baris = self._baca_csv()
        self.assertEqual(baris[0], list(KOLOM_CSV))
        self.assertEqual(len(baris), 4)  # header + 3 catatan
        # Terurut tanggal lalu nama: budi (12-01), pemasok beras (12-01), siti.
        self.assertEqual(
            baris[1],
            ["2026-12-01", "budi", "piutang", "50000", "20000", "30000",
             "tidak", "2026-12-10", "sembako"])
        self.assertEqual(
            baris[2],
            ["2026-12-01", "pemasok beras", "hutang", "200000", "0", "200000",
             "tidak", "", ""])
        self.assertEqual(
            baris[3],
            ["2026-12-02", "siti", "piutang", "75000", "75000", "0",
             "ya", "", ""])

    def test_data_kosong_hanya_header(self):
        kosong = os.path.join(self.tmp.name, "kosong.csv")
        hasil = ekspor_csv(kosong, os.path.join(self.tmp.name, "tak-ada.json"))
        self.assertEqual(hasil["baris"], 0)
        with open(kosong, "r", encoding="utf-8", newline="") as f:
            self.assertEqual(list(csv.reader(f)), [list(KOLOM_CSV)])

    def test_berkas_lama_ditimpa(self):
        with open(self.csv, "w", encoding="utf-8") as f:
            f.write("isi lama yang harus hilang\n")
        ekspor_csv(self.csv, self.jalur)
        self.assertEqual(self._baca_csv()[0], list(KOLOM_CSV))


class TestLaporanBulanan(BasisTest):
    def setUp(self):
        super().setUp()
        # Desember: Budi 50000 (bayar 20000), Siti 75000 (lunas),
        # Pemasok hutang 200000, Rina 30000 (bayar 10000).
        tambah_catatan("Budi", 50000, tanggal="2026-12-01", jalur=self.jalur)
        bayar("budi", 20000, jalur=self.jalur)
        tambah_catatan("Siti", 75000, tanggal="2026-12-02", jalur=self.jalur)
        bayar("siti", 75000, jalur=self.jalur)
        tambah_catatan("Pemasok Beras", 200000, jenis="hutang",
                       tanggal="2026-12-01", jalur=self.jalur)
        tambah_catatan("Rina", 30000, tanggal="2026-12-03", jalur=self.jalur)
        bayar("rina", 10000, jalur=self.jalur)
        # November: Andi 100000 — tidak masuk laporan Desember.
        tambah_catatan("Andi", 100000, tanggal="2026-11-15", jalur=self.jalur)

    def test_angka_bulan_cocok_hitungan_tangan(self):
        lap = laporan_bulanan("2026-12", self.jalur)
        self.assertEqual(lap["bulan"], "2026-12")
        self.assertEqual(lap["jumlah_catatan"], 4)
        # Piutang: 50000 + 75000 + 30000 = 155000; hutang: 200000.
        self.assertEqual(lap["total_piutang"], 155000)
        self.assertEqual(lap["total_hutang"], 200000)
        # Dibayar: 20000 (Budi) + 75000 (Siti) + 10000 (Rina) = 105000.
        self.assertEqual(lap["total_dibayar"], 105000)
        self.assertEqual(lap["lunas"], 1)  # hanya Siti
        self.assertEqual(
            [(o["nama"], o["total_piutang"], o["total_hutang"],
              o["dibayar"], o["lunas"]) for o in lap["per_orang"]],
            [("budi", 50000, 0, 20000, 0),
             ("pemasok beras", 0, 200000, 0, 0),
             ("rina", 30000, 0, 10000, 0),
             ("siti", 75000, 0, 75000, 1)],
        )

    def test_bulan_lain_hanya_catatan_bulan_itu(self):
        lap = laporan_bulanan("2026-11", self.jalur)
        self.assertEqual(lap["jumlah_catatan"], 1)
        self.assertEqual(lap["total_piutang"], 100000)
        self.assertEqual(lap["total_hutang"], 0)
        self.assertEqual(lap["per_orang"][0]["nama"], "andi")

    def test_bulan_kosong_angka_nol(self):
        lap = laporan_bulanan("2027-01", self.jalur)
        self.assertEqual(lap["jumlah_catatan"], 0)
        self.assertEqual(lap["total_piutang"], 0)
        self.assertEqual(lap["total_hutang"], 0)
        self.assertEqual(lap["total_dibayar"], 0)
        self.assertEqual(lap["lunas"], 0)
        self.assertEqual(lap["per_orang"], [])

    def test_bulan_tidak_valid_ditolak(self):
        for buruk in ("2026-13", "2026-1", "2026-12-01", "desember",
                      "2026/12", "12-2026"):
            with self.subTest(bulan=buruk):
                with self.assertRaises(ValueError):
                    laporan_bulanan(buruk, self.jalur)

    def test_validasi_bulan(self):
        self.assertEqual(validasi_bulan("2026-12"), "2026-12")
        self.assertEqual(validasi_bulan("2024-02"), "2024-02")
        for buruk in ("2026-13", "2026-00", "2026-1", "2026-12-01", ""):
            with self.subTest(bulan=buruk):
                self.assertIsNone(validasi_bulan(buruk))
