# Runbook AG1-T2: OPNsense real (vrnetlab) + TI-02

- Agente responsable: AG-1/AG-2
- Requiere: G1 parcial (TI-01 10/10), imagen `vrnetlab/opnsense:26.7` construida
- Ejecución oficial: `LAB_TOPO=lab-t2.yml make up && make test ID=TI-02`
- Estado: **COMPLETADO 2026-11-22 — TI-02 10/10 OK** (HTTP 200, latencia media
  1.75 ms, IC95% 0.67 ms a través del firewall)

## Arquitectura efectiva

- Nodo `fw`: `device: unknown`, `clab: {kind: generic_vm}`, imagen vrnetlab
  (opción B del plan v5 §6; ADR-0002). Todo el lab en containerlab/Docker.
- vtnet0 = gestión (vrnetlab, LAN/DHCP del appliance — NO se reasigna).
- vtnet1 = WAN 203.0.113.1/28, vtnet2 = OPT1 "DMZ" 172.16.10.5/28,
  vtnet3 = OPT2 "LANLAB" 10.10.0.5/28, vtnet4 = OPT3 "SENSOR" 100.64.0.21/28.
- El bootstrap (`opnsense/bootstrap.py`, llamado por `make up`) edita
  /conf/config.xml por SSH con ediciones quirúrgicas por string y aplica con
  un `shutdown -r` limpio. Reglas "allow-all IPv4" de test en wan/opt1/opt2/opt3.
- Credenciales: root/opnsense (fijadas por launch.py de vrnetlab).

## Lecciones aprendidas (2026-11-21/22 — las que costaron días)

1. **NO reescribir config.xml completo con ElementTree** (v1): tres deploys
   perdidos. Ediciones quirúrgicas por string, validando el XML resultante
   LOCALMENTE antes de escribir (el fallo fue: (a) `str.replace` global con
   dos `</interfaces>` en el stock, (b) el regex de staticroutes devoraba el
   `/` del cierre autosuficiente → XML inválido → OPNsense restauraba el
   último backup al boot en silencio).
2. **`reboot` de FreeBSD dentro de qemu resetea sin flush** → el overlay UFS
   retrocede los writes en el fsck siguiente. Usar SIEMPRE `shutdown -r now`.
   Evidencia: prueba de marcador MD5 pre/post reboot (persist-test en el log).
3. **NO reasignar `lan` (vtnet0)**: es la gestión de vrnetlab (DHCP 10.0.0.15
   vía slirp + sshd). Si se pierde, sshd es inalcanzable y la VM queda
   irrecuperable por SSH (queda la consola telnet:5000 del contenedor).
4. **configd no pisa config.xml externo** (falso sospechoso): el marcador
   sobrevivió 30 s + filter reload sin revertirse.
5. **`configctl interface reconfigure` dice OK pero no aplica** en 26.7 para
   interfaces nuevas; el camino fiable es el reboot (limpio).
6. **FreeBSD `ifconfig` no acepta varias interfaces por invocación** — la
   verificación debe iterar (era la causa de los falsos "bad value").
7. `configctl` en el appliance corre bajo csh: envolver SIEMPRE en `sh -c`.
8. launch.py de vrnetlab: primer arranque = configuración por consola +
   reboot (~2.5 min). Su sed de sshd solo corre en ese primer arranque; el
   bootstrap añade la sección <sshd> por su cuenta (idempotente).
9. `kalilinux/rolling` no existe; el mirror de kali (CDN Cloudflare) daba 403
   desde esta red → imagen propia `lab-kali:2026.11` con mirror dotsrc (ADR-0003).
10. RAM del host: la VM usa 2 GiB; con el lab levantado quedan ~3.7 GiB — OK
    pero sin margen para experimentos pesados de ML en paralelo.

## Verificación

- `experiments/results/TI-02.csv` (10 filas OK) + `_summary.csv`.
- `docker ps` muestra `clab-topologies-fw (healthy)`.
- El bootstrap es idempotente: segunda ejecución detecta su marcador y no duplica.

## Verificación cruzada

- [ ] Pendiente: re-ejecutar `make up` completo desde cero y TI-02 desde
  snapshot limpio (firma en docs/verifications/).
