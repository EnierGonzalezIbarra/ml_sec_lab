"""Tests de unidad para tools/tr05.py (AG2-T6).

Mockea OPNsenseClient para no necesitar OPNsense real.
"""
import unittest
from unittest.mock import patch, MagicMock


class TestTR05(unittest.TestCase):
    def test_run_bloqueo_y_desbloqueo_ttl(self):
        import tools.tr05 as tr05

        fake_cli = MagicMock()
        fake_cli.alias_add.return_value = True
        fake_cli.alias_list.side_effect = [["198.51.100.9"], []]  # tras add sí, tras delete no
        fake_cli.alias_delete.return_value = True

        with patch.object(tr05, "OPNsenseClient", return_value=fake_cli), \
             patch("tools.tr05.time.sleep", return_value=None):
            res = tr05.run("ml_block_web", "198.51.100.9", 5)

        self.assertTrue(res["ok"])
        self.assertTrue(res["alias_added"])
        self.assertTrue(res["ip_in_alias_after_add"])
        self.assertTrue(res["alias_deleted"])
        self.assertFalse(res["ip_in_alias_after_delete"])
        fake_cli.alias_add.assert_called_once_with("ml_block_web", ["198.51.100.9"])
        fake_cli.alias_delete.assert_called_once_with("ml_block_web", ["198.51.100.9"])

    def test_run_no_ok_si_ip_permanece_despues_de_ttl(self):
        import tools.tr05 as tr05

        fake_cli = MagicMock()
        fake_cli.alias_add.return_value = True
        fake_cli.alias_list.side_effect = [["198.51.100.9"], ["198.51.100.9"]]  # IP permanece
        fake_cli.alias_delete.return_value = True

        with patch.object(tr05, "OPNsenseClient", return_value=fake_cli), \
             patch("tools.tr05.time.sleep", return_value=None):
            res = tr05.run("ml_block_web", "198.51.100.9", 5)

        self.assertFalse(res["ok"])


if __name__ == "__main__":
    unittest.main()
