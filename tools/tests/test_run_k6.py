"""Tests de unidad para tools/run_k6.py (AG-3, TT-01).

Mockean subprocess para no necesitar k6 instalado ni red.
"""
import unittest
from unittest.mock import patch, MagicMock


class _Proc:
    def __init__(self, rc, stdout, stderr=""):
        self.returncode = rc
        self.stdout = stdout
        self.stderr = stderr


class TestRunK6(unittest.TestCase):
    def test_run_k6_ok_parsea_handleSummary(self):
        import tools.run_k6 as rk6
        summary_json = json.dumps({
            "rps": 45.2,
            "p95_ms": 120.5,
            "error_rate": 0.01,
            "checks": 0.99,
        })
        proc = _Proc(0, summary_json)
        with patch("tools.run_k6.subprocess.run", return_value=proc):
            res = rk6.run_k6("load/k6/http_web.js")
        self.assertIsNone(res["k6_error"])
        self.assertEqual(res["rps"], 45.2)
        self.assertEqual(res["p95_ms"], 120.5)
        self.assertEqual(res["error_rate"], 0.01)

    def test_run_k6_k6_no_instalado(self):
        import tools.run_k6 as rk6
        with patch("tools.run_k6.subprocess.run", side_effect=FileNotFoundError("k6")):
            res = rk6.run_k6("load/k6/http_web.js")
        self.assertIsNotNone(res["k6_error"])
        self.assertIsNone(res["rps"])

    def test_run_k6_salida_no_cero(self):
        import tools.run_k6 as rk6
        proc = _Proc(1, "", "k6: connection refused")
        with patch("tools.run_k6.subprocess.run", return_value=proc):
            res = rk6.run_k6("load/k6/http_web.js")
        self.assertIsNotNone(res["k6_error"])
        self.assertIsNone(res["rps"])


import json

if __name__ == "__main__":
    unittest.main()
