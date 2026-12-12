"""Tests de unidad para experiments/protocols/ (AG-7).

Verifica que los protocolos existen y tienen las secciones requeridas.
"""
import unittest
from pathlib import Path


MIS_IDS = ["E1", "E2", "B1", "B3", "B4", "B5"]
REQUIRED = ["## Pregunta", "## Condición", "## Procedimiento",
            "## Métricas y esquema CSV", "## Criterio de aceptación"]


class TestProtocols(unittest.TestCase):
    PROTOCOLS_DIR = Path(__file__).resolve().parent.parent.parent / "experiments" / "protocols"

    def test_protocolos_existen(self):
        for pid in MIS_IDS:
            p = self.PROTOCOLS_DIR / f"{pid}.md"
            self.assertTrue(p.exists(), f"{pid}.md no existe")

    def test_protocolo_tiene_secciones(self):
        for pid in MIS_IDS:
            content = (self.PROTOCOLS_DIR / f"{pid}.md").read_text()
            for sec in REQUIRED:
                self.assertIn(sec, content, f"{pid}.md falta sección {sec}")

    def test_esquema_csv_presente(self):
        for pid in MIS_IDS:
            content = (self.PROTOCOLS_DIR / f"{pid}.md").read_text()
            self.assertIn(".csv", content, f"{pid}.md no menciona esquema CSV")


if __name__ == "__main__":
    unittest.main()

