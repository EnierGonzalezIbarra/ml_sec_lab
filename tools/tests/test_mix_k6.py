"""Tests de unidad para load/k6/mix.js (AG-3 TT-09).

Verifica que el script mix.js exista y tenga la estructura esperada.
"""
import unittest
from pathlib import Path


class TestMixK6(unittest.TestCase):
    def test_mix_js_exists_and_has_services(self):
        p = Path(__file__).resolve().parent.parent.parent / "load" / "k6" / "mix.js"
        self.assertTrue(p.exists(), f"{p} no existe")
        content = p.read_text()
        self.assertIn("web_http", content)
        self.assertIn("web_https", content)
        self.assertIn("dns", content)
        self.assertIn("handleSummary", content)

    def test_https_js_exists(self):
        p = Path(__file__).resolve().parent.parent.parent / "load" / "k6" / "https_web.js"
        self.assertTrue(p.exists())
        content = p.read_text()
        self.assertIn("https://", content)
        self.assertIn("handleSummary", content)


if __name__ == "__main__":
    unittest.main()
