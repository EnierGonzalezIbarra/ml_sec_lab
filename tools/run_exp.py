#!/usr/bin/env python3
"""Despachador oficial de pruebas: tools/run_exp.py <ID> [--n 10].

Cada prueba vive en tools/tests/<id_lower>.py y define:

    METRICS_FIELDS = [...]
    PARAMS = {...}                      # opcional
    def status_fn(metrics) -> (status, fail_reason)   # opcional
    def run(run_idx: int, ctx: dict) -> (metrics: dict, artifacts: list[Path])

ctx incluye _rng (random.Random semillado) y _run_dir (Path de artefactos).
"""
import argparse
import importlib
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from lib import exputil  # noqa: E402


def load_test(test_id: str):
    mod = importlib.import_module(f"tools.tests.{re.sub(r'[^a-z0-9]', '', test_id.lower())}")
    return mod


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("test_id")
    ap.add_argument("--n", type=int, default=10)
    args = ap.parse_args()

    mod = load_test(args.test_id)
    fn = getattr(mod, "run", None)
    if fn is None:
        print(f"ERROR: {mod.__name__} no define run()", file=sys.stderr)
        return 2

    params = dict(getattr(mod, "PARAMS", {}))
    params.setdefault("seed", 20261120)  # semilla fija por defecto
    exputil.run_repeated(
        args.test_id, fn, n=args.n,
        params=params,
        metrics_fields=getattr(mod, "METRICS_FIELDS", []),
        status_fn=getattr(mod, "status_fn", None),
        cooldown_s=float(params.get("cooldown_s", 10.0)),
        warmup=getattr(mod, "warmup", None),
        param_set=str(params.get("param_set", "default")),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
