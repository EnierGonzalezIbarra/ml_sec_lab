# ADR-0005: Veredicto TI-04 — el modo Divert (IPS) no es viable en el laboratorio; B6 se cancela

Fecha: 2026-11-22 · Estado: aceptado · Decide: AG-6 · Referencia: plan v5 §3.4/§9/§11, protocolo TI-04

## Contexto

TI-04 (protocolo en `experiments/protocols/TI-04.md`) valida el modo
Divert (IPS) con una regla canaria antes de permitir el experimento B6.
El fallo upstream documentado era core#10097 (Divert inspecciona cero
tráfico en virtio, cerrado sin arreglo) y src#324 (Netmap congelaba el
reenvío en 26.7).

## Hallazgos (2026-11-22, OPNsense 26.7, FreeBSD 15, virtio/vtnet)

1. **El modelo IDS de OPNsense renderiza `divert-to 8000` — inválido para
   el pf de FreeBSD 15**, que exige `divert-to <host> port <port>`
   (verificado con pfctl: "unknown port"). El GUI/config no puede generar
   una regla divert válida en esta versión.
2. Con la regla corregida a mano (`divert-to 0.0.0.0 port 8000`, renderizada
   por el propio `suricata_setup.sh` al ver `suricata_divertport` en
   rc.conf.d) y pf cargada (`pfctl -s rules` la contiene), y con Suricata
   enlazada al socket divert (`sockstat`: div4 \*:8000):
   - **Suricata recibe CERO paquetes**: stats.log y eve.json congelados desde
     el arranque del modo divert mientras el tráfico atraviesa vtnet1
     normalmente (ping y HTTP 200 en todo momento).
   - **TI-04 fase ips: 0/10** — la canaria fue ENTREGADA en las 10
     repeticiones (HTTP 404 desde web) y sin registro en eve.json
     (`experiments/results/TI-04-ips.csv`).
3. Fase ids (referencia): **10/10 OK** (`TI-04-ids.csv`) — inspección y
   entrega correctas en pcap.
4. Fase stability: 10/10 HTTP 200 — el reenvío no se degrada (coherente con
   que el divert no intercepta nada; el riesgo de src#324 no llegó a
   materializarse porque no hubo interceptación).

## Decisión

- **B6 se CANCELA**: el experimento "IPS (firma→descarte) frente a respuesta
  graduada" no es ejecutable en el entorno virtualizado del laboratorio.
- La comparación de B1-B6 queda íntegramente en modo IDS (PCAP), como
  planteaba la v4 original.
- El resultado negativo de TI-04 se conserva como evidencia del artículo
  (limitación documentada del Divert (IPS) en VM virtio, coincidente con
  core#10097 upstream).

## Consecuencias

- `opnsense/ips_mode.py` queda en el repo para reproducir la validación
  (`divert-on` / `divert-off`) en futuras versiones de OPNsense.
- El lab actual permanece en modo IDS pcap (restaurado y verificado).
- Si en el futuro OPNsense corrige el divert (o se usa hardware físico con
  netmap), reabrir B6 re-ejecutando TI-04.
