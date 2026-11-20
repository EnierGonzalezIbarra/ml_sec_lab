#!/usr/bin/env python3
"""make up — despliegue oficial del lab (Fase 0: esqueleto con stubs).

Pasos:
 1. `netlab up` de la topología (clab por debajo; requiere sudo por clab).
 2. Reenvío IPv4 en los nodos enrutadores (cgnat, fwstub, isp).
 3. `iputils-ping` + `iproute2` en las imágenes debian mínimas.
 4. Rutas estáticas en los hosts de una sola interfaz de lab: los next-hops se
    DESCUBREN dinámicamente (el router que comparte /28 con el host); las
    rutas son idempotentes (`ip route replace`).
 5. Rutas estáticas del isp (frr) vía vtysh -c (sin -c cuelga el exec).
 6. `tools/status.py`.

Lecciones de diseño (detalle en docs/runbooks/AG1-T1.md):
 - kalilinux/rolling NO existe → kalilinux/kali-rolling.
 - TODO enlace necesita pool explícito.
 - clab usa puentes del host: IPs leídas con `ip -4 addr` dentro del nodo.
 - role: router no es válido para `linux` en netlab 26.11.
 - `netlab down` no acepta topología como argumento.
"""
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from tools.clab import clab_container  # noqa: E402

TOPOLOGY = REPO / "topologies" / "lab-t1.yml"

# Nodos enrutadores (fw sustituirá a fwstub cuando entre OPNsense, AG1-T2)
ROUTER_NODES = ["cgnat", "fwstub", "fw", "isp"]
# Nodos debian sin ping/ip de fábrica
PING_INSTALL = {
    "kali": "apt-get update -qq && apt-get install -y -qq iputils-ping iproute2",
    "sensor": "apt-get update -qq && apt-get install -y -qq iputils-ping iproute2",
    "db": "apt-get update -qq && apt-get install -y -qq iputils-ping iproute2",
}

# Prefijos que cada host de una sola interfaz necesita alcanzar; el next-hop
# se resuelve por subred compartida /28 en tiempo de ejecución.
# ext secundaria = la subred del otro enlace de cgnat (kali↔usr_ext).
HOST_ROUTES = {
    "kali": ["198.51.100.16/28", "172.16.10.0/24", "10.10.0.0/24",
             "203.0.113.0/24", "100.64.0.0/24"],
    "usr_ext": ["198.51.100.0/28", "172.16.10.0/24", "10.10.0.0/24",
                "203.0.113.0/24", "100.64.0.0/24"],
    "sensor": ["172.16.10.0/24", "10.10.0.0/24", "203.0.113.0/24",
               "198.51.100.0/24"],
    "web": ["198.51.100.0/24", "203.0.113.0/24", "100.64.0.0/24",
            "10.10.0.0/24"],
    "dns": ["198.51.100.0/24", "203.0.113.0/24", "100.64.0.0/24",
            "10.10.0.0/24"],
    "db": ["198.51.100.0/24", "203.0.113.0/24", "100.64.0.0/24",
           "10.10.0.0/24"],
    "cli1": ["198.51.100.0/24", "203.0.113.0/24", "100.64.0.0/24",
             "172.16.10.0/24"],
    "cli2": ["198.51.100.0/24", "203.0.113.0/24", "100.64.0.0/24",
             "172.16.10.0/24"],
}
# Para el isp (frr): prefijo → qué router es el next-hop semánticamente.
ISP_ROUTES = {
    "198.51.100.0/24": "cgnat",    # ext → cgnat (por el enlace core)
    "172.16.10.0/24": "fwstub",    # dmz → fwstub (por el enlace wan)
    "10.10.0.0/24": "fwstub",      # lan → fwstub (por el enlace wan)
}


def sh(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    print("+", " ".join(cmd), flush=True)
    return subprocess.run(cmd, check=check)


def _all_ips(container: str) -> list[str]:
    out = subprocess.run(
        ["docker", "exec", container, "ip", "-4", "addr", "show"],
        capture_output=True, text=True, timeout=15)
    if out.returncode != 0:
        return []
    return [ip for ip in re.findall(r"inet (\d+\.\d+\.\d+\.\d+)/", out.stdout)
            if not ip.startswith("127.") and not ip.startswith("192.168.121.")]


def _net28(ip: str) -> int:
    o = [int(x) for x in ip.split(".")]
    return (o[0] * 256**3 + o[1] * 256**2 + o[2] * 256 + o[3]) // 16


def _router_for(container: str, ips: list[str]) -> str | None:
    """IP del router que comparte /28 con alguna IP del host."""
    for r in ROUTER_NODES:
        r_container = clab_container(r)
        if not r_container or r_container == container:
            continue
        for rip in _all_ips(r_container):
            if any(_net28(rip) == _net28(hip) for hip in ips):
                return rip
    return None


def _vtysh(container: str, routes: list[str]) -> None:
    vty_args = []
    for cmd in ["configure terminal"] + routes + ["end", "write memory"]:
        vty_args += ["-c", cmd]
    sh(["sudo", "-n", "docker", "exec", container, "vtysh"] + vty_args, check=False)


def main() -> int:
    netlab = REPO / ".venv" / "bin" / "netlab"
    sh(["sudo", "-n", str(netlab), "up", str(TOPOLOGY.relative_to(REPO))])

    for node in ROUTER_NODES:
        container = clab_container(node)
        if container:
            sh(["sudo", "-n", "docker", "exec", container,
                "sysctl", "-w", "net.ipv4.ip_forward=1"], check=False)

    for node, install in PING_INSTALL.items():
        container = clab_container(node)
        if container:
            sh(["sudo", "-n", "docker", "exec", container,
                "sh", "-c", install], check=True)

    for node, prefixes in HOST_ROUTES.items():
        container = clab_container(node)
        if not container:
            print(f"AVISO: contenedor de {node} no encontrado")
            continue
        ips = _all_ips(container)
        nh = _router_for(container, ips)
        if not nh:
            print(f"AVISO: {node} sin router vecino en su /28")
            continue
        for prefix in prefixes:
            sh(["sudo", "-n", "docker", "exec", container,
                "ip", "route", "replace", prefix, "via", nh])

    isp_container = clab_container("isp")
    if isp_container:
        isp_ips = _all_ips(isp_container)
        vty_routes = []
        for prefix, router in ISP_ROUTES.items():
            r_container = clab_container(router)
            if not r_container:
                continue
            # next-hop del router en la subred compartida con el isp
            for rip in _all_ips(r_container):
                if any(_net28(rip) == _net28(iip) for iip in isp_ips):
                    vty_routes.append(f"ip route {prefix} {rip}")
                    break
        if vty_routes:
            _vtysh(isp_container, vty_routes)

    sh([sys.executable, str(REPO / "tools" / "status.py")])
    return 0


if __name__ == "__main__":
    sys.exit(main())
