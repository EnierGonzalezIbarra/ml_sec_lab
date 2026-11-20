#!/usr/bin/env python3
"""make up — despliegue oficial del lab (Fase 0: esqueleto con stubs).

Pasos:
 1. `netlab up` de la topología (clab por debajo; requiere sudo por clab).
 2. Reenvío IPv4 en los stubs (cgnat, fwstub).
 3. `tools/status.py`.
"""
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from tools.clab import clab_container  # noqa: E402

TOPOLOGY = REPO / "topologies" / "lab-t1.yml"
FORWARDING_NODES = ["cgnat", "fwstub", "isp"]  # fwstub → OPNsense la reemplaza (AG1-T2)
# nodos sin ping ni ip de fábrica: kali-rolling mínimo, python-slim y postgres (debian)
PING_INSTALL = {
    "kali": "apt-get update -qq && apt-get install -y -qq iputils-ping iproute2",
    "sensor": "apt-get update -qq && apt-get install -y -qq iputils-ping iproute2",
    "db": "apt-get update -qq && apt-get install -y -qq iputils-ping iproute2",
}

# Rutas estáticas explícitas para los hosts de una sola interfaz de lab.
# netlab solo instala estáticas en nodos linux multi-interfaz (cgnat, fwstub ✓)
# y en frr espera protocolos dinámicos (role: router no es válido para linux
# en netlab 26.11). Las IP vecinales son el resultado determinista de la
# asignación netlab para ESTA topología fijada; si cambia, verificar y
# actualizar. `ip route replace` es idempotente.
STATIC_ROUTES = {
    "kali":   [  # vecino: cgnat en 198.51.100.0/28
        "172.16.10.0/24 via 198.51.100.2", "10.10.0.0/24 via 198.51.100.2",
        "203.0.113.0/24 via 198.51.100.2", "100.64.0.0/24 via 198.51.100.2",
        "198.51.100.16/28 via 198.51.100.2",
    ],
    "usr_ext": [  # vecino: cgnat en 198.51.100.16/28
        "172.16.10.0/24 via 198.51.100.18", "10.10.0.0/24 via 198.51.100.18",
        "203.0.113.0/24 via 198.51.100.18", "100.64.0.0/24 via 198.51.100.18",
        "198.51.100.0/28 via 198.51.100.18",
    ],
    "sensor": [  # vecino: fwstub en 100.64.0.16/28
        "172.16.10.0/24 via 100.64.0.21", "10.10.0.0/24 via 100.64.0.21",
        "203.0.113.0/24 via 100.64.0.21", "198.51.100.0/24 via 100.64.0.21",
    ],
    # Nodos de servicio (una interfaz de lab): solo tienen default por gestión.
    # El retorno hacia ext/wan/core sale por fwstub.
    "web":  ["198.51.100.0/24 via 172.16.10.5", "203.0.113.0/24 via 172.16.10.5",
             "100.64.0.0/24 via 172.16.10.5", "10.10.0.0/24 via 172.16.10.5"],
    "dns":  ["198.51.100.0/24 via 172.16.10.5", "203.0.113.0/24 via 172.16.10.5",
             "100.64.0.0/24 via 172.16.10.5", "10.10.0.0/24 via 172.16.10.5"],
    "db":   ["198.51.100.0/24 via 172.16.10.5", "203.0.113.0/24 via 172.16.10.5",
             "100.64.0.0/24 via 172.16.10.5", "10.10.0.0/24 via 172.16.10.5"],
    "cli1": ["198.51.100.0/24 via 10.10.0.5", "203.0.113.0/24 via 10.10.0.5",
             "100.64.0.0/24 via 10.10.0.5", "172.16.10.0/24 via 10.10.0.5"],
    "cli2": ["198.51.100.0/24 via 10.10.0.5", "203.0.113.0/24 via 10.10.0.5",
             "100.64.0.0/24 via 10.10.0.5", "172.16.10.0/24 via 10.10.0.5"],
}
# El isp es frr: sus rutas van por vtysh para que zebra las mantenga en la FIB.
VTYSH_ROUTES = {
    "isp": [
        "ip route 198.51.100.0/24 100.64.0.2",   # ext → cgnat
        "ip route 172.16.10.0/24 203.0.113.5",   # dmz → fwstub
        "ip route 10.10.0.0/24 203.0.113.5",     # lan → fwstub
    ],
}


def sh(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    print("+", " ".join(cmd), flush=True)
    return subprocess.run(cmd, check=check)


def main() -> int:
    netlab = REPO / ".venv" / "bin" / "netlab"
    sh(["sudo", "-n", str(netlab), "up", str(TOPOLOGY.relative_to(REPO))])
    for node in FORWARDING_NODES:
        container = clab_container(node)
        if container:
            sh(["sudo", "-n", "docker", "exec", container,
                "sysctl", "-w", "net.ipv4.ip_forward=1"], check=False)
        else:
            print(f"AVISO: contenedor de {node} no encontrado")
    for node, install in PING_INSTALL.items():
        container = clab_container(node)
        if container:
            sh(["sudo", "-n", "docker", "exec", container,
                "sh", "-c", install], check=True)
        else:
            print(f"AVISO: contenedor de {node} no encontrado")
    for node, routes in STATIC_ROUTES.items():
        container = clab_container(node)
        for route in routes:
            sh(["sudo", "-n", "docker", "exec", container,
                "ip", "route", "replace"] + route.split())
    for node, routes in VTYSH_ROUTES.items():
        container = clab_container(node)
        vty_args = []
        for cmd in ["configure terminal"] + routes + ["end", "write memory"]:
            vty_args += ["-c", cmd]
        # vtysh exige -c por comando; sin -c abre sesión interactiva y cuelga el exec
        sh(["sudo", "-n", "docker", "exec", container, "vtysh"] + vty_args, check=False)
    sh([sys.executable, str(REPO / "tools" / "status.py")])
    return 0


if __name__ == "__main__":
    sys.exit(main())
