#!/usr/bin/env python3
"""tools/ti07.py — TI-07: suite de respuesta graduada niveles 1-4 (AG2-T7).

Encadena sobre un flujo de prueba los 4 niveles de la política (plan v5 §8):
  1. Nivel 1 (cortar flujo): queryStates + delState del estado
  2. Nivel 2 (limitar tasa): shaper_apply con pipe + regla origen alias
  3. Nivel 3 (desviar a honeypot): nat_dnat con origen alias
  4. Nivel 4 (bloqueo acotado): rule_block con origen alias + TTL

Cada nivel se ejecuta de forma independiente sobre el mismo flujo de prueba
y se registra si se aplicó correctamente y la latencia de API.
Requiere OPNsense desplegado con API (contrato C5).

Uso: python tools/ti07.py <alias> <ip> <service_port> <honeypot_ip> <ttl_s>
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from opnsense.client import OPNsenseClient  # noqa: E402


def _timed(fn, *args, **kwargs):
    t0 = time.monotonic()
    try:
        result = fn(*args, **kwargs)
        return result, round((time.monotonic() - t0) * 1000, 2), None
    except Exception as e:  # un nivel falla pero los demás siguen
        return None, round((time.monotonic() - t0) * 1000, 2), str(e)


def run(alias: str, ip: str, service_port: int, honeypot_ip: str, ttl_s: int) -> dict:
    cli = OPNsenseClient()
    niveles: dict = {}

    # Nivel 1: matar estado del flujo (queryStates + delState)
    states, t1, e1 = _timed(cli.query_states, ip)
    killed = False
    if not e1 and states:
        for st in states:
            sid = st.get("id", "")
            if "/" in sid:
                sid2, creator = sid.split("/", 1)
                _, _, _ = _timed(cli.del_state, sid2, creator)
                killed = True
    niveles["nivel_1"] = {
        "applied": not e1, "latency_ms": t1, "fail_reason": e1,
        "states_found": len(states) if states else 0, "killed": killed,
    }

    # Nivel 2: Traffic Shaper (shaper_apply)
    _, t2, e2 = _timed(cli.shaper_apply, f"pipe-{alias}", f"{service_port}Mbit/s", alias)
    niveles["nivel_2"] = {
        "applied": e2 is None, "latency_ms": t2, "fail_reason": e2,
    }

    # Nivel 3: DNAT a honeypot (nat_dnat)
    _, t3, e3 = _timed(cli.nat_dnat, alias, service_port, honeypot_ip)
    niveles["nivel_3"] = {
        "applied": e3 is None, "latency_ms": t3, "fail_reason": e3,
    }

    # Nivel 4: block + TTL (rule_block + alias_add/delete)
    _, t4a, e4a = _timed(cli.rule_block, alias, service_port)
    added, t4b, e4b = _timed(cli.alias_add, alias, [ip])
    time.sleep(ttl_s)
    deleted, t4c, e4c = _timed(cli.alias_delete, alias, [ip])
    niveles["nivel_4"] = {
        "applied": (e4a is None and e4b is None and e4c is None),
        "latency_ms": round(t4a + t4b + t4c, 2),
        "fail_reason": "; ".join(x for x in [e4a, e4b, e4c] if x),
        "alias_added": added, "alias_deleted": deleted,
    }

    ok_all = all(n["applied"] for n in niveles.values())
    return {
        "alias": alias, "ip": ip, "service_port": service_port,
        "honeypot_ip": honeypot_ip, "ttl_s": ttl_s,
        "niveles": niveles, "aplicado_todo": ok_all,
    }


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="TI-07 suite niveles 1-4")
    ap.add_argument("alias")
    ap.add_argument("ip")
    ap.add_argument("service_port", type=int)
    ap.add_argument("honeypot_ip")
    ap.add_argument("ttl_s", type=int)
    args = ap.parse_args(argv)
    res = run(args.alias, args.ip, args.service_port, args.honeypot_ip, args.ttl_s)
    print(res)
    return 0 if res["aplicado_todo"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

