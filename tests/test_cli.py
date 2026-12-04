"""Test end-to-end CLI BukuHutang lewat subprocess.

Tiap test memakai berkas data sendiri di /tmp (env BUKUHUTANG_DATA),
jadi tidak menyentuh data asli pengguna.
"""

import csv
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta

AKAR_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class BasisCLITest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = os.path.join(self.tmp.name, "data.json")
        self.env = dict(os.environ, BUKUHUTANG_DATA=self.data)

    def tearDown(self):
        self.tmp.cleanup()

    def jalan(self, *args):
        """Jalankan `python3 -m bukuhutang ...`, kembalikan CompletedProcess."""
        return subprocess.run(
            [sys.executable, "-m", "bukuhutang", *args],
            cwd=AKAR_REPO,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=30,
        )


class TestVersionDanRingkasan(BasisCLITest):
    def test_version(self):
        r = self.jalan("--version")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), "bukuhutang 0.2.0")

    def test_ringkasan_kosong_ramah(self):
        r = self.jalan()
        self.assertEqual(r.returncode, 0)
        self.assertIn("Belum ada catatan hutang-piutang.", r.stdout)
        self.assertIn("catat", r.stdout)

    def test_ringkasan_setelah_catat(self):
        self.jalan("catat", "Budi", "50000", "--tanggal", "2026-12-01")
        self.jalan("catat", "Pemasok Beras", "200000", "--jenis", "hutang",
                   "--tanggal", "2026-12-01")
        r = self.jalan()
        self.assertEqual(r.returncode, 0)
        self.assertIn("Catatan: 2 (2 belum lunas)", r.stdout)
        self.assertIn("Piutang belum tertagih: Rp50.000", r.stdout)
        self.assertIn("Hutang belum dibayar  : Rp200.000", r.stdout)


class TestCatat(BasisCLITest):
    def test_catat_piutang(self):
        r = self.jalan("catat", "Budi", "50000", "--tanggal", "2026-12-01",
                       "--keterangan", "belanja sembako")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Tercatat: Piutang Rp50.000 atas nama budi (2026-12-01)",
                      r.stdout)
        self.assertIn("belanja sembako", r.stdout)

    def test_catat_hutang(self):
        r = self.jalan("catat", "Pemasok Beras", "200000", "--jenis", "hutang",
                       "--tanggal", "2026-12-01")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Tercatat: Hutang Rp200.000 atas nama pemasok beras",
                      r.stdout)

    def test_catat_jumlah_nol_error_ramah_exit_1(self):
        r = self.jalan("catat", "Budi", "0")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Maaf", r.stderr)
        self.assertIn("lebih dari 0", r.stderr)

    def test_catat_tanggal_tidak_valid_error_ramah_exit_1(self):
        r = self.jalan("catat", "Budi", "50000", "--tanggal", "2026-13-40")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Maaf", r.stderr)
        self.assertIn("YYYY-MM-DD", r.stderr)

    def test_catat_jenis_tidak_valid_exit_2(self):
        r = self.jalan("catat", "Budi", "50000", "--jenis", "pinjaman")
        self.assertEqual(r.returncode, 2)  # argparse menolak pilihan

    def test_catat_dengan_jatuh_tempo(self):
        r = self.jalan("catat", "Budi", "50000", "--tanggal", "2026-12-01",
                       "--jatuh-tempo", "2026-12-10")
        self.assertEqual(r.returncode, 0)
        self.assertIn("jatuh tempo 2026-12-10", r.stdout)

    def test_catat_jatuh_tempo_tidak_valid_error_ramah_exit_1(self):
        r = self.jalan("catat", "Budi", "50000", "--jatuh-tempo", "2026-13-40")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Maaf", r.stderr)
        self.assertIn("YYYY-MM-DD", r.stderr)


class TestDaftar(BasisCLITest):
    def setUp(self):
        super().setUp()
        self.jalan("catat", "Budi", "50000", "--tanggal", "2026-12-01")
        self.jalan("catat", "Siti", "75000", "--tanggal", "2026-12-02")
        self.jalan("catat", "Pemasok Beras", "200000", "--jenis", "hutang",
                   "--tanggal", "2026-12-01")

    def test_daftar_semua_terurut_tanggal(self):
        r = self.jalan("daftar")
        self.assertEqual(r.returncode, 0)
        baris = [b for b in r.stdout.splitlines() if b.strip()]
        self.assertEqual(len(baris), 3)
        self.assertIn("2026-12-01", baris[0])
        self.assertIn("budi", baris[0])
        self.assertIn("Rp50.000", baris[0])
        self.assertIn("siti", baris[2])

    def test_daftar_filter_nama(self):
        r = self.jalan("daftar", "--nama", "BUDI")
        self.assertEqual(r.returncode, 0)
        self.assertIn("budi", r.stdout)
        self.assertNotIn("siti", r.stdout)

    def test_daftar_filter_jenis(self):
        r = self.jalan("daftar", "--jenis", "hutang")
        self.assertEqual(r.returncode, 0)
        self.assertIn("pemasok beras", r.stdout)
        self.assertNotIn("budi", r.stdout)

    def test_daftar_kosong_ramah_exit_0(self):
        r = self.jalan("daftar", "--nama", "TakAda")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Belum ada catatan yang cocok.", r.stdout)

    def test_daftar_belum_lunas_sembunyikan_yang_lunas(self):
        self.jalan("bayar", "Siti", "75000")
        r = self.jalan("daftar", "--belum-lunas")
        self.assertEqual(r.returncode, 0)
        self.assertNotIn("siti", r.stdout)
        self.assertIn("budi", r.stdout)

    def test_daftar_tampilkan_jatuh_tempo_bila_ada(self):
        self.jalan("catat", "Rina", "30000", "--tanggal", "2026-12-03",
                   "--jatuh-tempo", "2026-12-10")
        r = self.jalan("daftar")
        self.assertEqual(r.returncode, 0)
        self.assertIn("jatuh tempo 2026-12-10", r.stdout)
        # Catatan tanpa tempo tidak menampilkan frasa itu.
        self.assertEqual(r.stdout.count("jatuh tempo"), 1)


class TestBayar(BasisCLITest):
    def setUp(self):
        super().setUp()
        self.jalan("catat", "Budi", "50000", "--tanggal", "2026-12-01")
        self.jalan("catat", "Budi", "30000", "--tanggal", "2026-12-02")

    def test_bayar_sebagian(self):
        r = self.jalan("bayar", "Budi", "20000")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Terima kasih, piutang budi sudah dibayar Rp20.000",
                      r.stdout)
        self.assertIn("sisa Rp60.000", r.stdout)  # 80000 - 20000

    def test_bayar_lunas(self):
        self.jalan("bayar", "Budi", "50000")
        r = self.jalan("bayar", "Budi", "30000")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Lunas!", r.stdout)
        self.assertIn("tidak ada sisa", r.stdout)

    def test_bayar_melebihi_sisa_error_ramah_exit_1(self):
        r = self.jalan("bayar", "Budi", "90000")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Maaf", r.stderr)
        self.assertIn("melebihi sisa", r.stderr)

    def test_bayar_tanpa_catatan_error_ramah_exit_1(self):
        r = self.jalan("bayar", "TakAda", "10000")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Maaf", r.stderr)
        self.assertIn("Tidak ada piutang", r.stderr)

    def test_bayar_jumlah_nol_error_ramah_exit_1(self):
        r = self.jalan("bayar", "Budi", "0")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Maaf", r.stderr)


class TestOrang(BasisCLITest):
    def setUp(self):
        super().setUp()
        self.jalan("catat", "Budi", "50000", "--tanggal", "2026-12-01")
        self.jalan("catat", "Siti", "75000", "--tanggal", "2026-12-02")
        self.jalan("catat", "Pemasok Beras", "200000", "--jenis", "hutang",
                   "--tanggal", "2026-12-01")
        self.jalan("bayar", "Budi", "20000")

    def test_orang_semua_terurut_nama_angka_cocok(self):
        r = self.jalan("orang")
        self.assertEqual(r.returncode, 0)
        self.assertLess(r.stdout.index("budi:"), r.stdout.index("pemasok beras:"))
        self.assertLess(r.stdout.index("pemasok beras:"),
                        r.stdout.index("siti:"))
        self.assertIn("Piutang: total Rp50.000, sisa Rp30.000", r.stdout)
        self.assertIn("Hutang : total Rp200.000, sisa Rp200.000", r.stdout)
        self.assertIn("Piutang: total Rp75.000, sisa Rp75.000", r.stdout)
        self.assertIn("Catatan belum lunas: 1", r.stdout)

    def test_orang_satu_nama(self):
        r = self.jalan("orang", "--nama", "Budi")
        self.assertEqual(r.returncode, 0)
        self.assertIn("budi:", r.stdout)
        self.assertNotIn("siti:", r.stdout)

    def test_orang_tak_ada_ramah_exit_0(self):
        r = self.jalan("orang", "--nama", "TakAda")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Belum ada catatan atas nama TakAda.", r.stdout)


if __name__ == "__main__":
    unittest.main()


class TestIngatkan(BasisCLITest):
    def setUp(self):
        super().setUp()
        # Tanggal relatif terhadap hari ini (VM), supaya test tidak rapuh.
        hari_ini = date.today()
        self.tempo = lambda n: (hari_ini + timedelta(days=n)).isoformat()
        self.jalan("catat", "Lewat", "50000", "--tanggal", "2026-12-01",
                   "--jatuh-tempo", self.tempo(-2))
        self.jalan("catat", "HariIni", "10000", "--tanggal", "2026-12-01",
                   "--jatuh-tempo", self.tempo(0))
        self.jalan("catat", "Besok", "20000", "--tanggal", "2026-12-02",
                   "--jatuh-tempo", self.tempo(1))
        self.jalan("catat", "Jauh", "40000", "--tanggal", "2026-12-02",
                   "--jatuh-tempo", self.tempo(20))
        self.jalan("catat", "TanpaTempo", "60000", "--tanggal", "2026-12-02")
        self.jalan("catat", "Lunas", "70000", "--tanggal", "2026-11-01",
                   "--jatuh-tempo", self.tempo(-30))
        self.jalan("bayar", "Lunas", "70000")

    def test_ingatkan_kelompokkan_lewat_dan_dekat(self):
        r = self.jalan("ingatkan")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Sudah lewat jatuh tempo:", r.stdout)
        self.assertIn("lewat 2 hari", r.stdout)
        self.assertIn("Jatuh tempo dalam 7 hari ke depan:", r.stdout)
        self.assertIn("hari ini", r.stdout)
        self.assertIn("besok", r.stdout)
        self.assertIn("lewat", r.stdout)
        self.assertIn("hariini", r.stdout)
        self.assertIn("besok", r.stdout)

    def test_ingatkan_tidak_masukkan_lunas_tanpa_tempo_atau_jauh(self):
        r = self.jalan("ingatkan")
        self.assertEqual(r.returncode, 0)
        self.assertNotIn("jauh", r.stdout)
        self.assertNotIn("tanpatempo", r.stdout)
        self.assertNotIn("lunas", r.stdout)

    def test_ingatkan_dalam_nol_hanya_lewat_dan_hari_ini(self):
        r = self.jalan("ingatkan", "--dalam", "0")
        self.assertEqual(r.returncode, 0)
        self.assertIn("lewat", r.stdout)
        self.assertIn("hariini", r.stdout)
        self.assertNotIn("besok", r.stdout)

    def test_ingatkan_dalam_negatif_ditolak_exit_1(self):
        r = self.jalan("ingatkan", "--dalam", "-1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Maaf", r.stderr)

    def test_ingatkan_kosong_ramah_exit_0(self):
        r = self.jalan("ingatkan", "--dalam", "0")
        # Ada yang lewat + hari ini, jadi pakai jendela kosong lain: hapus data.
        os.remove(self.data)
        r = self.jalan("ingatkan")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Aman!", r.stdout)


class TestEkspor(BasisCLITest):
    def setUp(self):
        super().setUp()
        self.jalan("catat", "Budi", "50000", "--tanggal", "2026-12-01",
                   "--keterangan", "sembako", "--jatuh-tempo", "2026-12-10")
        self.jalan("bayar", "Budi", "20000")
        self.jalan("catat", "Siti", "75000", "--tanggal", "2026-12-02")
        self.jalan("bayar", "Siti", "75000")
        self.csv = os.path.join(self.tmp.name, "keluar.csv")

    def test_ekspor_isi_cocok_dan_pesan_jumlah(self):
        r = self.jalan("ekspor", "--ke", self.csv)
        self.assertEqual(r.returncode, 0)
        self.assertIn("2 catatan diekspor ke", r.stdout)
        with open(self.csv, "r", encoding="utf-8", newline="") as f:
            baris = list(csv.reader(f))
        self.assertEqual(
            baris[0],
            ["tanggal", "nama", "jenis", "jumlah", "dibayar", "sisa",
             "lunas", "jatuh_tempo", "keterangan"])
        self.assertEqual(len(baris), 3)
        self.assertEqual(
            baris[1],
            ["2026-12-01", "budi", "piutang", "50000", "20000", "30000",
             "tidak", "2026-12-10", "sembako"])
        self.assertEqual(baris[2][7:9], ["", ""])  # Siti lunas, tanpa tempo
        self.assertEqual(baris[2][6], "ya")

    def test_ekspor_ke_berkas_bawaan(self):
        r = self.jalan("ekspor")
        # Bawaan: bukuhutang.csv di direktori kerja (AKAR_REPO saat test).
        self.assertEqual(r.returncode, 0)
        self.assertIn("bukuhutang.csv", r.stdout)
        bawaan = os.path.join(AKAR_REPO, "bukuhutang.csv")
        try:
            self.assertTrue(os.path.exists(bawaan))
        finally:
            if os.path.exists(bawaan):
                os.remove(bawaan)

    def test_ekspor_ulang_menimpa_berkas_lama(self):
        self.jalan("ekspor", "--ke", self.csv)
        r = self.jalan("ekspor", "--ke", self.csv)
        self.assertEqual(r.returncode, 0)
        self.assertIn("menimpa berkas lama", r.stdout)

    def test_ekspor_data_kosong_header_saja(self):
        os.remove(self.data)
        r = self.jalan("ekspor", "--ke", self.csv)
        self.assertEqual(r.returncode, 0)
        self.assertIn("header saja", r.stdout)
        with open(self.csv, "r", encoding="utf-8", newline="") as f:
            self.assertEqual(len(list(csv.reader(f))), 1)


class TestLaporan(BasisCLITest):
    def setUp(self):
        super().setUp()
        self.jalan("catat", "Budi", "50000", "--tanggal", "2026-12-01")
        self.jalan("bayar", "Budi", "20000")
        self.jalan("catat", "Siti", "75000", "--tanggal", "2026-12-02")
        self.jalan("bayar", "Siti", "75000")
        self.jalan("catat", "Pemasok Beras", "200000", "--jenis", "hutang",
                   "--tanggal", "2026-12-01")
        self.jalan("catat", "Rina", "30000", "--tanggal", "2026-12-03")
        self.jalan("bayar", "Rina", "10000")
        self.jalan("catat", "Andi", "100000", "--tanggal", "2026-11-15")

    def test_laporan_angka_cocok(self):
        r = self.jalan("laporan", "2026-12")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Laporan 2026-12:", r.stdout)
        self.assertIn("Catatan baru : 4", r.stdout)
        self.assertIn("Piutang dicatat: Rp155.000", r.stdout)
        self.assertIn("Hutang dicatat : Rp200.000", r.stdout)
        self.assertIn("Sudah dibayar  : Rp105.000", r.stdout)
        self.assertIn("Catatan lunas  : 1", r.stdout)
        self.assertIn("budi: piutang Rp50.000, hutang Rp0, dibayar Rp20.000, lunas 0",
                      r.stdout)
        self.assertIn("siti: piutang Rp75.000, hutang Rp0, dibayar Rp75.000, lunas 1",
                      r.stdout)
        self.assertNotIn("andi", r.stdout)  # catatan November tidak masuk

    def test_laporan_bulan_kosong_ramah_exit_0(self):
        r = self.jalan("laporan", "2027-01")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Belum ada catatan di bulan 2027-01.", r.stdout)

    def test_laporan_bulan_tidak_valid_ditolak_exit_1(self):
        for buruk in ("2026-13", "2026-1", "2026-12-01"):
            with self.subTest(bulan=buruk):
                r = self.jalan("laporan", buruk)
                self.assertEqual(r.returncode, 1)
                self.assertIn("Maaf", r.stderr)
                self.assertIn("YYYY-MM", r.stderr)


class TestRingkasanPengingat(BasisCLITest):
    def setUp(self):
        super().setUp()
        hari_ini = date.today()
        self.tempo = lambda n: (hari_ini + timedelta(days=n)).isoformat()

    def test_ringkasan_tampilkan_pengingat_bila_ada_tempo_dekat_atau_lewat(self):
        self.jalan("catat", "Lewat", "50000", "--tanggal", "2026-12-01",
                   "--jatuh-tempo", self.tempo(-2))
        self.jalan("catat", "Dekat", "20000", "--tanggal", "2026-12-02",
                   "--jatuh-tempo", self.tempo(2))
        self.jalan("catat", "Jauh", "40000", "--tanggal", "2026-12-02",
                   "--jatuh-tempo", self.tempo(20))
        r = self.jalan()
        self.assertEqual(r.returncode, 0)
        self.assertIn("Catatan: 3 (3 belum lunas)", r.stdout)
        self.assertIn("Pengingat jatuh tempo:", r.stdout)
        self.assertIn("lewat", r.stdout)
        self.assertIn("dekat", r.stdout)
        self.assertIn("2 hari lagi", r.stdout)
        self.assertNotIn("jauh", r.stdout)  # di luar jendela 7 hari

    def test_ringkasan_tanpa_pengingat_bila_tidak_ada_tempo_dekat(self):
        self.jalan("catat", "Jauh", "40000", "--tanggal", "2026-12-02",
                   "--jatuh-tempo", self.tempo(20))
        self.jalan("catat", "TanpaTempo", "60000", "--tanggal", "2026-12-02")
        r = self.jalan()
        self.assertEqual(r.returncode, 0)
        self.assertIn("Catatan: 2 (2 belum lunas)", r.stdout)
        self.assertNotIn("Pengingat jatuh tempo:", r.stdout)

    def test_ringkasan_tanpa_pengingat_bila_semua_yang_bertempo_sudah_lunas(self):
        self.jalan("catat", "Lewat", "50000", "--tanggal", "2026-12-01",
                   "--jatuh-tempo", self.tempo(-2))
        self.jalan("bayar", "Lewat", "50000")
        r = self.jalan()
        self.assertEqual(r.returncode, 0)
        self.assertIn("Catatan: 1 (0 belum lunas)", r.stdout)
        self.assertNotIn("Pengingat jatuh tempo:", r.stdout)


class TestHapusCLI(BasisCLITest):
    def setUp(self):
        super().setUp()
        self.jalan("catat", "Budi", "50000", "--tanggal", "2026-12-01",
                   "--keterangan", "sembako")
        self.jalan("catat", "Budi", "30000", "--tanggal", "2026-12-02")
        self.jalan("catat", "Siti", "75000", "--tanggal", "2026-12-01")

    def test_hapus_pratinjau_tanpa_ya_tidak_menghapus(self):
        r = self.jalan("hapus", "Budi", "--tanggal", "2026-12-01")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Catatan yang akan dihapus:", r.stdout)
        self.assertIn("Rp50.000", r.stdout)
        self.assertIn("Jalankan lagi dengan --ya", r.stdout)
        r = self.jalan("daftar", "--nama", "budi")
        self.assertIn("Rp50.000", r.stdout)
        self.assertIn("Rp30.000", r.stdout)  # keduanya masih ada

    def test_hapus_dengan_ya_menghapus(self):
        r = self.jalan("hapus", "Budi", "--tanggal", "2026-12-01", "--ya")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Dihapus:", r.stdout)
        self.assertIn("Rp50.000", r.stdout)
        r = self.jalan("daftar", "--nama", "budi")
        self.assertNotIn("Rp50.000", r.stdout)
        self.assertIn("Rp30.000", r.stdout)
        self.assertIn("siti", self.jalan("daftar").stdout)  # yang lain utuh

    def test_hapus_ambigu_ditolak_tanpa_menghapus(self):
        r = self.jalan("hapus", "Budi")
        self.assertEqual(r.returncode, 1)
        self.assertIn("2 catatan", r.stderr)
        self.assertIn("persempit", r.stderr)
        r = self.jalan("daftar", "--nama", "budi")
        self.assertIn("Rp50.000", r.stdout)
        self.assertIn("Rp30.000", r.stdout)

    def test_hapus_tidak_ada_ditolak_exit_1(self):
        r = self.jalan("hapus", "TakAda")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Tidak ada catatan atas nama TakAda yang cocok.",
                      r.stdout)

    def test_hapus_tanggal_tidak_valid_ditolak_exit_1(self):
        r = self.jalan("hapus", "Budi", "--tanggal", "2026-13-40")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Maaf", r.stderr)
        self.assertIn("YYYY-MM-DD", r.stderr)


class TestUbahCLI(BasisCLITest):
    def setUp(self):
        super().setUp()
        self.jalan("catat", "Budi", "50000", "--tanggal", "2026-12-01",
                   "--keterangan", "sembako")
        self.jalan("bayar", "Budi", "20000")  # sudah dibayar Rp20.000
        self.jalan("catat", "Budi", "30000", "--tanggal", "2026-12-02")
        self.tempo5 = (date.today() + timedelta(days=5)).isoformat()

    def test_ubah_pratinjau_tanpa_ya_tidak_mengubah(self):
        r = self.jalan("ubah", "Budi", "--tanggal", "2026-12-01",
                       "--jumlah", "60000")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Catatan lama:", r.stdout)
        self.assertIn("Perubahan yang akan diterapkan:", r.stdout)
        self.assertIn("jumlah: Rp50.000 → Rp60.000", r.stdout)
        self.assertIn("Jalankan lagi dengan --ya", r.stdout)
        r = self.jalan("daftar", "--nama", "budi")
        self.assertIn("Rp50.000", r.stdout)
        self.assertNotIn("Rp60.000", r.stdout)

    def test_ubah_jumlah_dengan_ya(self):
        r = self.jalan("ubah", "Budi", "--tanggal", "2026-12-01",
                       "--jumlah", "60000", "--ya")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Berhasil diubah:", r.stdout)
        self.assertIn("Sebelum:", r.stdout)
        self.assertIn("Sesudah:", r.stdout)
        self.assertIn("Rp60.000", r.stdout)
        r = self.jalan("daftar", "--nama", "budi")
        self.assertIn("Rp60.000", r.stdout)

    def test_ubah_keterangan_dan_tempo_dengan_ya(self):
        r = self.jalan("ubah", "Budi", "--tanggal", "2026-12-01",
                       "--keterangan", "belanja sayur",
                       "--jatuh-tempo", self.tempo5, "--ya")
        self.assertEqual(r.returncode, 0)
        self.assertIn("belanja sayur", r.stdout)
        self.assertIn(self.tempo5, r.stdout)
        r = self.jalan("daftar", "--nama", "budi")
        self.assertIn("belanja sayur", r.stdout)
        self.assertIn(f"jatuh tempo {self.tempo5}", r.stdout)

    def test_ubah_jenis_dengan_ya(self):
        r = self.jalan("ubah", "Budi", "--tanggal", "2026-12-01",
                       "--jenis-baru", "hutang", "--ya")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Berhasil diubah:", r.stdout)
        self.assertIn("Sesudah: 2026-12-01  Hutang", r.stdout)
        r = self.jalan("daftar", "--jenis", "hutang")
        self.assertIn("budi", r.stdout)

    def test_ubah_jumlah_lebih_kecil_dari_dibayar_ditolak(self):
        r = self.jalan("ubah", "Budi", "--tanggal", "2026-12-01",
                       "--jumlah", "10000", "--ya")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Maaf", r.stderr)
        self.assertIn("lebih kecil dari yang sudah dibayar", r.stderr)
        r = self.jalan("daftar", "--nama", "budi")
        self.assertIn("Rp50.000", r.stdout)  # tidak berubah

    def test_ubah_ambigu_ditolak(self):
        r = self.jalan("ubah", "Budi", "--jumlah", "60000")
        self.assertEqual(r.returncode, 1)
        self.assertIn("2 catatan", r.stderr)
        self.assertIn("persempit", r.stderr)

    def test_ubah_tanpa_perubahan_ditolak_exit_1(self):
        r = self.jalan("ubah", "Budi", "--tanggal", "2026-12-01")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Maaf", r.stderr)
        self.assertIn("tidak ada perubahan", r.stderr)


class TestCadanganCLI(BasisCLITest):
    def setUp(self):
        super().setUp()
        self.jalan("catat", "Budi", "50000", "--tanggal", "2026-12-01")
        self.jalan("catat", "Siti", "75000", "--tanggal", "2026-12-02")
        self.dir_cadangan = os.path.join(self.tmp.name, "cadangan")

    def test_cadangkan_membuat_berkas(self):
        r = self.jalan("cadangkan")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Berhasil! 2 catatan dicadangkan ke", r.stdout)
        self.assertIn("data-", r.stdout)
        berkas = [f for f in os.listdir(self.dir_cadangan)
                  if f.startswith("data-") and f.endswith(".json")]
        self.assertEqual(len(berkas), 1)

    def test_cadangan_daftar_terbaru_dulu(self):
        self.jalan("cadangkan")
        r = self.jalan("cadangan")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Cadangan yang ada (1, terbaru dulu):", r.stdout)
        self.assertIn("data-", r.stdout)

    def test_cadangan_kosong_ramah_exit_0(self):
        r = self.jalan("cadangan")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Belum ada cadangan.", r.stdout)

    def test_pulihkan_dari_terbaru_dan_data_lama_dicadangkan(self):
        self.jalan("cadangkan")  # v1: budi + siti
        self.jalan("catat", "Rina", "30000", "--tanggal", "2026-12-03")
        r = self.jalan("pulihkan")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Berhasil! Data dipulihkan dari", r.stdout)
        self.assertIn("(2 catatan)", r.stdout)
        self.assertIn("Data sebelumnya sudah dicadangkan ke", r.stdout)
        r = self.jalan("daftar")
        self.assertNotIn("rina", r.stdout)
        self.assertIn("budi", r.stdout)
        r = self.jalan("cadangan")
        self.assertIn("Cadangan yang ada (2, terbaru dulu):", r.stdout)

    def test_pulihkan_tanpa_cadangan_ditolak_exit_1(self):
        r = self.jalan("pulihkan")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Maaf", r.stderr)
        self.assertIn("Belum ada cadangan", r.stderr)

    def test_pulihkan_berkas_rusak_ditolak_exit_1(self):
        os.makedirs(self.dir_cadangan, exist_ok=True)
        rusak = os.path.join(self.dir_cadangan, "data-20261204-120000.json")
        with open(rusak, "w", encoding="utf-8") as f:
            f.write("{ini bukan json")
        r = self.jalan("pulihkan", "--dari", rusak)
        self.assertEqual(r.returncode, 1)
        self.assertIn("Maaf", r.stderr)
        self.assertIn("rusak", r.stderr)
        r = self.jalan("daftar")
        self.assertIn("budi", r.stdout)  # data utuh
