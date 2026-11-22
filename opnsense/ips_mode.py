#!/usr/bin/env python3
"""Conmutador IDS/IPS de Suricata en OPNsense (AG-6/TI-04, ADR-0004-amend).

Modo divert (IPS):
  - rc.conf.d sin suricata_interface → el rc.d lanza `suricata -d 8000`
  - canary.rules con acción DROP (sid 10000001)
  - regla pf `divert-to 127.0.0.1 port 8000` añadida AL FINAL del ruleset
    generado (/tmp/rules.debug): pf gana por última coincidencia, así que se
    esquiva el pitfall del anti-lockout de core#10097. El modelo de OPNsense
    renderiza `divert-to 8000` (inválido en FreeBSD 15: falta el host), por
    eso el ruleset se inyecta directamente y NO por config.xml.
  - restore: vuelve a pcap + filter reload (rules.debug se regenera sin la
    regla divert) + canary en alert.

Uso: ips_mode.py divert-on | divert-off | status
"""
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bootstrap import ssh_connect, run  # type: ignore  # noqa: E402

WAN_PHYS = "vtnet1"
CANARY_ALERT = ('alert http any any -> any any (msg:"LAB CANARY TI-04"; '
                'http.uri; content:"/CANARY-TI04"; sid:10000001; rev:1;)\n')
CANARY_DROP = ('drop http any any -> any any (msg:"LAB CANARY TI-04 drop"; '
               'http.uri; content:"/CANARY-TI04"; sid:10000001; rev:1;)\n')
DIVERT_RULE = (f"pass in quick on {WAN_PHYS} divert-to 127.0.0.1 port 8000\n")


def _read(c, path) -> str:
    sftp = c.open_sftp()
    with sftp.open(path) as f:
        return f.read().decode()


def _write(c, path, text) -> None:
    sftp = c.open_sftp()
    with sftp.open(path, "w") as f:
        f.write(text)
    sftp.close()


def _rc_conf(mode: str) -> str:
    if mode == "divert":
        return ('suricata_enable="YES"\n'
                'suricata_divertport="8000"\n'
                'suricata_flags="-D"\n')
    return ('suricata_enable="YES"\n'
            f'suricata_interface="{WAN_PHYS}"\n'
            'suricata_flags="-D"\n')


def divert_on(c) -> bool:
    _write(c, "/etc/rc.conf.d/suricata", _rc_conf("divert"))
    _write(c, "/usr/local/etc/suricata/rules/canary.rules", CANARY_DROP)
    run(c, "service suricata restart", timeout=180)
    time.sleep(10)
    # regla divert AL FINAL del ruleset generado y carga
    rules = _read(c, "/tmp/rules.debug")
    if "divert-to" not in rules:
        rules = rules.rstrip("\n") + "\n# LAB divert (TI-04 ips)\n" + DIVERT_RULE
        _write(c, "/tmp/rules.debug", rules)
    load = run(c, "pfctl -f /tmp/rules.debug 2>&1 | tail -2; echo rc=$?")
    print("  pfctl:", load)
    inrules = run(c, "pfctl -s rules | grep -c 'divert-to'")
    proc = run(c, "ps aux | grep '[s]uricata' | grep -c ' -d 8000'")
    print(f"  reglas pf con divert: {inrules}; proceso con -d 8000: {proc}")
    return proc not in ("", "0") and inrules not in ("", "0")


def divert_off(c) -> bool:
    _write(c, "/etc/rc.conf.d/suricata", _rc_conf("pcap"))
    _write(c, "/usr/local/etc/suricata/rules/canary.rules", CANARY_ALERT)
    run(c, "configctl filter reload")  # regenera /tmp/rules.debug sin divert
    run(c, "service suricata restart", timeout=180)
    time.sleep(10)
    proc = run(c, "ps aux | grep '[s]uricata' | grep -c 'pcap'")
    print(f"  pcap restablecido: {proc}")
    return proc not in ("", "0")


def status(c) -> str:
    return run(c, "service suricata status; ps aux | grep '[s]uricata' | head -c 160")


def main() -> int:
    c = ssh_connect()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "divert-on":
        ok = divert_on(c)
    elif cmd == "divert-off":
        ok = divert_off(c)
    else:
        print(status(c))
        ok = True
    c.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
