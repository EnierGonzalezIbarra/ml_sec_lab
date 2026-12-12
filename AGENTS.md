# AGENTS.md — instrucciones para agentes OpenCode

Repo: laboratorio OPNsense + sensor ML (netlab/containerlab, pruebas de red con disciplina de evidencia).
**Regla de oro:** ningún procedimiento oficial fuera del Makefile. Si un target falta o falla, no inventes atajos: actualiza el Makefile o reporta.

## Planes de referencia (fuente de diseño)

- `plan-laboratorio-ml.md` (v5): diseño del lab — Suricata IDS en WAN como línea base, sensor ML sidecar con NFStream, OPNsense 26.7 fija, respuesta graduada sin bloqueo por IP, experimentos B1-B6.
- `plan-implementacion-agentes.md` (v1): ejecución por agentes — principios de operación, organización del repo y targets canónicos del Makefile.

## Comandos canónicos

| Qué | Comando |
|-----|---------|
| Dependencias (una vez) | `make venv` (`.venv` con `requirements.txt`) |
| Salud del entorno | `make status` |
| Una prueba, 10 rep → CSV | `make test ID=SMOKE-01` |
| N repeticiones custom | `make run-exp ID=TI-01 N=5` |
| Desplegar lab | `make up` (requiere `sudo`) |
| Bajar lab | `make down` *(sin script aún: `sudo .venv/bin/netlab down`)* |
| Imágenes custom | `make images` (`lab-kali`, `lab-sensor`, `lab-db`) |
| Snapshot | `make snapshot NAME=pre-E1` *(sin script aún)* |
| Verificación cruzada | `make verify ID=X` *(sin script aún)* |

Targets planificados en `plan-implementacion-agentes.md` que **no existen aún** en el Makefile: `make traffic`, `make attack`, `make restore`. No los invoques como si existieran.

## Escribir / ejecutar pruebas

- Cada prueba vive en `tools/tests/<id_en_minúsculas>.py` (SMOKE-01 → `smoke01.py`); `tools/run_exp.py ID` la carga por ID.
- Contrato del test: `METRICS_FIELDS`, `PARAMS` (opcional), `status_fn(metrics)` (opcional), `run(run_idx, ctx) -> (metrics, artifacts)`. `ctx["_rng"]` es `random.Random(seed + run)` semillado; `ctx["_run_dir"]` es el `Path` de artefactos de esa repetición.
- Cooldown por defecto 10 s entre repeticiones; SMOKE-01 usa 1 s.
- `lib/exputil.py` genera por repetición `env.json` + `run.csv`, guarda artefactos en `experiments/raw/<ID>/run-NN/`, y agrega `experiments/results/<ID>.csv` + `<ID>_summary.csv` (media/std/min/max/IC95%). **Nunca edites CSV crudos a mano.**
- Leer resultados: `from lib import exputil; exputil.load_results("ID")`.

## Despliegue de red (pruebas que lo necesiten)

- `make up` despliega la topología (netlab → containerlab), activa `ip_forward`, instala `iproute2`/ping en nodos debian, pone rutas estáticas y bootstrapea OPNsense (nodo `fw`). Usa `sudo -n`.
- Notas clave: imagen `kalilinux/kali-rolling` (no `kalilinux/rolling`); clab usa puentes del host — IPs de lab se leen con `docker exec <c> ip -4 addr show` (busybox no da JSON en `ip`); excluir `192.168.121.0/24` (gestión); `netlab down` no acepta la topología como argumento; si `netlab up` muere a medias, borrar `netlab.lock` y reintentar.
- Nunca tocar contenedores `sdn-*` del host (pertenecen a otro proyecto).

## Arquitectura y datos (ver plan v5)

```
kali/usr_ext ─ cgnat (masquerade) ─ isp(FRR) ─ WAN ─ OPNsense (IDS en WAN) ─ DMZ/LAN
                              WAN espejo (tc mirred en host) ── sensor (NFStream → modelos)
```
- Dataset: **NF-UNSW-NB15-v2** solo. Se eliminan identificadores (IPs, puertos origen) y etiqueta antes de entrenar; el sensor reproduce los 43 campos NetFlow v2 con NFStream.
- Suricata es detector de referencia, no fuente de features: eventos `flow` (paquetes/bytes por sentido, duración, estado, cierre, banderas TCP).
- Mismo punto de observación para ambos: Suricata y el sensor ven el espejo de la WAN antes del filtrado/NAT.
- Modo IDS como base; IPS (Divert) es variante experimental B6, condicionada a validación en Fase 0 (frágil en 26.x, ver plan v5 §3.4 y ADR-0005).
- Respuesta sin bloqueo por IP: actuar sobre flujo/par (origen, servicio), graduar por confianza y reincidencia.

## Entorno

- Host: Arch, 7.6 GiB RAM, 46 GB disco. RAM limitada: límites de memoria por contenedor; perfiles de carga menores si hace falta (registrar en `env.json`).
- OPNsense imagen **26.7 vga amd64** (`OPNsense-26.7-vga-amd64.img.bz2`), SHA256 `d975ed876e0650f6a5bf30b2e97218c5eaa370bef6597b19f43e22c1b950d3fc` verificada contra el mirror (2026-11-20).

## Qué no commit

`.venv/`, `__pycache__/`, `*.pyc`, `experiments/raw/`, `*.img`, `*.qcow2`, `*.iso`, `*.bz2`, `*.pcap`, `clab.yml`, `hosts.yml`, `ansible.cfg`, `netlab/` (ver `.gitignore`).

## Principios de operación (plan v1)

1. Evidencia ante todo: tarea terminada cuando existe runbook reproducible, script con 10 repeticiones, CSV crudo + agregado, y commit que lo enlaza.
2. Todo pasa por `make`; ningún comando suelto como receta oficial.
3. Protocolo en `experiments/protocols/<ID>.md` **antes** de escribir el script.
4. Cada corrida captura `env.json` (git SHA, versiones, load avg, fecha UTC).
5. Verificación cruzada: otro agente re-ejecuta desde snapshot limpio y firma `docs/verifications/<ID>-verification.md`; nadie verifica lo propio.
6. Fronteras: cada agente escribe solo en su directorio y se comunica por contratos (esquemas, endpoints, targets `make`).

## Docs de referencia

- `docs/adr/`: ADR-0001 (contratos), ADR-0002 (OPNsense vm vrnetlab), ADR-0003 (imágenes), ADR-0004 (config reproducible), ADR-0005 (TI-04 Divert).
- `docs/runbooks/`: AG1-T1, AG1-T2, AG-2-T1, AG-6-T1, plantilla.
- `docs/verifications/`: firmas de verificación cruzada.
- `experiments/protocols/<ID>.md`: protocolo previo obligatorio de cada prueba.
