"""Tests de unidad para attacks/ (AG-5).

Verifica estructura de attacks.yml y que los scripts generan ground truth.
"""
import csv
import shutil
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

REPO = Path(__file__).resolve().parent.parent.parent


class TestAttacksYaml(unittest.TestCase):
    def test_attacks_yml_exists_and_has_categories(self):
        p = REPO / "attacks" / "attacks.yml"
        self.assertTrue(p.exists(), "attacks.yml no existe")
        content = p.read_text()
        for cat in ["Reconnaissance", "Exploits", "DoS", "Backdoors",
                    "Fuzzers", "Analysis", "Generic", "Shellcode",
                    "Evasivas", "Worms"]:
            self.assertIn(cat, content, f"falta categoría {cat}")
        self.assertIn("expected_detectable", content)

    def test_attacks_yml_ta10_excluded(self):
        content = (REPO / "attacks" / "attacks.yml").read_text()
        self.assertIn("TA-10", content)
        self.assertIn("excluded: true", content)


class TestReconNmapGt(unittest.TestCase):
    def test_recon_writes_gt_csv(self):
        import attacks.scripts.recon_nmap as mod
        fake = MagicMock()
        fake.returncode = 0
        fake.stdout = ""
        fake.stderr = ""
        with patch.object(mod.subprocess, "run", return_value=fake):
            gt_dir = REPO / "attacks" / "groundtruth" / "TEST_EXP"
            if gt_dir.exists():
                shutil.rmtree(gt_dir)
            res = mod.run("10.10.0.5", "tcp_connect", "TEST_EXP", 1)
        self.assertTrue(res["ok"])
        gt_path = gt_dir / "run-01.csv"
        self.assertTrue(gt_path.exists(), f"{gt_path} no existe")
        with open(gt_path, newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertEqual(r["category"], "Reconnaissance")
        self.assertEqual(r["attack_name"], "tcp_connect")
        self.assertEqual(r["expected_detectable"], "yes")
        self.assertIn("ts_start_utc", r)
        self.assertIn("ts_end_utc", r)
        shutil.rmtree(gt_dir, ignore_errors=True)

    def test_fuzz_writes_gt_with_expected(self):
        import attacks.scripts.fuzz_http as mod
        fake = MagicMock()
        fake.returncode = 0
        fake.stdout = "200"
        fake.stderr = ""
        with patch.object(mod.subprocess, "run", return_value=fake):
            gt_dir = REPO / "attacks" / "groundtruth" / "TEST_EXP2"
            if gt_dir.exists():
                shutil.rmtree(gt_dir)
            res = mod.run("10.10.0.5", "http_fuzz_custom", "TEST_EXP2", 3)
        self.assertTrue(res["ok"])
        gt_path = gt_dir / "run-03.csv"
        self.assertTrue(gt_path.exists())
        with open(gt_path, newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["expected_detectable"], "yes")
        shutil.rmtree(gt_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()

