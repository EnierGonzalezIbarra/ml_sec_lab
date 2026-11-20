#!/usr/bin/env python3
"""Disciplina de evidencia del laboratorio (AG0-T2).

Toda prueba pasa por run_repeated():
  - N repeticiones (por defecto 10) con cooldown entre corridas
  - por repetición: env.json (git SHA, host, loadavg, parámetros, semilla),
    run.csv (métricas de esa repetición) y artefactos crudos
  - al terminar: experiments/results/<ID>.csv (1 fila por repetición)
    y experiments/results/<ID>_summary.csv (media, std, min, max, IC95%)

Los CSV crudos y agregados se generan aquí; nunca a mano.
"""
from __future__ import annotations

import csv
import datetime
import json
import math
import platform
import random
import statistics
import subprocess
import time
from pathlib import Path
from typing import Callable

REPO = Path(__file__).resolve().parent.parent
RAW_DIR = REPO / "experiments" / "raw"
RESULTS_DIR = REPO / "experiments" / "results"

STD_COLS = ["exp_id", "run", "param_set", "ts_start_utc", "ts_end_utc",
            "duration_s", "git_sha", "status", "fail_reason"]


def git_sha() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=REPO, text=True).strip()
    except Exception:
        return "nogit"


def loadavg() -> str:
    try:
        return open("/proc/loadavg").read().split("\n")[0].strip()
    except Exception:
        return "?"


def env_meta(exp_id: str, run: int, params: dict, seed: int) -> dict:
    return {
        "exp_id": exp_id,
        "run": run,
        "ts_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "git_sha": git_sha(),
        "host": platform.node(),
        "kernel": platform.release(),
        "python": platform.python_version(),
        "loadavg": loadavg(),
        "seed": seed,
        "params": params,
    }


def _t95(values: list[float]) -> float | None:
    """IC95% por t-Student (n hasta 30); None si no hay datos suficientes."""
    n = len(values)
    if n < 2:
        return None
    # valores t bilaterales para IC95%
    t_table = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776, 6: 2.571, 7: 2.447,
               8: 2.365, 9: 2.306, 10: 2.262, 11: 2.228, 12: 2.201,
               15: 2.145, 20: 2.093, 25: 2.064, 30: 2.045}
    t = t_table.get(n, 2.0)
    sd = statistics.stdev(values)
    return t * sd / math.sqrt(n)


def _numeric(fields: list[str], row: dict) -> dict[str, float]:
    out = {}
    for f in fields:
        v = row.get(f)
        try:
            out[f] = float(v)
        except (TypeError, ValueError):
            pass
    return out


def run_repeated(exp_id: str,
                 fn: Callable[[int, dict], tuple[dict, list[Path]]],
                 n: int = 10,
                 params: dict | None = None,
                 metrics_fields: list[str] | None = None,
                 status_fn: Callable[[dict], tuple[str, str]] | None = None,
                 cooldown_s: float = 10.0,
                 warmup: Callable[[], None] | None = None,
                 param_set: str = "default") -> list[dict]:
    """Ejecuta fn(run, params) n veces y deja toda la evidencia en disco.

    fn devuelve (metrics, artifacts); artifacts es una lista de ficheros a
    copiar a raw/<ID>/run-NN/. status_fn(metrics) -> (status, fail_reason).
    Devuelve las filas del CSV agregado.
    """
    params = params or {}
    seed = int(params.get("seed", random.SystemRandom().randrange(2**31)))
    run_dir_base = RAW_DIR / exp_id
    run_dir_base.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for run in range(1, n + 1):
        run_dir = run_dir_base / f"run-{run:02d}"
        run_dir.mkdir(parents=True, exist_ok=True)
        if warmup:
            warmup()

        meta = env_meta(exp_id, run, params, seed)
        rng = random.Random(seed + run)
        t0 = time.monotonic()
        ts0 = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        status, fail_reason = "OK", ""
        metrics, artifacts = {}, []
        try:
            metrics, artifacts = fn(run, {**params, "_rng": rng, "_run_dir": run_dir})
        except Exception as e:  # un fallo no se oculta: fila FAIL con motivo
            status, fail_reason = "FAIL", f"{type(e).__name__}: {e}"
        duration_s = round(time.monotonic() - t0, 4)
        ts1 = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

        if status == "OK" and status_fn:
            status, fail_reason = status_fn(metrics)

        meta["ts_end_utc"] = ts1
        meta["duration_s"] = duration_s
        meta["status"] = status
        meta["fail_reason"] = fail_reason
        (run_dir / "env.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))

        row = {"exp_id": exp_id, "run": run, "param_set": param_set,
               "ts_start_utc": ts0, "ts_end_utc": ts1, "duration_s": duration_s,
               "git_sha": meta["git_sha"], "status": status,
               "fail_reason": fail_reason, **metrics}
        rows.append(row)

        # run.csv de la repetición (todas las columnas en orden)
        cols = STD_COLS + [f for f in (metrics_fields or []) if f not in STD_COLS]
        with open(run_dir / "run.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerow(row)

        # artefactos crudos (logs, json, pcap) a raw/<ID>/run-NN/
        for art in artifacts:
            art = Path(art)
            if art.exists():
                dst = run_dir / art.name
                dst.write_bytes(art.read_bytes()) if art.is_file() else None

        print(f"[{exp_id}] run {run}/{n}: {status}"
              + (f" — {fail_reason}" if fail_reason else ""), flush=True)
        if run < n and cooldown_s > 0:
            time.sleep(cooldown_s)

    # CSV agregado: 1 fila por repetición
    cols = STD_COLS + [f for f in (metrics_fields or []) if f not in STD_COLS]
    with open(RESULTS_DIR / f"{exp_id}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    # summary: media, std, min, max, IC95% por métrica numérica (solo OK)
    ok_rows = [r for r in rows if r["status"] == "OK"]
    summary = {"exp_id": exp_id, "n_total": len(rows), "n_ok": len(ok_rows),
               "git_sha": meta["git_sha"]}
    if metrics_fields and ok_rows:
        for f in metrics_fields:
            vals = [v for r in ok_rows if (v := _numeric([f], r).get(f)) is not None]
            if len(vals) >= 2:
                mean = statistics.mean(vals)
                summary[f] = json.dumps({  # una celda JSON por métrica
                    "mean": round(mean, 6),
                    "std": round(statistics.stdev(vals), 6),
                    "min": round(min(vals), 6),
                    "max": round(max(vals), 6),
                    "ci95": round(_t95(vals), 6) if _t95(vals) is not None else None,
                }, ensure_ascii=False)
    with open(RESULTS_DIR / f"{exp_id}_summary.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summary.keys()))
        w.writeheader()
        w.writerow(summary)

    n_ok = summary["n_ok"]
    print(f"[{exp_id}] terminado: {n_ok}/{len(rows)} OK → "
          f"results/{exp_id}.csv + {exp_id}_summary.csv", flush=True)
    return rows


def load_results(exp_id: str) -> list[dict]:
    """Lee el CSV agregado (para notebooks y verify)."""
    path = RESULTS_DIR / f"{exp_id}.csv"
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))
