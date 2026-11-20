"""TI-01: matriz de conectividad del esqueleto de red (10 pares × 10 reps).

Ver experiments/protocols/TI-01.md. Requiere el lab desplegado
(topologies/lab-t1.yml con make up, que instala iproute2/ping en los nodos
debian y activa el reenvío en cgnat y fwstub).

clab usa puentes del host: las IPs de laboratorio se leen con
`docker exec <c> ip -j -4 addr` excluyendo gestión (192.168.121.0/24).
"""
import json
import subprocess
from pathlib import Path

from tools.clab import clab_container

METRICS_FIELDS = ["pairs_ok", "pairs_total", "min_rtt_ms", "max_rtt_ms"]

PAIRS = [
    ("kali", "cgnat"), ("kali", "usr_ext"), ("kali", "web"),
    ("usr_ext", "cli1"), ("web", "dns"), ("cli1", "cli2"),
    ("cli1", "db"), ("sensor", "web"), ("isp", "kali"), ("web", "kali"),
]

MGMT = "192.168.121."
_cache: dict[str, tuple[str, list[str]]] = {}


def _all_ips(container: str) -> list[str]:
    # Formato texto (no -j): busybox de alpine no soporta JSON en `ip`
    out = subprocess.run(
        ["docker", "exec", container, "ip", "-4", "addr", "show"],
        capture_output=True, text=True, timeout=15)
    if out.returncode != 0:
        return []
    import re
    return [ip for ip in re.findall(r"inet (\d+\.\d+\.\d+\.\d+)/", out.stdout)
            if not ip.startswith("127.") and not ip.startswith(MGMT)]


def _resolve(node: str) -> tuple[str, list[str]]:
    """(contenedor, [ips de lab]) para un nodo; cachea entre repeticiones."""
    if node not in _cache:
        name = clab_container(node)
        if not name:
            raise RuntimeError(f"contenedor de {node} no encontrado")
        _cache[node] = (name, _all_ips(name))
    return _cache[node]


def _same_subnet(a: str, b: str) -> bool:
    """Misma /28 (las pools de la topología asignan /28 por enlace)."""
    def key(ip: str) -> tuple[int, int, int, int]:
        o = [int(x) for x in ip.split(".")]
        base = o[0] * 256**3 + o[1] * 256**2 + o[2] * 256 + o[3]
        return (base // 16, base % 16)
    return key(a)[0] == key(b)[0]


def _target(dst_ips: list[str], src_ips: list[str]) -> str:
    """IP del destino en la subred compartida con el origen; si no comparten
    enlace (multi-hop), la primera IP de laboratorio del destino."""
    for dip in dst_ips:
        if any(_same_subnet(dip, sip) for sip in src_ips):
            return dip
    return dst_ips[0]


def warmup() -> None:
    for n in {s for p in PAIRS for s in p}:
        name, ips = _resolve(n)
        if not ips:
            raise RuntimeError(f"{n} ({name}) sin IP de laboratorio — ¿lab_up.py ejecutado?")


def _ping(src_container: str, dst_ip: str) -> tuple[bool, float]:
    out = subprocess.run(
        ["docker", "exec", src_container, "ping", "-c", "2", "-W", "2", dst_ip],
        capture_output=True, text=True, timeout=30)
    ok = out.returncode == 0
    import re
    rtts = [float(x) for x in re.findall(r"time=([\d.]+) ms", out.stdout)]
    return ok, (min(rtts) if rtts else -1.0)


def run(run_idx: int, ctx: dict) -> tuple[dict, list[Path]]:
    import re
    results, rtts = [], []
    for src, dst in PAIRS:
        s_name, s_ips = _resolve(src)
        d_name, d_ips = _resolve(dst)
        d_ip = _target(d_ips, s_ips)
        ok, rtt = _ping(s_name, d_ip)
        if ok:
            rtts.append(rtt)
        results.append({"src": src, "dst": dst, "dst_ip": d_ip, "ok": ok, "rtt_ms": rtt})

    matrix_path = ctx["_run_dir"] / "matrix.json"
    matrix_path.write_text(json.dumps(results, indent=2))

    return {
        "pairs_ok": sum(1 for r in results if r["ok"]),
        "pairs_total": len(PAIRS),
        "min_rtt_ms": round(min(rtts), 3) if rtts else -1,
        "max_rtt_ms": round(max(rtts), 3) if rtts else -1,
    }, [matrix_path]


def status_fn(m: dict) -> tuple[str, str]:
    if m["pairs_ok"] != m["pairs_total"]:
        return "FAIL", f"{m['pairs_ok']}/{m['pairs_total']} pares"
    return "OK", ""
