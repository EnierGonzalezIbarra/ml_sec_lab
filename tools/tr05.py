#!/usr/bin/env python3
"""tools/tr05.py — TR-05: bloqueo nivel 4 con alias y TTL en sensor (AG2-T6).

Encadena client.alias_add (bloqueo efectivo) -> espera TTL ->
client.alias_delete (desbloqueo tras TTL). Verifica que la IP entre y salga
del alias. Requiere OPNsense desplegado con API (contrato C5).

Uso: python tools/tr05.py <alias> <ip> <ttl_s>
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from opnsense.client import OPNsenseClient  # noqa: E402


def run(alias: str, ip: str, ttl_s: int) -> dict:
    """Ejecuta bloqueo + TTL. Devuelve dict con el resultado."""
    cli = OPNsenseClient()
    t0 = time.monotonic()
    added = cli.alias_add(alias, [ip])
    t_added = round(time.monotonic() - t0, 4)

    listed_after_add = ip in cli.alias_list(alias)

    time.sleep(ttl_s)

    t0 = time.monotonic()
    deleted = cli.alias_delete(alias, [ip])
    t_deleted = round(time.monotonic() - t0, 4)

    listed_after_delete = ip in cli.alias_list(alias)

    ok = added and listed_after_add and deleted and not listed_after_delete
    return {
        "alias_added": added,
        "ip_in_alias_after_add": listed_after_add,
        "ttl_s": ttl_s,
        "alias_deleted": deleted,
        "ip_in_alias_after_delete": listed_after_delete,
        "api_latency_add_ms": round(t_added * 1000, 2),
        "api_latency_delete_ms": round(t_deleted * 1000, 2),
        "ok": ok,
    }


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="TR-05 block + TTL vía alias")
    ap.add_argument("alias")
    ap.add_argument("ip")
    ap.add_argument("ttl_s", type=int)
    args = ap.parse_args(argv)
    res = run(args.alias, args.ip, args.ttl_s)
    print(res)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

