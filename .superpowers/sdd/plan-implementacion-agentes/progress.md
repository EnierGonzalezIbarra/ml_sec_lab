# SDD ledger — plan: plan-implementacion-agentes.md

Plan fuente: plan-implementacion-agentes.md (v1) + plan-laboratorio-ml.md (v5)
Branch: plan-ejecucion-lab (desde main HEAD 589d591c)
Estado inicial: G1 (AG-1 infra) cerrado con veredicto TI-04 = IPS cancelado (ADR-0005). AG-0 T1-T3, AG-1 T1-T3, AG-2 T2-T3, AG-6 IDS operativo hechos.

Pre-flight: tareas pendientes identificadas (sin re-descubrir):
- AG0-T4: tools/snapshot.py (snapshot/restore VM OPNsense + volúmenes clab) — PENDIENTE (bloquea G1 y AG-1 T5)
- AG0-T5: docs/verifications/ plantilla de firma de verificación cruzada — PENDIENTE
- AG1-T5: make down / make snapshot scripts (make up ya existe) — PENDIENTE
- AG2-T4: TR-03 Traffic Shaper — PENDIENTE
- AG2-T5: TR-04 DNAT honeypot — PENDIENTE
- AG2-T6: TR-05 block + TTL — PENDIENTE
- AG2-T7: TI-07 suite niveles 1-4 encadenada — PENDIENTE
- AG3: TT-01..TT-10 tráfico benigno — TODO PENDIENTE
- AG4: TE-01..TM-04 sensor ML — TODO PENDIENTE
- AG5: TA-01..TA-10 ataques + ground truth — TODO PENDIENTE
- AG6: TS-01, TS-02, TS-04 (TS-03 cancelado con B6) — PENDIENTE
- AG7: E1-E7, B1-B5 experimentos — TODO PENDIENTE

Orden del plan: AG-0 → AG-1 (G1) → AG-2 (G2) → AG-3 (G3) → AG-4 (G4) → AG-6 (G6) → AG-7 (G7). AG-4 offline y AG-5 arrancan en paralelo.

Tarea en curso: AG0-T4 (tools/snapshot.py)
Tareas completadas: ninguna (esta sesión)
