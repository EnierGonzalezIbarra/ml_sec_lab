#!/usr/bin/env python3
"""tools/run_k6.py — ejecuta un script k6 y devuelve una fila de métricas.

Ejecuta `k6 run <script>`, parsea el JSON de handleSummary y devuelve un
dict con las métricas agregadas (rps, p95_ms, error_rate, ...). No requiere
el lab desplegado si k6 no está instalado: devuelve valores nulos y falla
gracefully.

Uso: python tools/run_k6.py <script.js> [--env WEB_URL=...]
"""
from __future__ import annotations

import json
import subprocess
import os
from pathlib import Path
from typing import Any


def run_k6(script: str, env: dict[str, str] | None = None,
           timeout_s: int = 120) -> dict[str, Any]:
    """Ejecuta k6 y devuelve dict de métricas del handleSummary."""
    run_env = dict(os.environ)
    if env:
        run_env.update(env)
    try:
        out = subprocess.run(
            ["k6", "run", script],
            capture_output=True, text=True, timeout=timeout_s, env=run_env,
        )
        if out.returncode != 0:
            return {"k6_error": out.stderr.strip() or f"exit {out.returncode}",
                    "rps": None, "p95_ms": None, "error_rate": None}
        # handleSummary imprime el JSON a stdout bajo la clave "stdout"
        summary = json.loads(out.stdout)
        return {
            "rps": summary.get("rps"),
            "p95_ms": summary.get("p95_ms"),
            "error_rate": summary.get("error_rate"),
            "checks": summary.get("checks"),
            "k6_error": None,
        }
    except FileNotFoundError:
        return {"k6_error": "k6 no instalado",
                "rps": None, "p95_ms": None, "error_rate": None,
                "checks": None}
    except Exception as e:  # k6 falló o JSON inválido
        return {"k6_error": f"{type(e).__name__}: {e}",
                "rps": None, "p95_ms": None, "error_rate": None,
                "checks": None}


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="ejecuta k6 y métricas CSV-ready")
    ap.add_argument("script")
    ap.add_argument("--env", action="append", default=[],
                    help="VAR=valor (puede repetirse)")
    args = ap.parse_args(argv)
    env = {}
    for e in args.env:
        if "=" in e:
            k, v = e.split("=", 1)
            env[k] = v
    res = run_k6(args.script, env)
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res.get("k6_error") is None else 1


if __name__ == "__main__":
    raise SystemExit(main())

