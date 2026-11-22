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
import json
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from tools.clab import clab_container  # noqa: E402

import os
TOPOLOGY = REPO / "topologies" / os.environ.get("LAB_TOPO", "lab-t1.yml")

# Nodos enrutadores (fw sustituirá a fwstub cuando entre OPNsense, AG1-T2)
ROUTER_NODES = ["cgnat", "fwstub", "fw", "isp"]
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
# Para el isp (frr): prefijo → router(es) candidatos del next-hop
# (fw sustituye a fwstub en lab-t2; se elige el primero que exista).
ISP_ROUTES = {
    "198.51.100.0/24": ["cgnat"],            # ext → cgnat (enlace core)
    "172.16.10.0/24": ["fw", "fwstub"],      # dmz → firewall (enlace wan)
    "10.10.0.0/24": ["fw", "fwstub"],        # lan → firewall (enlace wan)
}


def sh(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    print("+", " ".join(cmd), flush=True)
    return subprocess.run(cmd, check=check)


def _planned_ips(node: str) -> list[str]:
    """IPs de laboratorio que netlab planificó para un nodo (host_vars).

    Imprescindible para fw (VM): sus IPs viven en FreeBSD, no en el
    contenedor, y por tanto no aparecen en `ip addr` del lado docker.
    """
    tj_path = REPO / "host_vars" / node / "topology.json"
    if not tj_path.exists():
        return []
    tj = json.loads(tj_path.read_text())
    return [i["ipv4"].split("/")[0] for i in tj.get("interfaces", [])
            if i.get("ipv4")]


def _all_ips(node: str, container: str | None = None) -> list[str]:
    """IPs vivas (docker) ∪ planificadas (host_vars) de un nodo."""
    ips: list[str] = []
    container = container or clab_container(node)
    if container:
        out = subprocess.run(
            ["docker", "exec", container, "ip", "-4", "addr", "show"],
            capture_output=True, text=True, timeout=15)
        if out.returncode == 0:
            ips += re.findall(r"inet (\d+\.\d+\.\d+\.\d+)/", out.stdout)
    ips += _planned_ips(node)
    return [ip for ip in ips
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
        for rip in _all_ips(r, r_container):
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
    # make up es un redeploy completo: baja el lab previo si existe y limpia
    # el lock huérfano (netlab down no acepta topología como argumento)
    if (REPO / "netlab.lock").exists():
        sh(["sudo", "-n", str(netlab), "down"], check=False)
        sh(["sudo", "-n", "rm", "-f", str(REPO / "netlab.lock")], check=False)
    sh(["sudo", "-n", str(netlab), "up", str(TOPOLOGY.relative_to(REPO))])

    for node in ROUTER_NODES:
        container = clab_container(node)
        if container:
            sh(["sudo", "-n", "docker", "exec", container,
                "sysctl", "-w", "net.ipv4.ip_forward=1"], check=False)

    for node, prefixes in HOST_ROUTES.items():
        container = clab_container(node)
        if not container:
            print(f"AVISO: contenedor de {node} no encontrado")
            continue
        ips = _all_ips(node, container)
        nh = _router_for(container, ips)
        if not nh:
            print(f"AVISO: {node} sin router vecino en su /28")
            continue
        for prefix in prefixes:
            sh(["sudo", "-n", "docker", "exec", container,
                "ip", "route", "replace", prefix, "via", nh])

    isp_container = clab_container("isp")
    if isp_container:
        isp_ips = _all_ips("isp", isp_container)
        vty_routes = []
        for prefix, candidates in ISP_ROUTES.items():
            r_container = next((clab_container(r) for r in candidates
                                if clab_container(r)), None)
            if not r_container:
                continue
            # next-hop del router en la subred compartida con el isp
            for rip in _all_ips(next((r for r in candidates if clab_container(r)), ""), r_container):
                if any(_net28(rip) == _net28(iip) for iip in isp_ips):
                    vty_routes.append(f"ip route {prefix} {rip}")
                    break
        if vty_routes:
            _vtysh(isp_container, vty_routes)

    # OPNsense (nodo fw): esperar healthcheck y bootstrap idempotente (AG-2-T1)
    fw_container = clab_container("fw")
    if fw_container:
        deadline = time.time() + 600
        while time.time() < deadline:
            h = subprocess.run(
                ["docker", "inspect", "-f", "{{.State.Health.Status}}", fw_container],
                capture_output=True, text=True).stdout.strip()
            if h == "healthy":
                break
            print(f"  esperando healthcheck de fw ({h})…", flush=True)
            time.sleep(15)
        # captura del config de la VM fresca (baseline reproducible, ADR-0004)
        stock = subprocess.run(
            ["sudo", "-n", "docker", "exec", fw_container, "cat", "/conf/config.xml"],
            capture_output=True, text=True)
        if stock.stdout.startswith("<?xml"):
            (REPO / "opnsense" / "config-stock-current.xml").write_text(stock.stdout)
            print("  baseline capturado: opnsense/config-stock-current.xml")
        # bootstrap v2 idempotente (ADR-0004) + Suricata directo (enmienda)
        sh([sys.executable, str(REPO / "opnsense" / "bootstrap.py")])
        sh([sys.executable, str(REPO / "opnsense" / "configure_suricata.py")])
        # alias de respuesta graduada por API (formato garantizado por el
        # modelo; el bootstrap solo añade la regla block que lo referencia)
        sh([sys.executable, "-c",
            "import sys; sys.path.insert(0, %s); "
            "from opnsense.client import OPNsenseClient; "
            "from opnsense.bootstrap import ssh_connect, run as vm_run; "
            "OPNsenseClient().alias_create('ml_block_web'); "
            "c = ssh_connect(); vm_run(c, 'configctl filter reload'); c.close()"
            % json.dumps(str(REPO))])
    sh([sys.executable, str(REPO / "tools" / "status.py")])
    return 0


if __name__ == "__main__":
    sys.exit(main())
