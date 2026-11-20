# Runbook AG1-T1: esqueleto de red + TI-01

- Agente responsable: AG-1
- Requiere: docker OK, containerlab + netlab instalados (venv)
- Ejecución oficial: `make up` y después `make test ID=TI-01`
- Estado: **COMPLETADO 2026-11-20 — TI-01 10/10 OK**

## Procedimiento

1. `cd ~/Projects/ia/lab && make venv` — dependencias (una vez).
2. `make up` — despliega `topologies/lab-t1.yml` (netlab → containerlab) y aplica:
   - `net.ipv4.ip_forward=1` en cgnat, fwstub e isp
   - `iputils-ping` + `iproute2` en kali, sensor y db (imágenes debian mínimas)
   - rutas estáticas en hosts de una sola interfaz de lab (kali, usr_ext, sensor,
     web, dns, db, cli1, cli2) y en isp vía vtysh — ver `STATIC_ROUTES` en
     `tools/lab_up.py` con la nota sobre determinismo de la asignación
3. `make test ID=TI-01` — 10 repeticiones de la matriz (10 pares).

## Verificación

- `experiments/results/TI-01.csv`: 10 filas `status=OK`, `pairs_ok=10`.
- `experiments/results/TI-01_summary.csv`: n_ok=10.
- `docker ps --filter label=clab-node-name` muestra 11 contenedores.

## Lecciones aprendidas (2026-11-20)

1. `kalilinux/rolling` NO existe en Docker Hub → `kalilinux/kali-rolling`.
   (Causa del primer deploy colgado: clab reintentando una imagen inexistente.)
2. TODO enlace necesita `pool` explícito: los enlaces sin pool roban subredes de
   otras pools (el enlace fwstub-sensor tomó 10.10.0.32/28 de `lan`).
3. clab usa puentes del host (veth), no redes docker: la única red visible con
   `docker inspect` es `netlab_mgmt`. Las IPs de lab se leen con
   `docker exec <c> ip -4 addr show` (el `-j` de busybox/alpine no emite JSON).
4. `role: router` NO es válido para el dispositivo `linux` en netlab 26.11
   (solo host/bridge). Las estáticas de los hosts de una interfaz van por
   `lab_up.py`; las del isp (frr) por `vtysh -c` (sin `-c` abre sesión
   interactiva y cuelga el `docker exec`).
5. Los hosts de una sola interfaz de lab (kali, usr_ext, sensor, y los de
   servicio) no tienen rutas de retorno: sin estáticas, responden por gestión.
   El test TI-01 lo detectó (pares enrutados en FAIL).
6. `netlab down` NO acepta la topología como argumento (a diferencia de `up`).
7. Si un `netlab up` muere a medias: borrar `netlab.lock` y reintentar.
8. Los contenedores `sdn-*` del host pertenecen a otro proyecto del usuario:
   nunca tocarlos.

## Verificación cruzada

- [ ] Pendiente: re-ejecutar desde snapshot limpio (agente distinto, firma en
  `docs/verifications/TI-01-verification.md`).
