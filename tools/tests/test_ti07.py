"""Tests de unidad para tools/ti07.py (AG2-T7).

Mockea OPNsenseClient para no necesitar OPNsense real.
"""
import unittest
from unittest.mock import patch, MagicMock



class TestTI07(unittest.TestCase):
    def test_run_aplica_todos_los_niveles(self):
        import tools.ti07 as ti07

        fake_cli = MagicMock()
        fake_cli.query_states.return_value = [{"id": "100/creator1"}]
        fake_cli.del_state.return_value = {"result": "killed"}
        fake_cli.shaper_apply.return_value = {"status": "ok"}
        fake_cli.nat_dnat.return_value = {"status": "ok"}
        fake_cli.rule_block.return_value = {"status": "ok"}
        fake_cli.alias_add.return_value = True
        fake_cli.alias_delete.return_value = True

        with patch.object(ti07, "OPNsenseClient", return_value=fake_cli), \
             patch("tools.ti07.time.sleep", return_value=None):
            res = ti07.run("ml_block_web", "198.51.100.9", 80, "10.10.0.50", 5)

        self.assertTrue(res["aplicado_todo"])
        self.assertTrue(res["niveles"]["nivel_1"]["applied"])
        self.assertTrue(res["niveles"]["nivel_1"]["killed"])
        self.assertTrue(res["niveles"]["nivel_2"]["applied"])
        self.assertTrue(res["niveles"]["nivel_3"]["applied"])
        self.assertTrue(res["niveles"]["nivel_4"]["applied"])
        self.assertTrue(res["niveles"]["nivel_4"]["alias_added"])
        self.assertTrue(res["niveles"]["nivel_4"]["alias_deleted"])

    def test_run_nivel_1_sin_estados_sigue_ok(self):
        import tools.ti07 as ti07

        fake_cli = MagicMock()
        fake_cli.query_states.return_value = []
        fake_cli.shaper_apply.return_value = {"status": "ok"}
        fake_cli.nat_dnat.return_value = {"status": "ok"}
        fake_cli.rule_block.return_value = {"status": "ok"}
        fake_cli.alias_add.return_value = True
        fake_cli.alias_delete.return_value = True

        with patch.object(ti07, "OPNsenseClient", return_value=fake_cli), \
             patch("tools.ti07.time.sleep", return_value=None):
            res = ti07.run("ml_block_web", "198.51.100.9", 80, "10.10.0.50", 5)

        self.assertTrue(res["aplicado_todo"])
        self.assertFalse(res["niveles"]["nivel_1"]["killed"])

    def test_run_uno_nivel_falla_no_ok(self):
        import tools.ti07 as ti07

        fake_cli = MagicMock()
        fake_cli.query_states.side_effect = Exception("api down")
        fake_cli.shaper_apply.return_value = {"status": "ok"}
        fake_cli.nat_dnat.return_value = {"status": "ok"}
        fake_cli.rule_block.return_value = {"status": "ok"}
        fake_cli.alias_add.return_value = True
        fake_cli.alias_delete.return_value = True

        with patch.object(ti07, "OPNsenseClient", return_value=fake_cli), \
             patch("tools.ti07.time.sleep", return_value=None):
            res = ti07.run("ml_block_web", "198.51.100.9", 80, "10.10.0.50", 5)

        self.assertFalse(res["aplicado_todo"])
        self.assertFalse(res["niveles"]["nivel_1"]["applied"])
        self.assertTrue(res["niveles"]["nivel_2"]["applied"])


if __name__ == "__main__":
    unittest.main()
