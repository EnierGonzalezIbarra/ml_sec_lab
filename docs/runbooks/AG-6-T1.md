# Runbook AG-6-T1: Suricata IDS en OPNsense (config directa)

- Agente responsable: AG-6
- Requiere: lab-t2 con nodo fw (bootstrap aplicado)
- Ejecución oficial: `LAB_TOPO=lab-t2.yml make up` (bootstrap) +
  `.venv/bin/python3 opnsense/configure_suricata.py` +
  `make test ID=TI-04` (param_set=ids)
- Estado: **COMPLETADO 2026-11-22 — TI-04 fase ids 10/10 OK**

## Qué se configuró (vía directa, ADR-0004-amend)

- Tarball ET Open (suricata-8.0) → 10 categorías en
  `/usr/local/etc/suricata/rules/` (nombres EXACTOS del registro:
  `emerging-scan.rules`…, sin prefijo `et_open.`).
- `/usr/local/etc/suricata/suricata.yaml` mínimo completo desde cero:
  `%YAML 1.1` en MAYÚSCULAS (el loader lo exige), HOME_NET 172.16.10.0/24,
  set estándar de vars ($HTTP_SERVERS…), 11 rule-files, eve.json.
- `/etc/rc.conf.d/suricata`: enable + `suricata_interface="vtnet1"` (pcap).
- Regla canaria `LAB CANARY TI-04` (http.uri sticky buffer ANTES del content).

## Evidencia

- TI-04 fase ids: 10/10 — alerta en eve.json y entrega al destino en cada
  repetición (`experiments/results/TI-04.csv`).
- 29899 reglas cargadas; captura sobre vtnet1 (WAN, pre-NAT, como el sensor).

## Por qué la vía directa (y no el modelo IDS del GUI)

El modelo IDS de OPNsense restauraba defaults tras los saves de sus propios
scripts (ids update → installRules.py) y el rc.d caía en modo divert
(kernel sin ipdivert → crash). La secuencia que FUNCIONA está en
configure_suricata.py; detalles y fallos previos en docs/adr/0004-amend.

## Pendiente

- TI-04 fase ips (divert + policy drop) y stability — requieren AG-2
  (reglas pf divert-to) y validar el fallo conocido core#10097.
- EVE→sensor por syslog (AG-4/AG-6 integración).
