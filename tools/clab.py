#!/usr/bin/env python3
"""Helpers de containerlab/docker para las pruebas (resolución de nodos e IPs)."""
import json
import subprocess


def clab_container(node: str, lab_prefix: str = "clab") -> str | None:
    """Nombre de contenedor de un nodo por label clab-node-name."""
    out = subprocess.run(
        ["docker", "ps", "--format", "{{.Names}}",
         "--filter", f"label=clab-node-name={node}"],
        capture_output=True, text=True, timeout=15).stdout.strip().splitlines()
    return out[0] if out else None


def container_ip(node_container: str, exclude_mgmt: bool = True) -> dict[str, str]:
    """IPs de un contenedor por red docker, excluyendo la de gestión (mgmt)."""
    out = subprocess.run(
        ["docker", "inspect", node_container,
         "-f", "{{json .NetworkSettings.Networks}}"],
        capture_output=True, text=True, timeout=15)
    nets = json.loads(out.stdout)
    return {net: v["IPAddress"] for net, v in nets.items()
            if not (exclude_mgmt and ("mgmt" in net.lower() or v["IPAddress"].startswith("172.20")))}
