# Runbook AG-2-T1: configuración reproducible de OPNsense

- Agente responsable: AG-2
- Requiere: lab-t2 desplegado (`LAB_TOPO=lab-t2.yml make up`), baseline
  `opnsense/config-stock-current.xml` (lo genera `make up` de una VM fresca)
- Ejecución oficial: `make up` (aplica bootstrap) y `make test ID=TI-06`
- Estado: **COMPLETADO 2026-11-22 — TI-06 10/10 OK**

## Mecanismo (ADR-0004)

1. `make up` → netlab/clab recrea la VM (overlay fresco) → espera healthcheck
   → captura el config.xml de la VM fresca a `opnsense/config-stock-current.xml`.
2. `opnsense/bootstrap.py` (invocado por `make up`):
   - `edit_config()`: ediciones quirúrgicas por string sobre el baseline —
     WAN estática, OPT1 "DMZ"/OPT2 "LANLAB"/OPT3 "SENSOR", gateway GW_ISP,
     2 rutas estáticas, sección sshd, 4 reglas "allow-all" de test — con
     **validación XML local antes de subir** (el XML inválido hace que
     OPNsense restaure el último backup al boot, en silencio).
   - `shutdown -r now` (NUNCA `reboot` crudo: resetea qemu sin flush y el
     overlay UFS retrocede los writes).
   - `verify_state()`: 11 checks semánticos post-boot (4 IPs, 2 rutas,
     ping isp y web, secciones sshd/reglas/opts).
3. TI-06 (10 repeticiones): baseline → edit → reboot → verify_state +
   idempotencia (edit_config sobre su propio resultado = sin cambios).

## Resultado TI-06 (evidencia)

- 10/10 repeticiones OK; **11/11 checks por repetición**.
- **MD5 del config.xml post-boot idéntico en las 10 repeticiones**
  (configuración reproducible byte a byte).
- `edit_config` idempotente 10/10 ("config sin cambios").
- boot_wait_s: media 93.31, std 0.06 (IC95% 0.04) — arranque estable.

## Reglas para cambios futuros de configuración de OPNsense

1. Toda modificación pasa por `edit_config()` en `opnsense/bootstrap.py`
   (con marcador e idempotencia) — prohibido editar en caliente fuera de él.
2. Tras cualquier cambio: validar XML localmente y re-ejecutar TI-06.
3. La migración al API (ansibleguy, AG-2-T2) reemplazará las ediciones por
   string; TI-06 sigue siendo la puerta de reproducibilidad.

## Verificación cruzada

- [ ] Pendiente: ejecutar TI-06 desde otro agente tras `make up` limpio
  (firma en docs/verifications/TI-06-verification.md).
