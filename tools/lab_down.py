#!/usr/bin/env python3
"""tools/lab_down.py — baja el laboratorio completo (make down).

Pasos:
  1. `netlab down` (no acepta la topología como argumento; ver lección 6 de
     AG1-T1 / docs/runbooks/AG1-T1.md).
  2. Elimina netlab.lock huérfano (netlab down no lo toca).
  3. Vuelca `tools/status.py` para dejar constancia del estado tras el bajado.

Requiere sudo (netlab / containerlab). Idempotente: si ya no hay lab, no falla.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
NETLAB = REPO / ".venv" / "bin" / "netlab"


def sh(cmd: list[str], check: bool = False) -> subprocess.CompletedProcess:
    print("+", " ".join(cmd), flush=True)
    return subprocess.run(cmd, check=check)


def main() -> int:
    lock = REPO / "netlab.lock"

    # 1. Bajar el lab si existe. netlab down no acepta topología como argumento.
    if lock.exists() or NETLAB.exists():
        sh(["sudo", "-n", str(NETLAB), "down"], check=False)

    # 2. Limpiar el lock huérfano.
    if lock.exists():
        sh(["sudo", "-n", "rm", "-f", str(lock)], check=False)

    # 3. Estado del entorno tras el bajado.
    sh([sys.executable, str(REPO / "tools" / "status.py")], check=False)
    print("[lab_down] laboratorio bajado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
