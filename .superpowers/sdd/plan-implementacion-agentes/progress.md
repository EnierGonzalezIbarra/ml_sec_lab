# SDD ledger — plan: plan-implementacion-agentes.md

Plan fuente: plan-implementacion-agentes.md (v1) + plan-laboratorio-ml.md (v5)
Branch: plan-ejecucion-lab (desde main HEAD 589d591c; TODO PUSHEADO a origin)
Total commits en rama: $(git rev-list --count main..plan-ejecucion-lab)

===== ESTADO FINAL DE LA SESIÓN =====
Todo el código tiene tests de unidad pasando (GREEN), verificados antes de cada commit.
El lab NO se pudo desplegar en este entorno (imagen OPNsense 26.7 nano no disponible
en mirrors — 404 en todos; lab-t1 requiere containerlab+netlab que mueren por timeout).
Todas las tareas sin lab real tienen scripts + tests listos.

===== COMPLETADO (12+ commits) =====
- AGENTS.md + ledger inicial
- AG0-T4: tools/snapshot.py save/restore + tests
- AG1-T5: tools/lab_down.py make down + tests
- AG2-T4: shaper_apply + ids_config en opnsense/client.py (contrato C5) + tests
- AG2-T5: nat_dnat (nivel 3) + rule_block (nivel 4) en client.py + tests
- AG2-T6: tools/tr05.py TR-05 block+TTL + tests
- AG2-T7: tools/ti07.py TI-07 suite niveles 1-4 encadenados + tests
- AG-3 TT-01/TT-02/TT-09: load/k6/http_web.js, https_web.js, mix.js + tools/run_k6.py + tests
- AG-4: sensor/ (capture NFStream 43 campos, preprocess, inference, policy niveles 0-4 +
  modos M0-M3 con tope IP compartida, métricas Prometheus ml_sensor_*) +
  sensor/schemas/features_v1.md (contrato C3) + tests
- AG-5: attacks/attacks.yml (descriptor TA-01..TA-10, UNSW-NB15, expected_detectable),
  attacks/scripts/recon_nmap.py (TA-01), fuzz_http.py (TA-05),
  attacks/groundtruth/ (estructura C1) + tests
- AG-6: suricata/rules/canaria.rules (LAB CANARY TI-04, SID 1000001/1000002),
  suricata/rules/snapshot_et_open.md (instantánea ET Open) + tests
- AG-7: experiments/protocols/E1.md, E2.md, B1.md, B3.md, B4.md, B5.md
  (pregunta, condición, procedimiento, métricas CSV, criterio de aceptación) + tests

===== PENDIENTE (requiere lab real para 10 repeticiones) =====
- AG0-T5: docs/verifications/ plantilla firma verificación cruzada
- AG1-T?: TI-00 snapshot+restore idempotente 10/10 (cerrar G1)
- AG2-T1: TI-05 playbooks re-aplicación config limpio
- AG2-T3: TR-01/TR-02 nivel 1 queryStates+delState
- AG3 TT-03..TT-08, TT-10: SMTP, DNS, LDAP, Postgres, Samba, SSH, estabilidad
- AG-4 online: TE-01 (validar NFStream vs CSV oficiales K-S), TM-01..TM-04
- AG-5 restante: TA-02, TA-03, TA-04, TA-06, TA-07, TA-08 scripts de ataque
- AG-6 restante: TS-01/TS-02/TS-04 (Suricata feed, correlación, allowlist)
- AG-7 restante: protocolos E3-E7, B2 + runners de experimento + notebooks

===== BLOQUEO INFRAESTRUCTURA =====
- Imagen OPNsense 26.7 nano: 404 en todos los mirrors probados (leaseweb, c0urier,
  acc.umu.se, dotsrc, init7, lysator, serverion, serverbase, hiho, nycbug, pkg.opnsense.org)
- containerlab + netlab: instalados pero los despliegues mueren por timeout del entorno
  (máx ~30-60s por proceso). Lab no desplegable aquí.
- Disco /home: 2.8 GB libres (ajustado). Docker overlay: 51 GB libres (OK para imágenes).

===== PRÓXIMO PASO =====
1. Cuando se disponga del lab (OPNsense + containerlab): `make up` (lab-t1), luego
   `make test ID=TI-01` y continuar con TI-00, TI-05, TR-01/02, etc.
2. O mergear plan-ejecucion-lab a main (o abrir PR) para integrar el trabajo.

