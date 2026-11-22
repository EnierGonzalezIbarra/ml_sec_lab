"""TR-02b: delState + bloqueo breve por alias (combinación de la política).

Ver experiments/protocols/TR-02b.md. Hallazgo de TR-02: delState solo no
mata flujos sostenidos (la regla pass recrea el estado). Esta combinación
es la que la política graduada debe aplicar.
"""
import json
import subprocess
import time
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "opnsense"))

from client import OPNsenseClient  # noqa: E402
from tools.tests.tr01 import _web_file, _target_state  # noqa: E402
from bootstrap import ssh_connect, run as vm_run  # type: ignore  # noqa: E402

METRICS_FIELDS = ["connection_killed", "curl_exit", "unblock_ok",
                  "kill_latency_ms"]

PARAMS = {"cooldown_s": 3.0}

WEB_IP = "172.16.10.7"
KALI_IP = "198.51.100.3"
CLI = OPNsenseClient()


def run(run_idx: int, ctx: dict) -> tuple[dict, list[Path]]:
    _web_file()
    log = ctx["_run_dir"] / "curl_output.txt"
    proc = subprocess.Popen(
        ["docker", "exec", "clab-topologies-kali", "curl", "-sS", "-o", "/dev/null",
         "-m", "25", "--limit-rate", "20M",
         f"http://{WEB_IP}/500mb.bin", "-w", "%{size_download}"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(3)

    tgt = _target_state()
    if tgt is None:
        proc.kill()
        raise RuntimeError("estado objetivo no encontrado")
    # ORDEN crítico (hallazgo): alias primero y ESPERAR a que la tabla de pf
    # contenga la IP; si delState va primero, el siguiente paquete recrea el
    # estado vía la regla pass antes de que la tabla se propague (1/10 en la
    # primera versión). Después delState → el siguiente paquete muere.
    CLI.alias_add("ml_block_web", [KALI_IP])
    # los probes pfctl van por SSH: docker exec ejecuta en el contenedor
    # Debian de vrnetlab, NO en el guest FreeBSD (pfctl solo existe ahí)
    vm = ssh_connect()
    table_has_ip = False
    for _ in range(20):
        out = vm_run(vm, "pfctl -t ml_block_web -T show")
        if KALI_IP in out:
            table_has_ip = True
            break
        time.sleep(0.5)
    if not table_has_ip:
        proc.kill()
        CLI.alias_delete("ml_block_web", [KALI_IP])
        raise RuntimeError("la tabla pf no propagó la IP")
    sid, cid = tgt["id"].split("/", 1)
    t0 = time.time()
    CLI.del_state(sid, cid)
    latency = round((time.time() - t0) * 1000, 1)

    try:
        out, err = proc.communicate(timeout=20)
        exit_code = proc.returncode
    except subprocess.TimeoutExpired:
        proc.kill()
        out, err = proc.communicate()
        exit_code = -1

    # desbloqueo y verificación de que el tráfico vuelve
    CLI.alias_delete("ml_block_web", [KALI_IP])
    for _ in range(20):
        out = vm_run(vm, "pfctl -t ml_block_web -T show")
        if KALI_IP not in out:
            break
        time.sleep(0.5)
    time.sleep(2)
    vm.close()
    check = subprocess.run(
        ["docker", "exec", "clab-topologies-kali", "curl", "-sS", "-o", "/dev/null",
         "-w", "%{http_code}", "-m", "8", f"http://{WEB_IP}/"],
        capture_output=True, text=True, timeout=30)
    unblock_ok = check.stdout.strip() == "200"

    # muerte real: reset/transfer closed (no timeout 28 ni exit 0).
    # La tasa es 20M para que la operación de matar (~11 s) llegue a mitad de
    # descarga (~25 s); con 60M terminaba antes (exit 0).
    connection_killed = (
        exit_code in (18, 35, 52, 56)
        or "connection reset" in err.lower()
        or "transfer closed with non-zero bytes" in err.lower())
    art = ctx["_run_dir"] / "curl_output.txt"
    art.write_text(f"exit={exit_code}\nstderr={err}\nsize_download={out.strip()}\n"
                   f"unblock={check.stdout.strip()}\n")
    return {
        "connection_killed": connection_killed,
        "curl_exit": exit_code,
        "unblock_ok": unblock_ok,
        "kill_latency_ms": latency,
    }, [art]


def status_fn(m: dict) -> tuple[str, str]:
    if not m["connection_killed"]:
        return "FAIL", f"la conexión sobrevivió (exit {m['curl_exit']})"
    if not m["unblock_ok"]:
        return "FAIL", "el desbloqueo no restauró el tráfico"
    return "OK", ""
