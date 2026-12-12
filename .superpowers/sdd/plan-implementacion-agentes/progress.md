# SDD ledger — plan: plan-implementacion-agentes.md

Plan fuente: plan-implementacion-agentes.md (v1) + plan-laboratorio-ml.md (v5)
Branch: plan-ejecucion-lab (desde main HEAD 589d591c; todo pusheado a origin)
Estado: AG-0/AG-1/AG-2 hechos (tests GREEN, sin lab real). AG-3 iniciado (TT-01).
Muchas tareas requieren el lab desplegado (OPNsense + containerlab con sudo) para
las 10 repeticiones reales; se dejaron scripts + tests de unidad listos.

===== COMPLETADO (commits en rama plan-ejecucion-lab) =====
- AGENTS.md + ledger inicial (a18d701)
- AG0-T4: tools/snapshot.py save/restore + tests (0dab0a0, 1a92132)
- AG1-T5: tools/lab_down.py make down + tests (17ed347, 6649138)
- AG2-T4: shaper_apply + ids_config en opnsense/client.py + tests (b6d6197)
- AG2-T5: nat_dnat + rule_block en opnsense/client.py + tests (888454e)
- AG2-T6: tools/tr05.py TR-05 block+TTL + tests (d218293)
- AG2-T7: tools/ti07.py TI-07 suite niveles 1-4 + tests (0dc3bb3)
- AG-3 TT-01: load/k6/http_web.js + tools/run_k6.py + tests (cc11998)

===== PENDIENTE (requiere lab real para 10 repeticiones) =====
- AG0-T5: docs/verifications/ plantilla firma verificación cruzada
- AG1-T?: TI-00 snapshot+restore idempotente 10/10 (cerrar G1)
- AG2-T1: TI-05 playbooks re-aplicación config limpio
- AG2-T3: TR-01/TR-02 nivel 1 queryStates+delState
- AG3 TT-02..TT-10: HTTPS, SMTP, DNS, LDAP, Postgres, Samba, SSH, mix, estabilidad
- AG4: TE-01..TM-04 sensor ML (sensor/: capture, preprocess, inference, policy)
- AG5: TA-01..TA-10 ataques + ground truth (attacks/)
- AG6: TS-01/TS-02/TS-04 Suricata (suricata/); TS-03 IPS cancelado (ADR-0005)
- AG7: protocolos + experimentos E1-E7, B1-B5 (experiments/, notebooks/)

===== ARCHIVOS NUEVOS EN ESTA RAMA (no en main aún) =====
AGENTS.md, .superpowers/sdd/..., tools/snapshot.py, tools/tests/test_snapshot.py,
tools/lab_down.py, tools/tests/test_lab_down.py, opnsense/client.py (+shaper_apply,
ids_config, nat_dnat, rule_block), opnsense/test_client.py,
opnsense/test_client_nat.py, tools/tr05.py, tools/tests/test_tr05.py,
tools/ti07.py, tools/tests/test_ti07.py, load/k6/http_web.js, tools/run_k6.py,
tools/tests/test_run_k6.py

===== PRÓXIMO PASO SUGERIDO =====
1. Hacer merge de plan-ejecucion-lab a main (o PR) si se quiere integrar.
2. Elegir siguiente bloqueo: AG-3 (TT-02..TT-10), AG-4 (sensor ML), AG-5 (ataques),
   AG-6 (Suricata), o AG-7 (experimentos E1-E7/B1-B5).
3. Las pruebas con 10 repeticiones reales necesitan `make up` (lab desplegado,
   sudo + containerlab) y OPNsense con API key configurada.

