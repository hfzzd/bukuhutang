"""Test end-to-end CLI BukuHutang lewat subprocess.

Tiap test memakai berkas data sendiri di /tmp (env BUKUHUTANG_DATA),
jadi tidak menyentuh data asli pengguna.
"""

import os
import subprocess
import sys
import tempfile
import unittest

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
        self.assertEqual(r.stdout.strip(), "bukuhutang 0.1.0")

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
