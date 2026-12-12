#!/usr/bin/env python3
"""attacks/scripts/fuzz_http.py — TA-05 Fuzzers (carga personalizada).

Ejecuta fuzzing HTTP con cargas personalizadas (sin firma conocida) y
registra ground truth (contrato C1).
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
    variants = {
        "http_fuzz_custom": ["curl", "-s", "-o", "/dev/null", "-w",
                             "%{http_code}", f"{dst}/FUZZ"],
        "https_fuzz_custom": ["curl", "-s", "-k", "-o", "/dev/null", "-w",
                              "%{http_code}", f"https://{dst}/FUZZ"],
    }
    cmd = variants[variant]
    attack_run_id = str(uuid.uuid4())[:8]
    ts0 = datetime.now(timezone.utc).isoformat(timespec="seconds")
    t0 = time.monotonic()
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        ok = out.returncode == 0
        fail_reason = "" if ok else f"curl exit {out.returncode}"
    except Exception as e:
        ok = False
        fail_reason = f"{type(e).__name__}: {e}"
    dur = round(time.monotonic() - t0, 4)
    ts1 = datetime.now(timezone.utc).isoformat(timespec="seconds")

    expected = "yes" if variant == "http_fuzz_custom" else "partial"

    gt_row = {
        "run": run,
        "attack_run_id": attack_run_id,
        "category": "Fuzzers",
        "attack_name": variant,
        "tool": "curl/ffuf",
        "ts_start_utc": ts0,
        "ts_end_utc": ts1,
        "src_ip": "198.51.100.10",
        "dst_ip": dst,
        "dst_port": "443" if variant.startswith("https") else "80",
        "service": "http",
        "params_hash": "",
        "expected_detectable": expected,
        "notes": fail_reason,
    }
    _write_gt(exp_id, run, gt_row)

    return {
        "variant": variant,
        "ok": ok,
        "duration_s": dur,
        "fail_reason": fail_reason,
        "expected_detectable": expected,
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
    ap = argparse.ArgumentParser(description="TA-05 fuzzers HTTP")
    ap.add_argument("dst")
    ap.add_argument("variant", choices=["http_fuzz_custom", "https_fuzz_custom"])
    ap.add_argument("exp_id")
    ap.add_argument("run", type=int)
    args = ap.parse_args(argv)
    res = run(args.dst, args.variant, args.exp_id, args.run)
    print(res)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

