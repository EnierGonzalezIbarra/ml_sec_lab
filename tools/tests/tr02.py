"""TR-02: delState — la conexión real muere (10 repeticiones).

Ver experiments/protocols/TR-02.md. Requiere lab-t2 + API key.
"""
import json
import subprocess
import time
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "opnsense"))

from client import OPNsenseClient  # noqa: E402
from tools.tests.tr01 import _web_file, _target_state, KALI_IP  # noqa: E402

METRICS_FIELDS = ["connection_killed", "curl_exit", "bytes_received",
                  "kill_latency_ms"]

PARAMS = {"cooldown_s": 3.0}

WEB_IP = "172.16.10.7"
CLI = OPNsenseClient()


def run(run_idx: int, ctx: dict) -> tuple[dict, list[Path]]:
    _web_file()
    log = ctx["_run_dir"] / "curl_output.txt"
    proc = subprocess.Popen(
        ["docker", "exec", "clab-topologies-kali", "curl", "-sS", "-o", "/dev/null",
         "-m", "25", "--limit-rate", "60M",
         f"http://{WEB_IP}/500mb.bin", "-w", "%{size_download}"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(3)

    tgt = _target_state()
    if tgt is None:
        proc.kill()
        raise RuntimeError("estado objetivo no encontrado")
    sid, cid = tgt["id"].split("/", 1)
    t0 = time.time()
    res = CLI.del_state(sid, cid)
    latency = round((time.time() - t0) * 1000, 1)

    try:
        out, err = proc.communicate(timeout=20)
        exit_code = proc.returncode
    except subprocess.TimeoutExpired:
        proc.kill()
        out, err = proc.communicate()
        exit_code = -1
    size = out.strip() or "0"

    connection_killed = (exit_code != 0
                         and ("closed" in err.lower() or "reset" in err.lower()
                              or "transfer" in err.lower()))
    art = ctx["_run_dir"] / "curl_output.txt"
    art.write_text(f"exit={exit_code}\nstderr={err}\nsize_download={size}\n"
                   f"del_result={res.get('result')}\n")
    return {
        "connection_killed": connection_killed,
        "curl_exit": exit_code,
        "bytes_received": int(size) if size.isdigit() else -1,
        "kill_latency_ms": latency,
    }, [art]


def status_fn(m: dict) -> tuple[str, str]:
    if not m["connection_killed"]:
        return "FAIL", f"la conexión sobrevivió (exit {m['curl_exit']})"
    return "OK", ""
