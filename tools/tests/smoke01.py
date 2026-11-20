"""SMOKE-01: prueba de humo de la infraestructura de evidencia (AG0-T2).

Protocolo (experiments/protocols/SMOKE-01.md):
mide la duración de un sleep pseudoaleatorio determinista (semilla+run) y
comprueba que la deriva respecto al plan es < 50 ms. Si las 10 filas son OK,
la cadena exputil→CSV→summary está en pie.

Métricas: planned_s (dormir planificado), duration_s_repro, drift_ms.
"""
import time
from pathlib import Path

METRICS_FIELDS = ["planned_s", "duration_s_repro", "drift_ms"]
PARAMS = {"cooldown_s": 1.0}  # humo: cooldown corto


def status_fn(m: dict) -> tuple[str, str]:
    if abs(float(m["drift_ms"])) > 50:
        return "FAIL", f"deriva {m['drift_ms']} ms > 50 ms"
    return "OK", ""


def run(run_idx: int, ctx: dict) -> tuple[dict, list[Path]]:
    rng = ctx["_rng"]
    planned = 0.05 + rng.random() * 0.05  # 50-100 ms, determinista por semilla
    t0 = time.monotonic()
    time.sleep(planned)
    dur = time.monotonic() - t0
    return {
        "planned_s": round(planned, 6),
        "duration_s_repro": round(dur, 6),
        "drift_ms": round((dur - planned) * 1000, 3),
    }, []
