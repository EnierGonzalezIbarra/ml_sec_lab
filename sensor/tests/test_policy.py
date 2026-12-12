"""Tests de unidad para sensor/src/policy.py (AG4-T5)."""
import unittest
import sys
sys.path.insert(0, "sensor/src")
from policy import PolicyEngine, Decision


class TestPolicy(unittest.TestCase):
    def setUp(self):
        self.eng = PolicyEngine(shared_ip_recent_benign=False)

    def test_nivel_0_solo_registro(self):
        d = self.eng.decide("ml", 0.2, "M0")
        self.assertEqual(d.level, 0)
        self.assertIsNone(d.ttl_s)

    def test_nivel_1_cortar_flujo(self):
        d = self.eng.decide("ml", 0.45, "M0")
        self.assertEqual(d.level, 1)

    def test_nivel_2_limitar_tasa(self):
        d = self.eng.decide("ml", 0.65, "M0")
        self.assertEqual(d.level, 2)

    def test_nivel_3_desviar_honeypot(self):
        d = self.eng.decide("ml", 0.85, "M0")
        self.assertEqual(d.level, 3)
        self.assertIsNotNone(d.collateral_estimated)

    def test_nivel_4_block_acotado(self):
        d = self.eng.decide("ml", 0.95, "M0")
        self.assertEqual(d.level, 4)
        self.assertIsNotNone(d.ttl_s)

    def test_ip_compartida_top_en_nivel_2(self):
        eng = PolicyEngine(shared_ip_recent_benign=True)
        d = eng.decide("ml", 0.95, "M0", service_shared=True)
        self.assertEqual(d.level, 2)  # topeado por IP compartida

    def test_m3_suricata_sube_nivel(self):
        eng = PolicyEngine()
        d1 = eng.decide("suricata", 0.5, "M0")
        d2 = eng.decide("suricata", 0.5, "M3")
        self.assertGreaterEqual(d2.level, d1.level)


if __name__ == "__main__":
    unittest.main()

