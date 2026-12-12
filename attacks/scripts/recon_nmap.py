#!/usr/bin/env python3
"""attacks/scripts/recon_nmap.py — TA-01 Reconocimiento (nmap).

Ejecuta escaneos nmap contra un destino dentro del lab y escribe entrada
de ground truth (contrato C1) al mismo tiempo que ataca.
Uso: python recon_nmap.py <dst> <variant> <exp_id> <run>
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
GT_DIR = REPO / "attacks" / "groundtruth"


def run(dst: str, variant: str, exp_id: str, run: int) -> dict:
    """Ejecuta nmap y registra ground truth. Devuelve dict de métricas."""
    variants = {
        "tcp_connect": ["nmap", "-sT", "-p-", "--open", dst],
        "syn_scan": ["nmap", "-sS", "-p-", "--open", dst],
        "udp_scan": ["nmap", "-sU", "--top-ports", "100", dst],
    }
    cmd = variants[variant]
    attack_run_id = str(uuid.uuid4())[:8]
    ts0 = datetime.now(timezone.utc).isoformat(timespec="seconds")
    t0 = time.monotonic()
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        ok = out.returncode == 0
        fail_reason = "" if ok else f"nmap exit {out.returncode}"
    except Exception as e:
        ok = False
        fail_reason = f"{type(e).__name__}: {e}"
    dur = round(time.monotonic() - t0, 4)
    ts1 = datetime.now(timezone.utc).isoformat(timespec="seconds")

    # Ground truth (contrato C1)
    gt_row = {
        "run": run,
        "attack_run_id": attack_run_id,
        "category": "Reconnaissance",
        "attack_name": variant,
        "tool": "nmap",
        "ts_start_utc": ts0,
        "ts_end_utc": ts1,
        "src_ip": "198.51.100.10",  # kali en lab
        "dst_ip": dst,
        "dst_port": "",
        "service": "recon",
        "params_hash": "",
        "expected_detectable": "yes",
        "notes": fail_reason,
    }
    _write_gt(exp_id, run, gt_row)

    return {
        "variant": variant,
        "ok": ok,
        "duration_s": dur,
        "fail_reason": fail_reason,
        "attack_run_id": attack_run_id,
    }


def _write_gt(exp_id: str, run: int, row: dict) -> None:
    d = GT_DIR / exp_id
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"run-{run:02d}.csv"
    import csv
    fields = ["run", "attack_run_id", "category", "attack_name", "tool",
              "ts_start_utc", "ts_end_utc", "src_ip", "dst_ip", "dst_port",
              "service", "params_hash", "expected_detectable", "notes"]
    write_header = not path.exists()
    with open(path, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        if write_header:
            w.writeheader()
        w.writerow(row)


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="TA-01 reconocimiento nmap")
    ap.add_argument("dst")
    ap.add_argument("variant", choices=["tcp_connect", "syn_scan", "udp_scan"])
    ap.add_argument("exp_id")
    ap.add_argument("run", type=int)
    args = ap.parse_args(argv)
    res = run(args.dst, args.variant, args.exp_id, args.run)
    print(res)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

