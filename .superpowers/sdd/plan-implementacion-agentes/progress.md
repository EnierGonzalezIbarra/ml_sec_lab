# SDD ledger — plan: plan-implementacion-agentes.md

Plan fuente: plan-implementacion-agentes.md (v1) + plan-laboratorio-ml.md (v5)
Branch: plan-ejecucion-lab (desde main HEAD 589d591c)
Estado: G1 casi cerrado (TI-01, TI-02, TI-03, TI-04 veredicto IPS cancelado ADR-0005, AG0-T4 snapshot.py, AG1-T5 lab_down.py hechos). Falta TI-00 (snapshot+restore idempotente 10/10) para cerrar G1 del todo.

Completado esta sesión:
- AGENTS.md + ledger inicial (commit a18d701)
- AG0-T4: tools/snapshot.py save/restore + tests (commits 0dab0a0, 1a92132)
- AG1-T5: tools/lab_down.py make down + tests (commits 17ed347, 6649138)
- AG2-T4 (contrato C5): shaper_apply + ids_config en opnsense/client.py + tests (commit b6d6197)

Pendientes:
- AG0-T5: docs/verifications/ plantilla de firma de verificación cruzada
- AG1-T?: TI-00 snapshot+restore idempotente (cerrar G1)
- AG2-T5: TR-04 DNAT honeypot (necesita nat_dnat en client.py)
- AG2-T6: TR-05 block + TTL (necesita rule_block en client.py)
- AG2-T7: TI-07 suite niveles 1-4
- AG3: TT-01..TT-10 tráfico benigno
- AG4: TE-01..TM-04 sensor ML
- AG5: TA-01..TA-10 ataques + ground truth
- AG6: TS-01, TS-02, TS-04
- AG7: E1-E7, B1-B5 experimentos

Orden: AG-0 → AG-1 (G1) → AG-2 (G2) → AG-3 (G3) → AG-4 (G4) → AG-6 (G6) → AG-7 (G7).

Tarea en curso: AG2-T5 (TR-04 DNAT honeypot → nat_dnat en client.py)
Tareas completadas: AG0-T4, AG1-T5, AG2-T4
