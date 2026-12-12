# SDD ledger — plan: plan-implementacion-agentes.md

Plan fuente: plan-implementacion-agentes.md (v1) + plan-laboratorio-ml.md (v5)
Branch: plan-ejecucion-lab (desde main HEAD 589d591c)
Estado: AG-2 casi completo (contrato C5: shaper_apply, ids_config, nat_dnat, rule_block; tr05 block+TTL; ti07 suite niveles 1-4 — todos con tests GREEN). Faltan AG2-T1 (TI-05 playbooks), AG2-T3 (TR-01/TR-02 nivel 1) y TI-00 para cerrar G1/G2 del todo (requieren lab real para 10 repeticiones).

Completado esta sesión:
- AGENTS.md + ledger inicial (a18d701)
- AG0-T4: tools/snapshot.py + tests (0dab0a0, 1a92132)
- AG1-T5: tools/lab_down.py + tests (17ed347, 6649138)
- AG2-T4: shaper_apply + ids_config en client.py + tests (b6d6197)
- AG2-T5: nat_dnat + rule_block en client.py + tests (888454e)
- AG2-T6: tools/tr05.py block+TTL + tests (d218293)
- AG2-T7: tools/ti07.py suite niveles 1-4 + tests (0dc3bb3)

Pendientes:
- AG0-T5: docs/verifications/ plantilla de firma
- AG1-T?: TI-00 snapshot+restore idempotente (cerrar G1)
- AG2-T1: TI-05 playbooks re-aplicación; AG2-T3: TR-01/TR-02 nivel 1
- AG3: TT-01..TT-10 tráfico benigno (services/, load/)
- AG4: TE-01..TM-04 sensor ML (sensor/)
- AG5: TA-01..TA-10 ataques + ground truth (attacks/)
- AG6: TS-01, TS-02, TS-04 (suricata/)
- AG7: E1-E7, B1-B5 experimentos

Orden: AG-0 → AG-1 (G1) → AG-2 (G2) → AG-3 (G3) → AG-4 (G4) → AG-6 (G6) → AG-7 (G7).

Tarea en curso: AG3-TT-01 (HTTP GET web con k6)
Tareas completadas: AG0-T4, AG1-T5, AG2-T4, AG2-T5, AG2-T6, AG2-T7
