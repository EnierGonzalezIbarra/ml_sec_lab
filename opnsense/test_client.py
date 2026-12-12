"""Tests de unidad para opnsense/client.py (contrato C5).

Mockean requests.Session para no necesitar OPNsense real ni red.
"""
import unittest
from unittest.mock import patch, MagicMock


def _fake_session(json_return=None, raise_on_post=False):
    sess = MagicMock()
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.json = MagicMock(return_value=json_return or {"status": "ok"})
    sess.post = MagicMock(return_value=resp)
    sess.get = MagicMock(return_value=resp)
    if raise_on_post:
        sess.post = MagicMock(side_effect=Exception("api down"))
    return sess


class TestClientMethods(unittest.TestCase):
    def setUp(self):
        from opnsense.client import OPNsenseClient
        self.Client = OPNsenseClient

    def _client(self, sess):
        cli = self.Client.__new__(self.Client)
        cli.session = sess
        cli.base_url = "https://fake.opnsense"
        cli.auth = ("key", "secret")
        cli.verify = False
        cli.timeout = 20
        return cli

    def test_shaper_apply_ok(self):
        sess = _fake_session({"status": "ok"})
        cli = self._client(sess)
        body = cli.shaper_apply("pipe-ml-web", "5Mbit/s", "ml_flag_web")
        self.assertEqual(body, {"status": "ok"})
        url, kwargs = sess.post.call_args
        self.assertIn("/api/firewall/shaper/addItem", url[0])
        self.assertIn("shaper", kwargs["json"])
        self.assertEqual(kwargs["json"]["shaper"]["name"], "pipe-ml-web")

    def test_shaper_apply_raises_on_failed_status(self):
        sess = _fake_session({"status": "failed", "status_msg": "bad"})
        cli = self._client(sess)
        with self.assertRaises(RuntimeError):
            cli.shaper_apply("p", "1M", "a")

    def test_ids_config_ok(self):
        sess = _fake_session({"status": "ok"})
        cli = self._client(sess)
        body = cli.ids_config(enable=True, mode="IDS", interface="WAN")
        self.assertEqual(body, {"status": "ok"})
        url, kwargs = sess.post.call_args
        self.assertIn("/api/ids/set", url[0])
        self.assertEqual(kwargs["json"]["ids"]["mode"], "IDS")
        self.assertEqual(kwargs["json"]["ids"]["interface"], "WAN")


if __name__ == "__main__":
    unittest.main()
