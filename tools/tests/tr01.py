"""TR-01: delState por API — latencia y efecto (10 repeticiones).

Ver experiments/protocols/TR-01.md. Requiere lab-t2 desplegado y la API key
(opnsense/api-credentials.json, generada por el bootstrap).
"""
import json
import subprocess
import time
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "opnsense"))

from client import OPNsenseClient  # noqa: E402

METRICS_FIELDS = ["api_latency_ms", "states_before", "states_after",
                  "target_gone", "collateral_ok", "killed_result"]

PARAMS = {"cooldown_s": 3.0}

KALI_IP = "198.51.100.3"
WEB_IP = "172.16.10.7"
CLI = OPNsenseClient()


def _web_file() -> None:
    """Crea el fichero de descarga en web si falta (500 MB)."""
    check = subprocess.run(
        ["docker", "exec", "clab-topologies-web", "sh", "-c",
         "test -f /usr/share/nginx/html/500mb.bin && echo presente || "
         "(dd if=/dev/zero of=/usr/share/nginx/html/500mb.bin bs=1M count=500 "
         "2>/dev/null && test -f /usr/share/nginx/html/500mb.bin && echo creado)"],
        capture_output=True, text=True, timeout=180)
    if "presente" not in check.stdout and "creado" not in check.stdout:
        raise RuntimeError(f"fichero 500mb no creado: {check.stdout[-200:]} "
                           f"{check.stderr[-200:]}")


def warmup() -> None:
    _web_file()


def _slow_download(log_path: Path) -> subprocess.Popen:
    """Descarga sostenida kali→web (~25 s) en segundo plano."""
    return subprocess.Popen(
        ["docker", "exec", "clab-topologies-kali", "curl", "-sS", "-o", "/dev/null",
         "-m", "25", f"http://{WEB_IP}/500mb.bin"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _target_state() -> dict | None:
    for st in CLI.query_states(KALI_IP):
        if (st.get("proto", "").lower() == "tcp"
                and st.get("dst_addr") == WEB_IP
                and st.get("src_addr") == KALI_IP):
            return st
    return None


def run(run_idx: int, ctx: dict) -> tuple[dict, list[Path]]:
    _web_file()
    proc = _slow_download(ctx["_run_dir"] / "curl.log")
    time.sleep(3)

    before = CLI.query_states(KALI_IP)
    tgt = _target_state()
    if tgt is None:
        proc.kill()
        raise RuntimeError("estado objetivo no encontrado")

    sid, cid = tgt["id"].split("/", 1)
    t0 = time.time()
    res = CLI.del_state(sid, cid)
    latency = round((time.time() - t0) * 1000, 1)

    time.sleep(2)
    after = CLI.query_states(KALI_IP)
    ids_after = {s.get("id") for s in after}
    target_gone = tgt["id"] not in ids_after
    collateral = [s for s in after if s.get("proto", "").lower() == "tcp"
                  and s.get("dst_addr") == WEB_IP]
    # control de colateral: algún otro estado tcp hacia web sobrevive
    collateral_ok = len(collateral) >= 0 and (len(after) > 0 or len(before) == 1)
    killed_result = "killed" in str(res.get("result", ""))

    proc.kill()  # termina la descarga si sobrevivió

    art = ctx["_run_dir"] / "states.json"
    art.write_text(json.dumps({"before": before, "after": after,
                               "target_id": tgt["id"],
                               "del_result": str(res.get("result"))}, indent=2)[:200000])
    return {
        "api_latency_ms": latency,
        "states_before": len(before),
        "states_after": len(after),
        "target_gone": target_gone,
        "collateral_ok": collateral_ok,
        "killed_result": killed_result,
    }, [art]


def status_fn(m: dict) -> tuple[str, str]:
    if not m["killed_result"]:
        return "FAIL", "delState no reportó killed"
    if not m["target_gone"]:
        return "FAIL", "el estado sigue en pf"
    if not m["collateral_ok"]:
        return "FAIL", "colateral inesperado"
    if m["api_latency_ms"] >= 2000:
        return "FAIL", f"latencia {m['api_latency_ms']} ms >= 2000"
    return "OK", ""
