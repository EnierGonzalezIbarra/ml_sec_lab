"""Tests de unidad para nat_dnat y rule_block de opnsense/client.py."""
import unittest
from unittest.mock import patch, MagicMock


class _Resp:
    def __init__(self, data):
        self._data = data
    def raise_for_status(self):
        pass
    def json(self):
        return self._data


class _Sess:
    def __init__(self):
        self.calls = []
    def post(self, url, **kw):
        self.calls.append((url, kw.get("json")))
        return _Resp({"status": "ok"})


class TestNatBlock(unittest.TestCase):
    def test_nat_dnat(self):
        from opnsense.client import OPNsenseClient
        sess = _Sess()
        cli = OPNsenseClient.__new__(OPNsenseClient)
        cli.session = sess
        cli.base_url = "https://fake.opnsense"
        cli.auth = ("k", "s")
        cli.verify = False
        cli.timeout = 20
        body = cli.nat_dnat("ml_honey_web", 80, "10.10.0.50")
        self.assertEqual(body, {"status": "ok"})
        url, payload = sess.calls[0]
        self.assertIn("/api/firewall/nat/addItem", url)
        self.assertEqual(payload["nat"]["rule"]["source"], "ml_honey_web")
        self.assertEqual(payload["nat"]["rule"]["target"], "10.10.0.50")

    def test_rule_block(self):
        from opnsense.client import OPNsenseClient
        sess = _Sess()
        cli = OPNsenseClient.__new__(OPNsenseClient)
        cli.session = sess
        cli.base_url = "https://fake.opnsense"
        cli.auth = ("k", "s")
        cli.verify = False
        cli.timeout = 20
        body = cli.rule_block("ml_block_web", 443)
        self.assertEqual(body, {"status": "ok"})
        url, payload = sess.calls[0]
        self.assertIn("/api/firewall/rule/addItem", url)
        self.assertEqual(payload["rule"]["action"], "block")


if __name__ == "__main__":
    unittest.main()
