"""Tests de unidad para suricata/ (AG-6).

Verifica estructura de reglas y snapshot sin requerir Suricata real.
"""
import unittest
from pathlib import Path


class TestSuricataRules(unittest.TestCase):
    def test_canaria_rules_exist(self):
        p = Path(__file__).resolve().parent.parent.parent / "suricata" / "rules" / "canaria.rules"
        self.assertTrue(p.exists(), f"{p} no existe")
        content = p.read_text()
        self.assertIn("LAB CANARY TI-04", content)
        self.assertIn("sid:1000001", content)
        self.assertIn("alert tcp", content)

    def test_snapshot_md_exists(self):
        p = Path(__file__).resolve().parent.parent.parent / "suricata" / "rules" / "snapshot_et_open.md"
        self.assertTrue(p.exists())
        content = p.read_text()
        self.assertIn("ET Open", content)
        self.assertIn("PCAP live mode", content)
        self.assertIn("29.899", content)


if __name__ == "__main__":
    unittest.main()

