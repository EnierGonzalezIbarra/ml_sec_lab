"""TI-06: reproducibilidad de la configuración de OPNsense (10 repeticiones).

Ver experiments/protocols/TI-06.md. Requiere el lab-t2 desplegado y el
baseline `opnsense/config-stock-current.xml` (lo genera `make up`).
"""
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]  # tools/tests/ → lab/
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "opnsense"))

import paramiko  # noqa: E402
from bootstrap import edit_config, ssh_connect, run as vm_run, neighbor_ip  # type: ignore  # noqa: E402

METRICS_FIELDS = ["state_pass", "state_total", "idempotent", "config_md5",
                  "boot_wait_s"]
BASELINE = REPO / "opnsense" / "config-stock-current.xml"
CONFIG_PATH = "/conf/config.xml"


def _ssh():
    return ssh_connect(retries=40)


def _sftp_read(c, path) -> str:
    sftp = c.open_sftp()
    with sftp.open(path) as f:
        data = f.read().decode()
    sftp.close()
    return data


def _sftp_write(c, path, text) -> None:
    sftp = c.open_sftp()
    with sftp.open(path, "w") as f:
        f.write(text)
    sftp.close()


def warmup() -> None:
    if not BASELINE.exists():
        raise RuntimeError("sin baseline: ejecuta LAB_TOPO=lab-t2.yml make up primero")
    c = _ssh()
    c.close()


def run(run_idx: int, ctx: dict) -> tuple[dict, list[Path]]:
    t0 = time.monotonic()
    c = _ssh()

    # 1. baseline conocido como punto de partida
    baseline = BASELINE.read_text()
    _sftp_write(c, CONFIG_PATH, baseline)

    # 2. edit → validar → subir → reboot limpio
    isp_wan = neighbor_ip("vtnet1", "isp")
    xml2 = edit_config(baseline, isp_wan)
    import xml.etree.ElementTree as ET
    ET.fromstring(xml2)  # no subir XML inválido (ADR-0004)
    _sftp_write(c, CONFIG_PATH, xml2)
    vm_run(c, "shutdown -r now")
    c.close()

    # 3. boot + verificación semántica completa
    time.sleep(90)
    c = _ssh()
    from bootstrap import verify_state  # type: ignore
    state = verify_state(c)

    # 4. idempotencia: edit_config sobre el resultado no debe cambiar nada
    post = _sftp_read(c, CONFIG_PATH)
    idempotent = edit_config(post, isp_wan) == post
    md5 = hashlib.md5(post.encode()).hexdigest()
    c.close()

    state_path = ctx["_run_dir"] / "state.json"
    state_path.write_text(json.dumps(state, indent=2))
    (ctx["_run_dir"] / "config-postboot.xml").write_text(post)

    return {
        "state_pass": sum(1 for v in state.values() if v),
        "state_total": len(state),
        "idempotent": idempotent,
        "config_md5": md5,
        "boot_wait_s": round(time.monotonic() - t0, 1),
    }, [state_path, ctx["_run_dir"] / "config-postboot.xml"]


def status_fn(m: dict) -> tuple[str, str]:
    if m["state_pass"] != m["state_total"]:
        return "FAIL", f"estado {m['state_pass']}/{m['state_total']}"
    if not m["idempotent"]:
        return "FAIL", "edit_config no idempotente"
    return "OK", ""
