"""TI-04: validación del IDS/IPS canaria (10 repeticiones por fase).

Ver experiments/protocols/TI-04.md. param_set controla la fase:
  - "ids": Suricata en PCAP (IDS) sobre vtnet1 — la canaria debe INSPECCIONAR
    (alerta en eve.json) y la petición debe llegar al destino (404).
  - "ips" y "stability": pendientes de AG-6 (requieren modo divert + policy
    drop; se añaden cuando el bootstrap los soporte).
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

from tools.clab import clab_container

METRICS_FIELDS = ["mode", "inspected", "dropped", "delivered_to_target",
                  "alerts_found", "fail_reason"]

import os
PHASE = os.environ.get("TI04_PHASE", "ids")
PARAMS = {"param_set": PHASE, "cooldown_s": 5.0}

MGMT = "192.168.121."


def _lab_ip(node: str) -> str:
    c = clab_container(node)
    if not c:
        raise RuntimeError(f"contenedor de {node} no encontrado")
    out = subprocess.run(["docker", "exec", c, "ip", "-4", "addr", "show"],
                         capture_output=True, text=True, timeout=15)
    ips = [ip for ip in re.findall(r"inet (\d+\.\d+\.\d+\.\d+)/", out.stdout)
           if not ip.startswith("127.") and not ip.startswith(MGMT)]
    if not ips:
        raise RuntimeError(f"{node} sin IP de lab")
    return ips[0]


def _ssh():
    sys_path = str(Path(__file__).resolve().parents[2] / "opnsense")
    if sys_path not in sys.path:
        sys.path.insert(0, sys_path)
    from bootstrap import ssh_connect  # type: ignore
    return ssh_connect(retries=20)


def _alerts_since(c, marker_iso: str) -> int:
    """Alertas CANARY con timestamp >= marker (script en la VM; los
    comandos multi-línea por SSH se rompen, por eso va como fichero)."""
    _, o, e = c.exec_command("python3 /tmp/count_alerts.py " + marker_iso,
                             timeout=60)
    return int((o.read().decode() or "0").strip() or 0)


def _utcnow_iso() -> str:
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "+0000")


def warmup() -> None:
    c = _ssh()
    sftp = c.open_sftp()
    sftp.put("/tmp/count_alerts.py", "/tmp/count_alerts.py")
    sftp.close()
    out = c.exec_command("sh -c " + json.dumps("service suricata status"),
                         timeout=30)[1].read().decode()
    c.close()
    if "running" not in out:
        raise RuntimeError("suricata no está corriendo — ejecuta "
                           "opnsense/configure_suricata.py primero")


def run(run_idx: int, ctx: dict) -> tuple[dict, list[Path]]:
    import datetime
    marker = _utcnow_iso()
    web_ip = _lab_ip("web")
    kali = clab_container("kali")

    # petición canaria desde kali (a través de OPNsense WAN)
    out = subprocess.run(
        ["docker", "exec", kali, "curl", "-sS", "-o", "/dev/null",
         "-w", "%{http_code}", "-m", "8", f"http://{web_ip}/CANARY-TI04"],
        capture_output=True, text=True, timeout=30)
    http_status = out.stdout.strip() or "000"
    delivered = http_status == "404"  # nginx responde: el paquete LLEGÓ

    # la alerta puede tardar en escribirse en eve.json
    c = _ssh()
    inspected = 0
    for _ in range(6):
        time.sleep(2)
        inspected = _alerts_since(c, marker)
        if inspected:
            break
    c.close()

    art = ctx["_run_dir"] / "canary.json"
    art.write_text(json.dumps({"marker": marker, "http_status": http_status,
                               "alerts": inspected}, indent=2))
    mode = str(ctx.get("param_set", "ids"))
    dropped = not delivered
    return {
        "mode": mode,
        "inspected": inspected > 0,
        "dropped": dropped,
        "delivered_to_target": delivered,
        "alerts_found": inspected,
        "fail_reason": "",
    }, [art]


def status_fn(m: dict) -> tuple[str, str]:
    if m["mode"] == "ips":
        if m["delivered_to_target"]:
            return "FAIL", "divert NO descartó la canaria (paquete entregado)"
        if not m["inspected"]:
            return "FAIL", "drop sin registro en eve.json"
        return "OK", ""
    if not m["inspected"]:
        return "FAIL", "canaria sin alerta en eve.json"
    if not m["delivered_to_target"]:
        return "FAIL", "la petición no llegó al destino (inesperado en IDS)"
    return "OK", ""
