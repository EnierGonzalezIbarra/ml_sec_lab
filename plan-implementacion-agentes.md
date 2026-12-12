# Plan de implementación por agentes de IA (v1, 2026-11-20)

Complementa y ejecuta el [plan-laboratorio-ml.md](plan-laboratorio-ml.md) (v5). Este documento define **quién** (workstreams asignables a agentes), **qué** (tareas con entrega verificable), **cómo** (runbooks y Makefile) y **con qué evidencia** (scripts de prueba + CSV con 10 repeticiones) se construye el laboratorio.

Todo lo que depende de documentación no verificada se marca **[verificar]**.

---

## 0. Principios de operación para los agentes

1. **Evidencia ante todo.** Una tarea no está terminada porque el código compila: está terminada cuando existe (a) runbook reproducible, (b) script de prueba ejecutado con 10 repeticiones, (c) CSV con resultados crudos y agregados, (d) commit en Git que enlaza todo.
2. **Todo pasa por `make`.** Los agentes no ejecutan comandos sueltos como "receta oficial": cada procedimiento queda en un target del `Makefile` que llama a los scripts versionados. El runbook documenta qué hace el target, no sustituye al target.
3. **10 repeticiones por condición.** Toda prueba se ejecuta N=10 veces con parámetros fijos (semilla, perfil, versión). Cada repetición produce una fila en el CSV de resultados; un segundo CSV (`*_summary.csv`) agrega media, desviación, mínimo, máximo e IC95%.
4. **Diseño de pruebas antes de ejecutar.** Cada prueba tiene su protocolo en `experiments/protocols/<ID>.md` **antes** de escribir el script. El protocolo declara pregunta, condición, métricas, esquema CSV y criterio de aceptación. Los scripts se escriben contra ese protocolo.
5. **Reproducibilidad forzada.** Cada corrida captura `env.json` (git SHA, versiones de imágenes, versión de OPNsense, fecha de la instantánea de reglas Suricata, CPU/RAM del host, load average). Cualquier resultado sin `env.json` no es válido para el artículo.
6. **Verificación cruzada.** Cada workstream tiene su runbook verificado por otro agente que lo re-ejecuta desde un snapshot limpio y firma `docs/runbooks/<ID>-verification.md`. Nadie verifica lo propio.
7. **Fronteras entre agentes.** Cada agente solo escribe en su directorio (`ansible/`, `sensor/`, `attacks/`…) y se comunica con los demás exclusivamente por los contratos de la sección 3 (esquemas de ficheros, endpoints y targets `make`). Nada de "le toca al otro ajustar su script".

---

## 1. Organización del repositorio

```
lab/
├── topologies/           # topología netlab (.yml) y variantes
├── ansible/              # playbooks: OPNsense (API), servicios, Suricata, divert-to
├── opnsense/             # cliente API Python (aliases, estados, shaper, ids)
├── sensor/               # captura NFStream, preprocesado, modelos, política, métricas
├── services/             # configuración web, mail, dns, ldap, db, samba, honeypot
├── load/                 # tráfico benigno: k6 (.js) + generadores Python
├── attacks/              # scripts de ataque + attacks.yml (descriptor)
├── suricata/             # snapshot de reglas, custom.yaml, regla canaria
├── lib/                  # exputil.py: bucle 10-rep, CSV, env.json, estadística
├── tools/                # runners (run_exp.py, run_k6.py), snapshot/restore de VMs
├── experiments/
│   ├── protocols/        # diseño previo de cada prueba (uno por ID)
│   ├── raw/<ID>/run-NN/  # artefactos crudos por repetición (logs, json, pcap)
│   └── results/          # <ID>.csv (1 fila por repetición) + <ID>_summary.csv
├── notebooks/            # análisis E1-E7, B1-B6
├── docs/
│   ├── runbooks/         # un runbook por tarea y por experimento
│   ├── adr/              # decisiones (opción A/B, formato de alertas, etc.)
│   └── verifications/    # firmas de verificación cruzada
├── Makefile
└── README.md
```

### Makefile: targets canónicos

| Target | Qué hace |
|---|---|
| `make up` / `make down` | Levanta/baja el laboratorio completo (topología + VM OPNsense + playbooks) |
| `make status` | Estado de nodos, contenedores, VM y salud (usado por todos los agentes) |
| `make snapshot NAME=x` / `make restore NAME=x` | Snapshot/restore del estado completo (VM OPNsense + volúmenes clab) |
| `make test ID=TI-01` | Ejecuta el protocolo de prueba ID (10 repeticiones → CSV) |
| `make traffic PROFILE=mix DURATION=60` | Tráfico benigno con el perfil dado |
| `make attack ID=dox-http RUNS=10` | Ejecución de ataque con ground truth |
| `make run-exp ID=E1 N=10` | Ejecuta un experimento completo (protocolo → CSV) |
| `make verify ID=TI-01` | Re-ejecuta la prueba desde snapshot limpio y compara con lo almacenado |
| `make rules-snapshot` | Fija y versiona la instantánea de reglas Suricata (versión + fecha) |

---

## 2. Utilidad común: `lib/exputil.py`

Librería compartida (agente AG-0 la entrega en la Fase 0). Es la que garantiza que **todas** las pruebas cumplan la disciplina de evidencia:

```python
# API (esquema, la implementación es tarea AG0-T2)
run_repeated(exp_id="TI-01", fn=probe_fn, n=10, params={...})
# Por cada repetición i:
#   - captura env.json (git SHA, versiones, load avg, fecha UTC)
#   - ejecuta fn(i) -> dict de métricas + lista de artefactos (logs/json)
#   - escribe experiments/raw/TI-01/run-{i:02d}/... y run.csv
# Al terminar:
#   - escribe experiments/results/TI-01.csv (1 fila por repetición)
#   - escribe experiments/results/TI-01_summary.csv (mean, std, min, max, IC95% t-Student n=10)
#   - status OK/FAIL por repetición según el criterio de aceptación del protocolo
```

Reglas fijas de `exputil.py`:

- Cabecera estándar de todo CSV: `exp_id, run, param_set, ts_start_utc, ts_end_utc, duration_s, git_sha, status, <métricas específicas>`.
- Una prueba fallida **no se descarta silenciosamente**: fila con `status=FAIL` y motivo.
- Semilla aleatoria fijada y registrada en `env.json` (para k6 y generadores Python).
- Entre repeticiones: 10 s de calma (cooldown) y registro de `loadavg` antes y después **[verificar efecto en host compartido]**.
- 30 s de calentamiento excluido de las métricas en pruebas de carga.

---

## 3. Contratos entre agentes

Ficheros y esquemas que son la única interfaz entre workstreams. Los define el primer agente que los necesita, los aprueba AG-0 y quedan en `docs/adr/`.

### C1. Ground truth (produce AG-5, consumen AG-6/AG-7)

`attacks/groundtruth/<exp_id>/run-NN.csv`:

```
run, attack_run_id, category, attack_name, tool, ts_start_utc, ts_end_utc,
src_ip, dst_ip, dst_port, service, params_hash, expected_detectable, notes
```

`category` ∈ {Fuzzers, Analysis, Backdoors, DoS, Exploits, Generic, Reconnaissance, Shellcode, Worms} (taxonomía UNSW-NB15). `expected_detectable` ∈ {yes, partial, no} — declarado por diseño del ataque, no por resultado.

### C2. Descriptor de tráfico benigno (produce AG-3, consume AG-7)

`load/profiles/<nombre>.yml`: lista de flujos esperados por servicio (tipo, duración, tasa, herramientas), para que los experimentos sepan cuántos flujos legítimos debieron generarse y validar cobertura.

### C3. Features del sensor (produce AG-4)

`sensor/schemas/features_v1.parquet` + `sensor/schemas/features_v1.md`: los 43 campos NF v2 en el orden exacto del cuaderno de entrenamiento, con tipos. El extractor y el preprocesado validan contra este esquema.

### C4. Alertas Suricata normalizadas (produce AG-6, consume AG-4)

`sensor/src/suricata_feed.py` define el modelo común `Alert(sid, ts, src_ip, src_port, dst_ip, dst_port, proto, category, severity, raw)`, capaz de parsear EVE y fast.log. AG-4 correlaciona solo contra este modelo.

### C5. Cliente OPNsense (produce AG-2, consumen AG-4 y AG-6)

`opnsense/client.py`: métodos con firma estable (`kill_state(state_id, creator_id)`, `alias_add(name, ips)`, `alias_delete(name, ips)`, `shaper_apply(...)`, `ids_config(...)`). Nadie llama a la API REST de OPNsense por su cuenta.

### C6. Métricas Prometheus

Cada componente publica en su propio puerto con prefijo: `ml_sensor_*` (AG-4), `suricata_*` (AG-6), `opnsense_api_*` (AG-2), `traffic_*` (AG-3). Grafana (AG-7) solo consume estos prefijos.

---

## 4. Workstreams (asignación a agentes)

| WS | Agente | Alcance | Directorio propio |
|---|---|---|---|
| AG-0 | Coordinador | esqueleto de repo, `exputil.py`, contratos, gates, verificación cruzada | `lib/`, `tools/`, `docs/` |
| AG-1 | Infraestructura | netlab/clab + VM OPNsense (opción A/B), snapshots | `topologies/`, `tools/snapshot*` |
| AG-2 | OPNsense | Ansible + cliente API: NAT, aliases, reglas, shaper, divert-to | `ansible/`, `opnsense/` |
| AG-3 | Tráfico benigno | servicios + generadores k6/Python | `services/`, `load/` |
| AG-4 | Sensor ML | extractor, modelos, política, cliente de respuesta | `sensor/` |
| AG-5 | Ataques | scripts de ataque, ground truth, variantes evasivas | `attacks/` |
| AG-6 | Suricata/IPS | IDS/IPS en OPNsense, feed de alertas, regla canaria, instantánea | `suricata/`, parte de `ansible/` |
| AG-7 | Experimentos | runners E1-E7/B1-B6, dashboards, notebooks, informe | `experiments/`, `notebooks/` |

### 4.1 AG-0 — Coordinador y common grounds

| Tarea | Entrega | Evidencia |
|---|---|---|
| AG0-T1 | Esqueleto del repo, README, Makefile base, plantilla de runbook y de protocolo de prueba | commit inicial; `make status` corre en vacío sin error |
| AG0-T2 | `lib/exputil.py` + `tools/run_exp.py` | prueba de humo: `make test ID=SMOKE-01` (protocolo trivial de 10 repeticiones que mide duración de un sleep aleatorio fijo) produce los 3 CSV y `env.json` |
| AG0-T3 | Contratos C1-C6 (ficheros de esquema + ADR) | `docs/adr/000X-contratos.md` |
| AG0-T4 | `tools/snapshot.py` (snapshot/restore de VM + volúmenes) | runbook + prueba de ida y vuelta 10 veces (`make test ID=TI-00`: restore produce el mismo estado — checksum de config.xml y de la lista de contenedores) |
| AG0-T5 | Proceso de verificación cruzada y plantilla de firma | `docs/verifications/` con plantilla |

### 4.2 AG-1 — Infraestructura (Fase 0 y 1 del plan v5)

**Decisión previa (spike, según §6 del plan v5):** opción A (VM libvirt/external) frente a B (vrnetlab). El spike produce `docs/adr/0001-opnsense-vm.md` con la decisión y su justificación.

**Imagen fijada (ya disponible):** `~/Projects/ia/OPNsense-26.7-nano-amd64.img.bz2` (vrnetlab la exige; nano, consola serie) — SHA256 `28d5e2f37e40d87468a924e3006ef10e2ddc6de485b85333d9e3958c84d0cb9d` verificado contra el checksum oficial del mirror. RESULTADO DEL SPIKE (2026-11-22, ADR-0002): **opción B operativa** — `vrnetlab/opnsense:26.7` construida, nodo `fw` en lab-t2 como `kind: generic_vm`, bootstrap idempotente por SSH (`opnsense/bootstrap.py`), **TI-02 10/10 OK**. Config reproducible (ADR-0004, **TI-06 10/10, MD5 idéntico**). TI-04: fase IDS 10/10; **fase IPS 0/10 → B6 CANCELADO (ADR-0005)**. Pruebas 10/10 acumuladas: SMOKE-01, TI-01, TI-02, TI-03, TI-04-ids, TI-06. Pendiente: AG-3 (tráfico k6+python), AG-4 (sensor ML).

| Tarea | Entrega | Prueba (10 rep.) | CSV |
|---|---|---|---|
| AG1-T1 | Topología netlab funcional con nodos `linux` (sin OPNsense): ISP(FRR), cgnat, kali, usr_ext, servicios | TI-01: ping/tcpreplay de alcance total (matriz de conectividad) — 10 corridas de la matriz completa | `TI-01.csv`: `run, pares_ok, pares_total, duration_s` |
| AG1-T2 | OPNsense en VM según opción elegida, integrada con clab vía enlace WAN + mgmt | TI-02: reenvío end-to-end `kali→web` HTTP 200 — 10 corridas | `TI-02.csv`: `run, ok, http_status, latency_ms` |
| AG1-T3 | Dimensionado del host (~32 GB RAM), límites de CPU por nodo | TI-03: iperf3 TCP 10 s WAN→DMZ — 10 corridas | `TI-03.csv`: `run, mbps, retransmits, cpu_opnsense_pct` |
| AG1-T4 | Validación Divert (IPS) — condiciona B6: regla canaria `drop` sobre contenido marcador | TI-04: 10 corridas con y sin IPS activo: inspección real, descarte real, estabilidad de reenvío bajo 60 s de carga tras activar IPS | `TI-04.csv`: `run, mode(ids/ips), inspected, dropped, forwarding_ok_after_60s, fail_reason` |
| AG1-T5 | `make up` / `make down` / `make snapshot` completos y documentados | verificación cruzada por AG-2 | runbook + firma |

**Criterio de salida (gate G1):** TI-01..03 con 10/10 `status=OK`; TI-04 con veredicto claro (pasa/no pasa) documentado en ADR; snapshot+restore idempotente (TI-00 10/10).

### 4.3 AG-2 — OPNsense (configuración y mecanismos de respuesta)

| Tarea | Entrega | Prueba (10 rep.) | CSV |
|---|---|---|---|
| AG2-T1 | Playbooks: interfaces, NAT, DNAT, API key, anti-lockout | TI-05: re-aplicación completa desde config limpio — 10 corridas, idempotente | `TI-05.csv`: `run, ok, diff_config_xml, duration_s` |
| AG2-T2 | Reglas fijas con alias por servicio (`ml_flag_*`, `ml_honey_*`, `ml_block_*`) | TI-06: alias add/delete vía API refleja la IP en la regla — 10 corridas | `TI-06.csv`: `run, alias, action, api_latency_ms, effect_confirmed` |
| AG2-T3 | Nivel 1: `queryStates` + `delState` (camino exacto según versión **[verificar camelCase]**) | TR-01: latencia end-to-end de matar un estado; TR-02: efecto real — la conexión TCP se reinicia (curl termina con error) — 10 corridas cada una | `TR-01.csv`, `TR-02.csv`: `run, ok, api_latency_ms, connection_killed` |
| AG2-T4 | Nivel 2: Traffic Shaper con pipe + regla con origen alias | TR-03: throughput medido con/ sin limitación aplicada — 10 corridas | `TR-03.csv`: `run, mbps_limited, mbps_unlimited, rule_active` |
| AG2-T5 | Nivel 3: DNAT a honeypot con alias | TR-04: tráfico desviado llega al honeypot (comprobar en su log) — 10 corridas | `TR-04.csv`: `run, ok, honeypot_received, api_latency_ms` |
| AG2-T6 | Nivel 4: regla `block` con alias y TTL en sensor | TR-05: bloqueo efectivo y desbloqueo tras TTL — 10 corridas | `TR-05.csv`: `run, blocked_ok, unlock_after_ttl_s, collateral_cli_ok` |
| AG2-T7 | `opnsense/client.py` (contrato C5) + cobertura de los 4 niveles | suite única `make test ID=TI-07` que encadena niveles 1-4 sobre un flujo de prueba — 10 corridas | `TI-07.csv`: `run, nivel, applied_ok, latency_ms` |

**Gate G2:** TR-01..05 y TI-05..07 con ≥9/10 OK por repetición (se investiga y corrige el fallo aislado; no se re-corrige a mano fuera del runbook).

### 4.4 AG-3 — Servicios y tráfico benigno

Protocolos k6 y Python diseñados de antemano (esta es la sección de "pruebas diseñadas antes de ejecutar"). Cada generador produce su propio CSV de sesión y el runner global agrega.

| ID | Prueba | Herramienta | Condición | CSV principal |
|---|---|---|---|---|
| TT-01 | HTTP GET `web` | k6 (`load/k6/http_web.js`, `handleSummary`) | 10 VU, 60 s | `TT-01.csv`: `run, rps, p95_ms, error_rate, expected_flows` |
| TT-02 | HTTPS `web` | k6 | igual | `TT-02.csv` (idem) |
| TT-03 | SMTP+IMAP a `mail` | Python (`load/py/mail_gen.py`) | 20 buzones, 60 s | `TT-03.csv`: `run, sessions, sent, retrieved, errors` |
| TT-04 | DNS a `dns` | Python dnspython | 50 q/s, 60 s | `TT-04.csv`: `run, queries, nxdomain, latency_ms_p95` |
| TT-05 | LDAP bind+search | Python ldap3 | 10 clientes, 60 s | `TT-05.csv`: `run, binds, searches, errors` |
| TT-06 | Postgres SELECT/INSERT | Python psycopg | 10 sesiones, 60 s | `TT-06.csv`: `run, txs, p95_ms` |
| TT-07 | Samba: copia fichero 5 MB + listado | Python smbprotocol | 5 sesiones | `TT-07.csv`: `run, copies_ok, mbps` |
| TT-08 | SSH interacción comandos | Python paramiko | 5 sesiones | `TT-08.csv`: `run, sessions, cmds_ok` |
| TT-09 | **Perfil mixto** `mix.yml`: todos los anteriores + `usr_ext` detrás de CGNAT | runner global | 5 min | `TT-09.csv`: `run, total_flows, per_service_flows, nfdump_consistency` |
| TT-10 | Estabilidad del perfil mixto en el tiempo | 60 min continuo | 10 segmentos de 6 min evaluados como 10 "runs" | `TT-10.csv`: `run, flows, drops_capture, cpu_sensor_pct` |

Reglas del diseño:

- k6 exporta JSON por repetición (`handleSummary`) y `tools/run_k6.py` lo convierte en fila de CSV; semilla y vu fijadas por protocolo.
- Los flujos esperados de `mix.yml` (contrato C2) se validan contra lo que NFStream realmente contó (coherencia TT-09), porque el artículo necesita saber cuánto tráfico legítimo pasó por cada repetición.
- Cada servicio tiene su runbook de despliegue y su prueba de salud previa (`make status` incluye healthchecks).

**Gate G3:** TT-01..08 ≥9/10 OK; TT-09 con desviación < 5% entre flujos esperados y contados en 10/10 repeticiones.

### 4.5 AG-4 — Sensor ML (puede arrancar en paralelo desde el día 1)

La parte de entrenamiento no necesita el laboratorio: usa el dataset NF-UNSW-NB15-v2 y los pcaps oficiales. La parte de inferencia en vivo necesita G1.

| Tarea | Entrega | Prueba (10 rep.) | CSV |
|---|---|---|---|
| AG4-T1 | `capture.py` NFStream → 43 campos NF v2 | TE-01: reproducir features sobre pcaps UNSW-NB15 y comparar con CSV oficiales: p-value K-S por campo y MAE — 10 repeticiones (determinista; se espera varianza 0, se registra igualmente) | `TE-01.csv`: `run, pcap, fields_within_tolerance, ks_p_min, mae_max` |
| AG4-T2 | `preprocess.py` idéntico al cuaderno | TE-02: hash estable del vector de features en 10 corridas + paridad con cuaderno | `TE-02.csv`: `run, feature_hash_match` |
| AG4-T3 | Entrenamiento RF/XGB, MLP, IF, AE con semillas versionadas | TM-01: 10 semillas distintas → métricas por clase | `TM-01.csv`: `run, seed, model, recall, fpr, f1, auc` |
| AG4-T4 | `inference.py` con registro de modelos (image tag = git sha de modelos) | TM-02: latencia por flujo y throughput (flujos/s) por modelo, batch y solo — 10 corridas por modelo | `TM-02.csv`: `run, model, mode, latency_ms, flows_per_s` |
| AG4-T5 | `policy.py` niveles 0-4, modos M0-M3, verificación de IP compartida, TTL | TM-03: tests unitarios de la máquina de estados de política (pytest) + simulación de 10 secuencias de ataque sintéticas | `TM-03.csv`: `run, scenario, nivel_final, esperado, ok` |
| AG4-T6 | Integración end-to-end del sensor en el laboratorio | TM-04: flujo de ataque real detectado → nivel ordenado → acción confirmada en OPNsense, con timestamp de detección — 10 corridas | `TM-04.csv`: `run, ttfd_ms, nivel, action_confirmed` |

**Gate G4:** TE-01 con campos discriminantes dentro de tolerancia (protocolo define lista: TTL, bytes/paquetes por sentido, duración…) y `TE-02` 10/10; TM-04 ≥9/10 con TTFD registrado.

### 4.6 AG-5 — Ataques y ground truth

Descriptor `attacks.yml`: por ataque, categoría, herramienta, parámetros, marcador de inicio/fin y `expected_detectable`. Cada ejecución llama a `exputil` y escribe ground truth (contrato C1) al mismo tiempo que ataca.

| ID | Categoría UNSW-NB15 | Ataque(s) implementados | Repeticiones |
|---|---|---|---|
| TA-01 | Reconnaissance | nmap (TCP connect, SYN, UDP) | 10 por variante |
| TA-02 | Exploits | exploits públicos conocidos contra web/mail (con permiso del entorno) | 10 |
| TA-03 | DoS | slowloris + flood HTTP (hping3) acotado | 10 por variante |
| TA-04 | Backdoors | shell reversa simulada + beaconing C2 sintético | 10 |
| TA-05 | Fuzzers | fuzzing HTTP (carga personalizada, sin firma conocida) | 10 |
| TA-06 | Analysis | escaneo de vulnerabilidades (nessus-lite/nikto) | 10 |
| TA-07 | Generic | patrón genérico documentado como aproximación (plan v5 §10) | 10 |
| TA-08 | Shellcode | payload metasploit estándar en entorno aislado | 10 |
| TA-09 | Variantes evasivas | slow scan, fragmentación, cifrado (HTTPS), cambio de carga | 10 por variante |
| TA-10 | Worms | no reproducible fielmente → se documenta exclusión (plan v5) | — |

Reglas:

- Cada corrida de ataque genera **entrada en ground truth con timestamps de alta resolución** (cronómetro interno del script, no manual).
- Los ataques sobre HTTPS se marcan para el experimento B3 (visibilidad cifrada).
- Todo ataque corre con `expected_detectable` pre-declarado; el análisis compara contra eso.

**Gate G5:** ground truth de 10 corridas por categoría activa, con C1 completo y sin campos vacíos.

### 4.7 AG-6 — Suricata/IDS/IPS

| Tarea | Entrega | Prueba (10 rep.) | CSV |
|---|---|---|---|
| AG6-T1 | Activación IDS en WAN + syslog/EVE al sensor; instantánea de reglas fijada (`make rules-snapshot`) | TS-01: regla canaria dispara alerta y llega al sensor — 10 corridas, midiendo latencia evento→recepción | `TS-01.csv`: `run, alert_received, format(eve/fastlog), latency_ms` |
| AG6-T2 | Parser normalizado (contrato C4) + correlación 5-tupla+ventana | TS-02: correlación correcta en 10 corridas con tráfico mixto | `TS-02.csv`: `run, alerts, correlated, false_correlations` |
| AG6-T3 | Variante Divert (IPS) con policy `drop` (solo si TI-04 pasó) | TS-03: canario IPS descarta el paquete (no llega a destino) — 10 corridas | `TS-03.csv`: `run, dropped, delivered_to_target, listeners` |
| AG6-T4 | Bypass de gestión y allowlist | TS-04: tráfico de gestión nunca genera alerta/bloqueo — 10 corridas | `TS-04.csv`: `run, mgmt_alerts, mgmt_blocked` |

**Gate G6:** TS-01 ≥9/10 con latencia registrada; TS-03 (si aplica) 10/10.

### 4.8 AG-7 — Experimentos, dashboards y artículo

Ejecuta los experimentos E1-E7 y B1-B6 del plan v5 usando los runners y los gates anteriores. **Diseña los protocolos de cada experimento antes de ejecutarlo** (`experiments/protocols/E1.md`… `B6.md`), siguiendo la plantilla: pregunta, condición, N=10, métricas, esquema CSV, criterio de aceptación.

| ID | Pregunta (plan v5) | N | CSV principal |
|---|---|---|---|
| E1 | Degradación dataset→laboratorio sin reentrenar | 10 corridas del perfil de ataques | `E1.csv`: `run, category, recall, fpr, flows_scored` |
| E2 | Recuperación con reentrenamiento | 10 corridas | `E2.csv` (idem + `retrained`) |
| E3 | Día cero: excluir categoría y atacar con ella; aporte de no supervisados | 10 corridas por categoría excluida | `E3.csv`: `run, excluded_cat, supervised_recall, unsupervised_recall` |
| E4 | Niveles de respuesta 0/1/1+2/1-3/1-4: tiempo de contención y colateral | 10 por nivel | `E4.csv`: `run, nivel, time_to_containment_s, collateral_flows, collateral_slowed` |
| E5 | IP compartida (kali+usr_ext misma IP pública): colateral por nivel; control de bloqueo por IP solo como referencia | 10 por nivel | `E5.csv`: `run, nivel, shared_ip, collateral_usr_ext_flows, reincidente` |
| E6 | Carga creciente: latencia de inferencia, CPU/RAM, flujos perdidos | 10 por escalón de carga | `E6.csv`: `run, flows_per_s, inference_latency_ms, cpu_pct, mem_mb, dropped_flows` |
| E7 | Ablación del timeout activo | 10 por valor de timeout | `E7.csv`: `run, timeout_s, ttfd_ms, feature_quality_ks` |
| B1 | Suricata por defecto vs ML por categoría | 10 por categoría | `B1.csv`: `run, source(ml/suricata/both/none), category, detected, ttfd_ms, fps` |
| B2 | Suricata ajustado (1 ronda documentada) vs por defecto | 10 por categoría | `B2.csv` (idem + `tuned`) |
| B3 | Variantes evasivas y cifrado: qué ve cada fuente sin firma | 10 por variante | `B3.csv`: `run, variant, ml_detected, suricata_detected` |
| B4 | Modos M0-M3 con respuesta graduada | 10 por modo | `B4.csv`: `run, mode, coverage, fps, collateral, ttc_s` |
| B5 | Coste CPU/RAM a la misma tasa | 10 por fuente | `B5.csv`: `run, source, cpu_pct, mem_mb, packets_dropped` |
| B6 | IPS (firma→descarte) vs respuesta graduada; caso de firma equivocada | 10 por condición | `B6.csv`: `run, mode(ips/graduated), contained_s, collateral_flows, false_block_legit` |

Reglas de ejecución:

- Antes de cada experimento: `make snapshot NAME=pre-<ID>`; después de cada corrida: restaurar estado limpio (evita contaminación entre repeticiones).
- B6 añade snapshot específico de la VM OPNsense antes de cada corrida (modo Divert en revisión activa upstream, plan v5 §14).
- Cada experimento deja: protocolo, 3 CSV (crudo por repetición, resultados agregados, summary), notebook de análisis que lee `results/` (nunca re-procesa a mano), y enlace en `docs/reportes/`.

**Gate G7 (publicación):** todos los experimentos con sus 10 repeticiones y CSV versionados; notebook de análisis reproducible de principio a fin (`make article-figures` regenera todas las figuras desde los CSV); informe en formato Revista Telemática.

---

## 5. Diseño estadístico (común a todas las pruebas)

- **N=10 por condición.** Para condiciones múltiples (p. ej. E4 con 5 niveles), son 10 repeticiones **por nivel**.
- Reporte: media ± desviación estándar, IC95% (t-Student, n=10), mínimo y máximo — lo genera `*_summary.csv` automáticamente.
- Comparaciones entre fuentes/niveles: Mann-Whitney U si el normality test falla (Shapiro-Wilk); los notebooks lo hacen por defecto.
- Control de ruido: semilla fija, calentamiento excluido, cooldown entre repeticiones, `loadavg` registrado, snapshots limpios entre repeticiones.
- Los resultados crudos nunca se editan a mano; los agregados los produce `exputil.py`.

## 6. Orden de ejecución y dependencias

```
AG-0 (repo, exputil, contratos) ──────────────┐
AG-4 entrenamiento offline (dataset+pcaps) ───┤ paralelo desde día 1
AG-5 scripts de ataque (sin lab) ─────────────┤
AG-1 infra (G1) ──► AG-2 OPNsense (G2) ──► AG-3 tráfico (G3) ──► AG-4 integración (G4)
                                              └─► AG-6 Suricata (G6) ──► AG-7 experimentos (G7)
```

- AG-4 y AG-5 avanzan en paralelo con AG-1/AG-2/AG-3 porque su parte offline no depende del laboratorio.
- Ningún experimento (AG-7) arranca hasta que G1-G6 estén cerrados y firmados por verificación cruzada.
- Estimación total compatible con las 5-6 semanas del plan v5; el camino crítico sigue siendo AG-1→AG-2→(G3)→AG-4 integración.

## 7. Plantilla de protocolo de prueba (`experiments/protocols/_PLANTILLA.md`)

```markdown
# <ID>: <título>
## Pregunta
## Condición (qué varía y qué es fijo)
## N y repeticiones (siempre 10 por condición)
## Procedimiento (pasos exactos = runbook enlazado)
## Métricas y esquema CSV (columnas exactas)
## Criterio de aceptación (qué cuenta como OK/FAIL por repetición)
## Artefactos esperados por repetición (logs, json, pcap)
```

## 8. Riesgos operativos específicos de la ejecución por agentes

- **Deriva de contratos:** si un agente necesita cambiar C1-C6, propone ADR y lo aprueba AG-0; nunca cambia el esquema unilateralmente.
- **Evidencia "a mano":** cualquier CSV que no provenga de `exputil.py` se rechaza en la verificación cruzada.
- **Contaminación entre repeticiones:** sin snapshot/restore entre corridas, los estados residuales (aliases con IPs viejas, estados de firewall) sesgan las mediciones; el runner lo hace obligatorio.
- **Tiempo de cómputo:** E6 y TT-10 son las pruebas más largas; se planifican en ventanas dedicadas y con `make status` antes de cada repetición.
- **Ataques reales:** se ejecutan solo dentro de la topología aislada; `attacks/README.md` declara el aislamiento (redes RFC1918/documented ranges, sin salida a Internet) y cada script verifica su destino antes de disparar.

## 9. Checklist de "tarea terminada" (aplica a toda tarea de todos los agentes)

1. Código/config versionado con commit que referencia la tarea.
2. Runbook en `docs/runbooks/` con el target `make` correspondiente.
3. Protocolo de prueba en `experiments/protocols/<ID>.md` (si la tarea tiene pruebas).
4. CSV crudo + summary en `experiments/results/` con `env.json` por repetición.
5. README de su directorio actualizado (qué es, cómo se ejecuta).
6. Verificación cruzada firmada por otro agente.
