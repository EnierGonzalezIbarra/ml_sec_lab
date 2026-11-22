"""TI-03: throughput WAN→DMZ a través de OPNsense (10 repeticiones).

Ver experiments/protocols/TI-03.md. Descarga HTTP de 500 MB desde kali a web
(camino kali→cgnat→isp→fw→web), con muestreo de CPU de OPNsense vía
kern.cp_time (delta antes/después de la transferencia).
"""
import json
import re
import subprocess
import threading
import time
from pathlib import Path

from tools.clab import clab_container

METRICS_FIELDS = ["mbps", "bytes", "time_s", "fw_cpu_busy_pct"]

FILE = "500mb.bin"
EXPECTED_BYTES = 524288000
MGMT = "192.168.121."


def _lab_ip(node: str) -> str:
    c = clab_container(node)
    out = subprocess.run(["docker", "exec", c, "ip", "-4", "addr", "show"],
                         capture_output=True, text=True, timeout=15)
    ips = [ip for ip in re.findall(r"inet (\d+\.\d+\.\d+\.\d+)/", out.stdout)
           if not ip.startswith("127.") and not ip.startswith(MGMT)]
    return ips[0]


def _vm_run(cmd: str, timeout: int = 30) -> str:
    import paramiko
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect("192.168.121.105", username="root", password="opnsense",
              timeout=15, banner_timeout=30, allow_agent=False, look_for_keys=False)
    _, out, err = c.exec_command("sh -c " + json.dumps(cmd), timeout=timeout)
    text = (out.read().decode() + err.read().decode()).strip()
    c.close()
    return text


def _cp_time() -> list[int]:
    out = _vm_run("sysctl -n kern.cp_time")
    return [int(x) for x in out.split()]


def _fw_cpu_pct(t0: list[int], t1: list[int]) -> float:
    d = [b - a for a, b in zip(t0, t1)]
    total = sum(d)
    if total <= 0:
        return -1.0
    busy = sum(d[:4])  # user, nice, sys, interrupt
    return round(busy / total * 100, 2)


def warmup() -> None:
    web = clab_container("web")
    out = subprocess.run(
        ["docker", "exec", web, "sh", "-c",
         f"ls /usr/share/nginx/html/{FILE} 2>/dev/null || "
         f"dd if=/dev/zero of=/usr/share/nginx/html/{FILE} bs=1M count=500"],
        capture_output=True, text=True, timeout=120)
    if f"/usr/share/nginx/html/{FILE}" not in out.stdout + out.stderr:
        raise RuntimeError("no se pudo crear el fichero de throughput en web")


def run(run_idx: int, ctx: dict) -> tuple[dict, list[Path]]:
    web_ip = _lab_ip("web")
    kali = clab_container("kali")

    cp0 = _cp_time()
    t_start = time.monotonic()
    out = subprocess.run(
        ["docker", "exec", kali, "curl", "-sS", "-o", "/dev/null",
         "-w", "%{speed_download} %{size_download} %{time_total}",
         "-m", "120", f"http://{web_ip}/{FILE}"],
        capture_output=True, text=True, timeout=180)
    elapsed = time.monotonic() - t_start
    cp1 = _cp_time()

    art = ctx["_run_dir"] / "curl_output.txt"
    art.write_text(f"stdout={out.stdout!r}\nstderr={out.stderr!r}\nrc={out.returncode}\n")
    parts = out.stdout.strip().split()
    speed_bps, nbytes = float(parts[0]), int(parts[1])
    return {
        "mbps": round(speed_bps * 8 / 1e6, 2),
        "bytes": nbytes,
        "time_s": round(float(parts[2]), 3),
        "fw_cpu_busy_pct": _fw_cpu_pct(cp0, cp1),
    }, [art]


def status_fn(m: dict) -> tuple[str, str]:
    if m["bytes"] != EXPECTED_BYTES:
        return "FAIL", f"descarga incompleta ({m['bytes']}/{EXPECTED_BYTES})"
    if m["mbps"] < 100:
        return "FAIL", f"throughput {m['mbps']} Mbps < 100"
    return "OK", ""
