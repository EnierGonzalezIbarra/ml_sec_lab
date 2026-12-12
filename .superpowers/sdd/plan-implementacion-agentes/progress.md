# SDD ledger — plan: plan-implementacion-agentes.md

Plan fuente: plan-implementacion-agentes.md (v1) + plan-laboratorio-ml.md (v5)
Branch: plan-ejecucion-lab (desde main HEAD 589d591c; todo pusheado a origin)
Estado: AG-0/AG-1/AG-2 hechos (tests GREEN, sin lab real). AG-3 iniciado (TT-01, TT-02, TT-09). AG-4 hecho (sensor ML offline). AG-5 en curso.
Muchas tareas requieren el lab desplegado para 10 repeticiones reales.

===== COMPLETADO =====
- AGENTS.md + ledger inicial (a18d701)
- AG0-T4: tools/snapshot.py + tests (0dab0a0, 1a92132)
- AG1-T5: tools/lab_down.py + tests (17ed347, 6649138)
- AG2-T4: shaper_apply + ids_config en client.py + tests (b6d6197)
- AG2-T5: nat_dnat + rule_block en client.py + tests (888454e)
- AG2-T6: tools/tr05.py block+TTL + tests (d218293)
- AG2-T7: tools/ti07.py suite niveles 1-4 + tests (0dc3bb3)
- AG-3 TT-01/TT-02/TT-09: load/k6/http_web.js, https_web.js, mix.js + run_k6.py + tests (cc11998, d8dfa53)
- AG-4: sensor/ (capture, preprocess, inference, policy, metrics) + schemas/features_v1.md + tests (e705428)

===== PENDIENTE =====
- AG0-T5: docs/verifications/ plantilla firma verificación cruzada
- AG1-T?: TI-00 snapshot+restore idempotente 10/10 (cerrar G1)
- AG2-T1: TI-05 playbooks re-aplicación config limpio
- AG2-T3: TR-01/TR-02 nivel 1 queryStates+delState
- AG3 TT-03..TT-08, TT-10: SMTP, DNS, LDAP, Postgres, Samba, SSH, estabilidad
- AG5: TA-01..TA-10 ataques + ground truth (attacks/)
- AG6: TS-01/TS-02/TS-04 Suricata (suricata/); TS-03 IPS cancelado (ADR-0005)
- AG7: protocolos + experimentos E1-E7, B1-B5 (experiments/, notebooks/)

===== BLOQUEO =====
Lab no desplegable en este entorno: imagen OPNsense 26.7 nano no disponible en mirrors (404 en todos). lab-t1 (fwstub) requiere containerlab + netlab que mueren por timeout del entorno. Se dejó trabajo listo para cuando se disponga del lab.

Tarea en curso: AG5 (ataques + ground truth)
Tareas completadas: AG0-T4, AG1-T5, AG2-T4, AG2-T5, AG2-T6, AG2-T7, AG3-TT-01/02/09, AG4
