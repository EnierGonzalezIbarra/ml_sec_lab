#!/usr/bin/env python3
"""sensor/src/inference.py — Inferencia de modelos ML (AG4-T3/T4).

Carga modelos versionados (RF, XGB, MLP, Isolation Forest, Autoencoder) y
registra latencia por flujo. Image tag = git sha de los modelos.
"""
from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Any


def load_model(model_path: str) -> Any:
    """Carga un modelo serializado (pickle) desde model_path."""
    with open(model_path, "rb") as fh:
        return pickle.load(fh)


def predict(model: Any, features: dict[str, Any]) -> tuple[Any, float]:
    """Ejecuta inferencia sobre un flujo. Devuelve (prediccion, latencia_ms)."""
    import time

    t0 = time.perf_counter()
    # features -> vector ordenado (debe coincidir con el entrenamiento)
    vec = [features.get(k, 0) for k in sorted(features.keys())]
    pred = model.predict([vec])[0] if hasattr(model, "predict") else None
    lat_ms = round((time.perf_counter() - t0) * 1000, 3)
    return pred, lat_ms


if __name__ == "__main__":
    print("inference.py: importar load_model() y predict()")

