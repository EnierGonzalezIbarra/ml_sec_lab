#!/usr/bin/env python3
"""Bootstrap v2 de OPNsense (AG-2-T1, idempotente, sin reescribir el XML).

Lecciones de la v1 (2026-11-21): reescribir config.xml completo con
ElementTree y reasignar la interfaz `lan` (vtnet0, DHCP de gestión de
vrnetlab) dejó la VM sin sshd — tres deploys perdidos. El v2:

 1. NO toca `lan`/vtnet0 (gestión; sshd vive ahí).
 2. Ediciones quirúrgicas por string (estilo launch.py, no ElementTree):
      - WAN (vtnet1): dhcp → estático, sin blockpriv/blockbogons
      - OPT1 "DMZ" (vtnet2), OPT2 "LANLAB" (vtnet3), OPT3 "SENSOR" (vtnet4)
      - gateway GW_ISP + ruta estática a ext
      - sshd habilitado (el sed de launch.py solo corre en el primer arranque)
      - reglas de paso "allow-all IPv4" (config de test; AG-2-T2 refina)
 3. Live-apply con configctl (sin reboot) y verificación de banner SSH antes
    de cada conexión.

Ejecución: tras `make up` (lab_up lo llama si existe el nodo fw).
"""
import json
import re
import socket as sk
import sys
import time
from pathlib import Path

import paramiko
import yaml

REPO = Path(__file__).resolve().parent.parent
CONFIG_PATH = "/conf/config.xml"
BACKUP_PATH = "/conf/config.xml.prebootstrap"
FW_USER, FW_PASS = "root", "opnsense"  # credenciales del appliance vrnetlab


def fw_mgmt_ip() -> str:
    d = yaml.safe_load((REPO / "clab.yml").read_text())
    return d["topology"]["nodes"]["fw"]["mgmt-ipv4"]


def _banner_ok(mgmt: str, port: int = 22) -> bool:
    """TCP abierto no basta (qemu hostfwd acepta siempre): exigir banner SSH."""
    try:
        s = sk.create_connection((mgmt, port), timeout=8)
        s.settimeout(8)
        data = s.recv(64)
        s.close()
        return data.startswith(b"SSH-")
    except Exception:
        return False


def ssh_connect(retries: int = 40) -> paramiko.SSHClient:
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    mgmt = fw_mgmt_ip()
    for i in range(retries):
        if not _banner_ok(mgmt):
            print(f"  ssh sin banner, reintento {i+1}", flush=True)
            time.sleep(12)
            continue
        try:
            c.connect(mgmt, username=FW_USER, password=FW_PASS, timeout=20,
                      banner_timeout=30, auth_timeout=30,
                      allow_agent=False, look_for_keys=False)
            return c
        except Exception as e:
            if i == retries - 1:
                raise
            print(f"  ssh no listo ({e.__class__.__name__}), reintento {i+1}",
                  flush=True)
            time.sleep(12)
    raise RuntimeError("sin SSH")


def run(c: paramiko.SSHClient, cmd: str, timeout: int = 90) -> str:
    """Ejecuta un comando: el shell del appliance es csh, siempre via sh -c.

    Resistente a cortes del transporte (la VM puede seguir arrancando)."""
    for attempt in range(5):
        try:
            _, out, err = c.exec_command(f"sh -c {json.dumps(cmd)}",
                                         timeout=timeout)
            text = out.read().decode().strip()
            e = err.read().decode().strip()
            return text or e
        except (paramiko.SSHException, AttributeError, OSError) as ex:
            print(f"  transporte ssh perdido ({ex.__class__.__name__}), "
                  f"reconectando…", flush=True)
            time.sleep(15)
            c.close()
            c = ssh_connect()
    raise RuntimeError(f"run falló tras reconexiones: {cmd}")


def fw_ifaces() -> list[dict]:
    tj = json.loads((REPO / "host_vars" / "fw" / "topology.json").read_text())
    return [i for i in tj.get("interfaces", []) if i.get("ipv4")]


def fw_ip_for_vtnet(vtnet: str) -> tuple[str, str]:
    n = int(vtnet.replace("vtnet", ""))
    for iface in fw_ifaces():
        if iface["ifname"] == f"eth{n}":
            addr, mask = iface["ipv4"].split("/")
            return addr, mask
    raise RuntimeError(f"netlab no asignó IP a eth{n} de fw")


def neighbor_ip(vtnet: str, node: str) -> str:
    n = int(vtnet.replace("vtnet", ""))
    for iface in fw_ifaces():
        if iface["ifname"] == f"eth{n}":
            for peer in iface.get("neighbors", []):
                if peer["node"] == node and peer.get("ipv4"):
                    return peer["ipv4"].split("/")[0]
    raise RuntimeError(f"sin vecino {node} en eth{n}")


def edit_config(xml: str, isp_wan: str) -> str:
    """Ediciones quirúrgicas sobre el texto exacto del config stock."""
    original = xml

    # --- WAN: dhcp → estático, sin blockpriv/blockbogons --------------------
    wan_m = re.search(r"<wan>.*?</wan>", xml, re.S)
    if not wan_m:
        raise RuntimeError("sección <wan> no encontrada")
    wan = wan_m.group(0)
    wan_new = re.sub(r"<ipaddr>dhcp</ipaddr>", "<ipaddr>203.0.113.1</ipaddr>", wan)
    wan_new = re.sub(r"<ipaddrv6>dhcp6</ipaddrv6>", "<ipaddrv6/>", wan_new)
    wan_new = re.sub(r"<subnet/>", "<subnet>28</subnet>", wan_new)
    wan_new = re.sub(r"<blockpriv>1</blockpriv>\s*", "", wan_new)
    wan_new = re.sub(r"<blockbogons>1</blockbogons>\s*", "", wan_new)
    xml = xml.replace(wan, wan_new)

    # --- OPT1/2/3: DMZ, LANLAB y SENSOR --------------------------------------
    opt_blocks = []
    for vtnet, name, descr in [("vtnet2", "opt1", "DMZ"),
                               ("vtnet3", "opt2", "LANLAB"),
                               ("vtnet4", "opt3", "SENSOR")]:
        addr, mask = fw_ip_for_vtnet(vtnet)
        opt_blocks.append(
            f"    <{name}>\n"
            f"      <enable>1</enable>\n"
            f"      <if>{vtnet}</if>\n"
            f"      <descr>{descr}</descr>\n"
            f"      <ipaddr>{addr}</ipaddr>\n"
            f"      <subnet>{mask}</subnet>\n"
            f"    </{name}>\n")
    if "<opt1>" not in xml:
        xml = xml.replace("  </interfaces>",
                          "".join(opt_blocks) + "  </interfaces>", 1)

    # --- gateway + ruta estática hacia ext -----------------------------------
    if "<gateways>" not in xml:
        gw_block = (
            "  <gateways>\n"
            "    <gateway_item>\n"
            "      <interface>wan</interface>\n"
            f"      <gateway>{isp_wan}</gateway>\n"
            "      <name>GW_ISP</name>\n"
            "      <descr>isp del laboratorio</descr>\n"
            "      <monitor_disable>1</monitor_disable>\n"
            "    </gateway_item>\n"
            "  </gateways>\n")
        xml = xml.replace("  </interfaces>", "  </interfaces>\n" + gw_block, 1)
    # staticroutes se reconstruye entero cada vez (idempotente por diseño):
    # ext (kali/usr_ext) y core (fuente de los pings de cgnat y del sensor)
    routes_xml = ("    <route>\n"
                  "      <interface>wan</interface>\n"
                  "      <network>198.51.100.0/24</network>\n"
                  "      <gateway>GW_ISP</gateway>\n"
                  "      <descr>ext via isp (lab)</descr>\n"
                  "    </route>\n"
                  "    <route>\n"
                  "      <interface>wan</interface>\n"
                  "      <network>100.64.0.0/24</network>\n"
                  "      <gateway>GW_ISP</gateway>\n"
                  "      <descr>core via isp (lab)</descr>\n"
                  "    </route>\n")
    sr = re.search(r"<staticroutes[^>]*/>|<staticroutes[^>]*>.*?</staticroutes>", xml, re.S)
    if sr:
        attrs = re.search(r"<staticroutes([^>]*)>", sr.group(0)).group(1)
        attrs = attrs.rstrip().rstrip("/")  # [^>]* devora el "/" de "/>" → XML inválido
        xml = xml.replace(sr.group(0),
                          f"<staticroutes{attrs}>\n{routes_xml}  </staticroutes>")
    else:
        xml = xml.replace("  </interfaces>",
                          "  <staticroutes version=\"1.0.1\">\n"
                          + routes_xml + "  </staticroutes>\n  </interfaces>")

    # --- sshd (launch.py solo lo habilita en el primer arranque) -------------
    if "<sshd>" not in xml:
        sshd_block = ("    <sshd>\n"
                      "      <enabled>enabled</enabled>\n"
                      "      <permitrootlogin>1</permitrootlogin>\n"
                      "      <passwordauth>1</passwordauth>\n"
                      "    </sshd>\n")
        xml = xml.replace("  </system>", sshd_block + "  </system>", 1)

    # --- regla de bloqueo nivel 4 (el alias ml_block_web se crea por API,
    # ADR-0004-amend; ver opnsense/client.py::alias_create) ------------------
    if "LAB block nivel 4" not in xml:
        xml = xml.replace("</filter>",
                          "    <rule>\n"
                          "      <type>block</type>\n"
                          "      <interface>wan</interface>\n"
                          "      <ipprotocol>inet</ipprotocol>\n"
                          "      <source><address>ml_block_web</address></source>\n"
                          "      <destination><any>1</any></destination>\n"
                          "      <descr>LAB block nivel 4 (ml_block_web)</descr>\n"
                          "    </rule>\n  </filter>", 1)

    # --- API key para el sensor/cliente (contrato C5) ------------------------
    # El secret se guarda con bcrypt (Auth/API.php usa password_verify);
    # el plaintext vive en opnsense/api-credentials.json (credencial de lab).
    xml = re.sub(r"<apikeys>.*?</apikeys>", "<apikeys/>", xml, flags=re.S)
    # los hijos DEBEN llamarse <item> (ApiKeyField::setValue comprueba
    # $value->item; con otro nombre el campo queda vacío y la API responde 401)
    apikeys_block = (
        "      <apikeys>\n"
        "        <item>\n"
        "          <key>lab-api-key-2026</key>\n"
        "          <secret>$2y$12$meV7s4rWV4A/NZAIp5mcLOekl5kcKVVc5O/d5HdXGGp1kbYtyC6JK</secret>\n"
        "        </item>\n"
        "      </apikeys>\n")
    xml = xml.replace("<apikeys/>", apikeys_block, 1)

    # --- reglas de paso allow-all IPv4 (config de test) ----------------------
    # --- IDS/Suricata (core 26.7; modelo OPNsense/IDS) -----------------------
    # mode=pcap (IDS) en wan, promisc, EVE por syslog; reglas ET Open.
    # reemplazo TOTAL (no insert-if-missing): un bloque IDS con valores por
    # defecto escrito por un save del sistema debe ser sustituido por el mío
    xml = re.sub(r"<IDS>.*?</IDS>", "", xml, flags=re.S)
    if True:
        ids_block = (
            "  <IDS>\n"
            "    <general>\n"
            "      <enabled>1</enabled>\n"
            "      <mode>pcap</mode>\n"
            "      <divert_listeners>1</divert_listeners>\n"
            "      <promisc>1</promisc>\n"
            "      <interfaces>wan</interfaces>\n"
            "      <homenet>172.16.10.0/24</homenet>\n"
            "      <AlertLogrotate>D0</AlertLogrotate>\n"
            "      <AlertSaveLogs>10</AlertSaveLogs>\n"
            "      <LogPayload>0</LogPayload>\n"
            "      <syslog>1</syslog>\n"
            "      <syslog_eve>1</syslog_eve>\n"
            "    </general>\n"
            "    <rules/>\n"
            "  </IDS>\n")
        xml = xml.replace("</opnsense>", ids_block + "</opnsense>", 1)

    # --- rulesets ET Open (B1-B6 necesitan el baseline; categorías alineadas
    # a UNSW-NB15 y tráfico web). La canaria de TI-04 usa la firma de
    # /etc/passwd de emerging-web_server (determinista con curl).
    xml = re.sub(r"<files>.*?</files>", "", xml, flags=re.S)
    if True:
        # nombres EXACTOS del registro de rulesets (rulesets-available.json,
        # sin prefijo de fuente); el "et_open." original no existe ahí
        cats = ["emerging-scan", "emerging-exploit", "emerging-malware",
                "emerging-dos", "emerging-web_server", "emerging-web_specific_apps",
                "emerging-web_client", "emerging-shellcode",
                "emerging-attack_response", "emerging-user_agents"]
        entries = "".join(
            f"      <file>\n"
            f"        <filename>{cat}.rules</filename>\n"
            f"        <enabled>1</enabled>\n"
            f"      </file>\n" for cat in cats)
        files_block = f"  <files>\n{entries}  </files>\n"
        xml = xml.replace("</opnsense>", files_block + "</opnsense>", 1)

    if "LAB allow-all" not in xml:
        rules = []
        for ifname, descr in [("wan", "wan"), ("opt1", "DMZ"),
                              ("opt2", "LANLAB"), ("opt3", "SENSOR")]:
            rules.append(
                "    <rule>\n"
                "      <type>pass</type>\n"
                f"      <interface>{ifname}</interface>\n"
                "      <ipprotocol>inet</ipprotocol>\n"
                f"      <descr>LAB allow-all {descr}</descr>\n"
                "      <source><any>1</any></source>\n"
                "      <destination><any>1</any></destination>\n"
                "    </rule>\n")
            # NOTA: sin <protocol> — `proto any` es inválido en pf y rompía el
            # ruleset (filter.inc caía al rules.debug.old en silencio)
        xml = xml.replace("  </filter>", "".join(rules) + "  </filter>", 1)

    if xml == original:
        print("  config sin cambios (idempotente)")
    return xml


EXPECTED = {
    "ifaces": {"vtnet1": "203.0.113.1", "vtnet2": "172.16.10.5",
               "vtnet3": "10.10.0.5", "vtnet4": "100.64.0.21"},
    "routes": ["198.51.100.0/24", "100.64.0.0/24"],
}


def verify_state(c) -> dict:
    """Estado esperado post-bootstrap; cada clave es un check PASS/FAIL."""
    res = {}
    for vtnet, ip in EXPECTED["ifaces"].items():
        out = run(c, f"ifconfig {vtnet} | grep 'inet {ip} '")
        res[f"iface_{vtnet}_{ip}"] = bool(out)
    for net in EXPECTED["routes"]:
        out = run(c, f"netstat -rn -f inet | grep -c '{net}'")
        res[f"route_{net}"] = int(out or "0") > 0
    res["ping_isp"] = "0.0% packet loss" in run(c, "ping -c 2 -t 3 203.0.113.2")
    res["ping_web"] = "0.0% packet loss" in run(c, "ping -c 2 -t 3 172.16.10.7")
    res["sshd_section"] = run(c, "grep -c '<sshd>' /conf/config.xml") not in ("", "0")
    res["lab_rules_config"] = run(c, "grep -c 'LAB allow-all' /conf/config.xml") == "4"
    res["opt_sections"] = run(c, "grep -c '<opt1>' /conf/config.xml") == "1"
    res["ids_config"] = run(c, "grep -c '<IDS>' /conf/config.xml") not in ("", "0")
    # ids_service/ids_rules NO van aquí: los descarga y verifica
    # configure_suricata.py (paso posterior en lab_up, ADR-0004-amend)
    return res


def main() -> int:
    plan = {}
    for vtnet, descr in [("vtnet1", "wan"), ("vtnet2", "DMZ"),
                         ("vtnet3", "LANLAB"), ("vtnet4", "SENSOR")]:
        addr, mask = fw_ip_for_vtnet(vtnet)
        plan[vtnet] = f"{descr}={addr}/{mask}"
    isp_wan = neighbor_ip("vtnet1", "isp")
    print(f"plan: {plan}; gateway={isp_wan}", flush=True)

    c = ssh_connect()
    # early-exit idempotente: estado ya aplicado → sin writes ni reboot
    pre = verify_state(c)
    if all(pre.values()):
        print("  estado ya aplicado (verify_state 11/11 PASS); sin reboot")
        c.close()
        return 0
    print("  backup en VM:", run(c, f"cp {CONFIG_PATH} {BACKUP_PATH}"))
    sftp = c.open_sftp()
    with sftp.open(CONFIG_PATH) as f:
        xml = f.read().decode()

    xml2 = edit_config(xml, isp_wan)

    with sftp.open(CONFIG_PATH, "w") as f:
        f.write(xml2)
    sftp.close()

    # aplicar: configctl dice OK pero no aplica en 26.7 (2026-11-22); el
    # camino fiable es el boot — seguro desde el v2 porque lan/vtnet0 (gestión
    # de vrnetlab y sshd) no se toca
    print("  reiniciando para aplicar config…", flush=True)
    # shutdown -r (no `reboot`): `reboot` resetea qemu sin umount limpio y el
    # overlay de UFS retrocede los writes en el fsck siguiente (3 deploys
    # perdidos el 2026-11-21/22). `shutdown -r` syncs y desmonta antes.
    run(c, "shutdown -r now", timeout=15)
    c.close()

    time.sleep(120)
    c = ssh_connect(retries=40)  # boot completo de OPNsense ~2-4 min
    state = verify_state(c)
    c.close()
    for k, okv in state.items():
        print(f"  {k}: {'PASS' if okv else 'FAIL'}")
    ok = all(state.values())
    print("bootstrap completo" if ok else "bootstrap INCOMPLETO (revisar)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
