# Instantánea de reglas Suricata ET Open (reglas-snapshot)

Versión: ET Open (fecha de descarga por registrar)
Origen: Emerging Threats Open ruleset
Fecha: <por completar en make rules-snapshot>
Reglas: ~29.899 (verificado en TI-04)
Estado: desactivadas actualizaciones automáticas durante experimentos (plan v5 §9)
Configuración:
  - Capture mode: PCAP live mode (IDS) en WAN
  - Promiscuous mode: activado
  - Enable syslog alerts: fast.log
  - Enable eve syslog output: EVE JSON (nivel info) si la versión lo expone completo
  - Hardware offloading (CRC, TSO, LRO): desactivado
Reglas fijas: creadas con Ansible; el sensor solo añade/quita IPs de aliases.
