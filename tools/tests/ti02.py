"""TI-02: reenvío end-to-end con OPNsense (fwd kali→web) — 10 repeticiones.

Ver experiments/protocols/TI-02.md. Requiere el lab con el nodo `fw`
(OPNsense vrnetlab) desplegado: make up + make test ID=TI-02.
"""
import json
import re
import subprocess
import time
from pathlib import Path

from tools.clab import clab_container

METRICS_FIELDS = ["ok", "http_status", "latency_ms"]

MGMT = "192.168.121."


def _lab_ips(node: str) -> list[str]:
    c = clab_container(node)
    if not c:
        raise RuntimeError(f"contenedor de {node} no encontrado")
    out = subprocess.run(["docker", "exec", c, "ip", "-4", "addr", "show"],
                         capture_output=True, text=True, timeout=15)
    return [ip for ip in re.findall(r"inet (\d+\.\d+\.\d+\.\d+)/", out.stdout)
            if not ip.startswith("127.") and not ip.startswith(MGMT)]


def _net28(ip: str) -> int:
    o = [int(x) for x in ip.split(".")]
    return (o[0] * 256**3 + o[1] * 256**2 + o[2] * 256 + o[3]) // 16


def warmup() -> None:
    kali_ip, web_ips = _lab_ips("kali"), _lab_ips("web")
    if not kali_ip or not web_ips:
        raise RuntimeError("kali o web sin IP de lab — ¿make up ejecutado?")
    # la IP objetivo de web es la de la DMZ (la subred no compartida con kali)
    dmz = [ip for ip in web_ips if not _net28(ip) == _net28(kali_ip[0])]
    if not dmz:
        raise RuntimeError(f"web sin IP en DMZ: {web_ips}")


def run(run_idx: int, ctx: dict) -> tuple[dict, list[Path]]:
    kali_ip, web_ips = _lab_ips("kali"), _lab_ips("web")
    dmz_ip = [ip for ip in web_ips if not _net28(ip) == _net28(kali_ip[0])][0]
    out = subprocess.run(
        ["docker", "exec", "clab-topologies-kali", "curl", "-sS", "-o", "/dev/null",
         "-w", "%{http_code} %{time_total}", "-m", "10", f"http://{dmz_ip}/"],
        capture_output=True, text=True, timeout=30)
    parts = (out.stdout.strip() or "000 0").split()
    status, t = int(parts[0]), float(parts[1])
    art = ctx["_run_dir"] / "curl_output.txt"
    art.write_text(f"dst={dmz_ip}\nstdout={out.stdout!r}\nstderr={out.stderr!r}\n")
    return {"ok": status == 200, "http_status": status,
            "latency_ms": round(t * 1000, 3)}, [art]


def status_fn(m: dict) -> tuple[str, str]:
    if not m["ok"]:
        return "FAIL", f"status {m['http_status']}"
    if m["latency_ms"] > 1000:
        return "FAIL", f"latencia {m['latency_ms']} ms > 1000"
    return "OK", ""
