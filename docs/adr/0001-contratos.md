# ADR-0001: Contratos C1-C6 entre agentes

Fecha: 2026-11-20 · Estado: aceptado · Decide: AG-0 · Referencia: plan-implementacion-agentes.md §3

## Contexto

Ocho workstreams (AG-0..AG-7) producen y consumen artefactos entre sí. Sin
contratos fijos, cada agente tendería a parsear la salida de otro "al vuelo",
rompiendo reproducibilidad. Los contratos son la única interfaz autorizada.

## Decisión

Los seis contratos siguientes quedan definidos y versionados. Cualquier cambio
requiere un ADR nuevo aprobado por AG-0.

### C1 — Ground truth de ataques (produce AG-5; consumen AG-6, AG-7)

`attacks/groundtruth/<exp_id>/run-NN.csv`:

```
run, attack_run_id, category, attack_name, tool, ts_start_utc, ts_end_utc,
src_ip, dst_ip, dst_port, service, params_hash, expected_detectable, notes
```

- `category` ∈ {Fuzzers, Analysis, Backdoors, DoS, Exploits, Generic, Reconnaissance, Shellcode, Worms} (taxonomía UNSW-NB15).
- `expected_detectable` ∈ {yes, partial, no} — declarado **por diseño del ataque**, no por resultado.
- `ts_*` con precisión de milisegundos (para correlación con detecciones).

### C2 — Descriptor de tráfico benigno (produce AG-3; consume AG-7)

`load/profiles/<nombre>.yml`:

```yaml
name: mix
description: perfil mixto con usr_ext tras CGNAT
expected_flows:          # lo que el generador debería producir por corrida
  http:  {count: 400, tool: k6}
  https: {count: 400, tool: k6}
  dns:   {count: 3000, tool: py-dns}
  smtp:  {count: 60,  tool: py-mail}
  ldap:  {count: 200, tool: py-ldap}
  ...
```

`expected_flows` se valida contra lo contado por NFStream (TT-09): desviación < 5%.

### C3 — Features del sensor (produce AG-4)

`schemas/features_v1.md` + parquet: los 43 campos NetFlow v2 en el orden exacto
del cuaderno de entrenamiento (NF-UNSW-NB15-v2), con tipos. Toda entrada al
preprocesado se valida contra este esquema; hash de esquema en env.json.

### C4 — Alertas Suricata normalizadas (produce AG-6; consume AG-4)

`sensor/src/suricata_feed.py` define:

```
Alert(sid, ts, src_ip, src_port, dst_ip, dst_port, proto,
      category, severity, raw_format ∈ {eve, fastlog}, raw)
```

AG-4 correlaciona solo contra este modelo; jamás contra texto crudo.

### C5 — Cliente OPNsense (produce AG-2; consumen AG-4, AG-6)

`opnsense/client.py` con firma estable y verificación de respuesta:

- `kill_state(state_id, creator_id) -> bool`
- `alias_add(name, ips) -> bool` / `alias_delete(name, ips) -> bool`
- `shaper_apply(rule, pipe, bandwidth) -> bool`
- `ids_config(mode ∈ {ids, divert_ips, netmap_ips}) -> bool`
- `query_states(match: dict) -> list[State]`

Nadie llama a la REST de OPNsense por su cuenta; los endpoints exactos
(camelCase/snake_case) se resuelven **solo dentro** de client.py.

### C6 — Métricas Prometheus

Prefijos por componente: `ml_sensor_*` (AG-4), `suricata_*` (AG-6),
`opnsense_api_*` (AG-2), `traffic_*` (AG-3). Grafana solo consume prefijos.

## Consecuencias

- Los CSV de ground truth son la fuente de verdad para todas las métricas de detección.
- C5 aísla el riesgo de diferencias de API entre versiones de OPNsense.
- Cambiar un contrato exige ADR + regenerar los consumos afectados.
