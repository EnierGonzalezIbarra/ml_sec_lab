#!/usr/bin/env python3
"""Configuración DIRECTA de Suricata en OPNsense (AG-6-T1, ADR-0004-amend).

El modelo IDS de OPNsense descartaba la configuración escrita a mano en
config.xml (defaults reaparecían tras los saves de installRules.py). Esta vía
configura Suricata DIRECTAMENTE con ficheros en el UFS (persistentes y
reproducibles vía bootstrap):

  - /usr/local/etc/suricata/rules/emerging-*.rules (tarball ET Open, 10 cats)
  - /usr/local/etc/suricata/rules/canary.rules (regla canaria TI-04)
  - /usr/local/etc/suricata/suricata.yaml (patch del generado: HOME_NET,
    rule-files, EVE a fichero)
  - /etc/rc.conf.d/suricata (enable + interfaz pcap)

El GUI de OPNsense muestra defaults (cosmético); el motor real corre con
estos ficheros. Trade-off documentado en docs/adr/0004.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bootstrap import ssh_connect, run  # type: ignore  # noqa: E402

RULES_URL = "https://rules.emergingthreats.net/open/suricata-8.0/emerging.rules.tar.gz"
CATEGORIES = [
    "emerging-scan", "emerging-exploit", "emerging-malware", "emerging-dos",
    "emerging-web_server", "emerging-web_specific_apps", "emerging-web_client",
    "emerging-shellcode", "emerging-attack_response", "emerging-user_agents",
]
CANARY_RULE = (
    'alert http any any -> any any (msg:"LAB CANARY TI-04"; '
    'http.uri; content:"/CANARY-TI04"; sid:10000001; rev:1;)\n'
)
HOME_NET = "172.16.10.0/24"
WAN_PHYS = "vtnet1"  # posición fija de la topología (plan v5 §7)


def main() -> int:
    c = ssh_connect()

    # 1. tarball ET Open: prioridad al vendor local del repo (la red exterior
    # es intermitente); descarga solo como fallback
    vendor = Path(__file__).resolve().parent / "et-rules-vendor.tar.gz"
    sftp = c.open_sftp()
    if vendor.exists():
        print(f"subiendo tarball vendor ({vendor.stat().st_size // 1024} KiB)…", flush=True)
        sftp.put(str(vendor), "/tmp/et.tar.gz")
    else:
        print("descarga ET Open (fallback, sin vendor)…", flush=True)
        run(c, f"cd /tmp && curl -sS --max-time 600 -o et.tar.gz '{RULES_URL}'",
            timeout=700)
    sftp.close()
    out = run(c, "tar tzf /tmp/et.tar.gz | head -3", timeout=120)
    print("  tarball:", out[:80])
    for cat in CATEGORIES:
        run(c, f"tar xzf /tmp/et.tar.gz -C /usr/local/etc/suricata/rules/ "
               f"--strip-components=1 rules/{cat}.rules", timeout=120)
    n = run(c, "ls /usr/local/etc/suricata/rules/ | grep -c emerging")
    print(f"  categorías extraídas: {n}/10", flush=True)

    # 2. regla canaria (user-defined)
    sftp = c.open_sftp()
    with sftp.open("/usr/local/etc/suricata/rules/canary.rules", "w") as f:
        f.write(CANARY_RULE)
    sftp.close()

    # 3. suricata.yaml mínimo COMPLETO desde cero (parchear el generado por
    # OPNsense con regex era frágil: secciones duplicadas → 0 reglas cargadas)
    rule_files = "".join(f"  - {cat}.rules\n" for cat in CATEGORIES) + "  - canary.rules\n"
    yaml = (
        "%YAML 1.1\n---\n"
        "vars:\n"
        "  address-groups:\n"
        f'    HOME_NET: "[{HOME_NET}]"\n'
        '    EXTERNAL_NET: "any"\n'
        '    HTTP_SERVERS: "$HOME_NET"\n'
        '    SMTP_SERVERS: "$HOME_NET"\n'
        '    DNS_SERVERS: "$HOME_NET"\n'
        '    SQL_SERVERS: "$HOME_NET"\n'
        '    TELNET_SERVERS: "$HOME_NET"\n'
        '    AIM_SERVERS: "any"\n'
        '    DNP3_SERVER: "$HOME_NET"\n'
        '    MODBUS_SERVER: "$HOME_NET"\n'
        '    ENIP_SERVER: "$HOME_NET"\n'
        "  port-groups:\n"
        '    HTTP_PORTS: "[80,443,8080]"\n'
        '    SMB_PORTS: "139,445"\n'
        '    DNS_PORTS: "53"\n'
        '    SSH_PORTS: "22"\n'
        '    ORACLE_PORTS: "1521"\n'
        '    SHELLCODE_PORTS: "!80"\n'
        '    MQTT_PORTS: "1883,8883"\n'
        '    H323_PORTS: "1720"\n'
        '    FILEDATA_PORTS: "[80,443,110,143]"\n'
        "default-rule-path: /usr/local/etc/suricata/rules\n"
        "rule-files:\n" + rule_files +
        "classification-file: /usr/local/etc/suricata/classification.config\n"
        "reference-config-file: /usr/local/etc/suricata/reference.config\n"
        "default-log-dir: /var/log/suricata\n"
        "outputs:\n"
        "  - eve-log:\n"
        "      enabled: yes\n"
        "      filetype: regular\n"
        "      filename: eve.json\n"
        "      types:\n"
        "        - alert\n"
        "        - http\n"
        "        - flow\n"
        "  - fast:\n"
        "      enabled: yes\n"
        "      filename: fast.log\n"
        "logging:\n"
        "  default-log-level: notice\n"
    )
    _write(c, "/usr/local/etc/suricata/suricata.yaml", yaml)
    print("suricata.yaml parcheado (HOME_NET, rule-files, canary)", flush=True)

    # 3b. preparación de directorios y pidfile (la VM fresca no crea
    # /var/log/suricata: lo hacía el setup oficial que ya no usamos)
    run(c, "mkdir -p /var/log/suricata && rm -f /var/run/suricata.pid")

    # 4. rc.conf.d: enable + interfaz pcap (el rc.d construye --pcap=…)
    rcconf = (
        'suricata_enable="YES"\n'
        'suricata_interface="vtnet1"\n'
        'suricata_flags="-D"\n'
    )
    _write(c, "/etc/rc.conf.d/suricata", rcconf)

    # 5. arranque y verificación
    print(run(c, "service suricata restart 2>&1 | tail -1; sleep 10; service suricata status"))
    ok = run(c, "ps aux | grep '[s]uricata' | wc -l") not in ("", "0")
    n_alerts = run(c, "test -f /var/log/suricata/eve.json && wc -l < /var/log/suricata/eve.json || echo 0")
    print(f"  suricata corriendo: {ok}; eve.json líneas: {n_alerts}")
    c.close()
    return 0 if ok and n == "10" else 1


def _read(c, path) -> str:
    sftp = c.open_sftp()
    with sftp.open(path) as f:
        data = f.read().decode()
    sftp.close()
    return data


def _write(c, path, text) -> None:
    sftp = c.open_sftp()
    with sftp.open(path, "w") as f:
        f.write(text)
    sftp.close()


if __name__ == "__main__":
    sys.exit(main())
