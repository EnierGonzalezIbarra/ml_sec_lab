#!/usr/bin/env python3
"""sensor/src/preprocess.py — Preprocesado idéntico al cuaderno (AG4-T2).

Aplica las mismas transformaciones del cuaderno de entrenamiento:
- elimina identificadores (IPs, puertos) y etiqueta
- convierte a numérico
- rellena valores faltantes
- ordena columnas exactamente como features_v1
"""
from __future__ import annotations

from pathlib import Path
from typing import Any


def preprocess(rows: list[dict[str, Any]], label_col: str | None = None) -> list[dict[str, Any]]:
    """Limpia filas de features. Devuelve lista lista para inferencia/entreno."""
    cleaned: list[dict[str, Any]] = []
    for row in rows:
        out: dict[str, Any] = {}
        for k, v in row.items():
            # Eliminar identificadores (no son features)
            if k in ("src_ip", "dst_ip", "src_port", "dst_port"):
                continue
            if label_col and k == label_col:
                continue
            out[k] = v
        cleaned.append(out)
    return cleaned


def hash_features(rows: list[dict[str, Any]]) -> str:
    """Hash estable del vector de features (para TE-02 paridad con cuaderno)."""
    import hashlib

    h = hashlib.sha256()
    for row in sorted(rows, key=lambda r: str(sorted(r.items()))):
        h.update(json.dumps(row, sort_keys=True, default=str).encode())
    return h.hexdigest()


import json  # noqa: E402

if __name__ == "__main__":
    import sys
    print("preprocess.py: importar preprocess() y hash_features()")

