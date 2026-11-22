# ADR-0004: Configuración reproducible de OPNsense

Fecha: 2026-11-22 · Estado: aceptado · Decide: AG-2 · Referencia: plan-implementacion-agentes.md §4 (AG-2)

## Contexto

La VM de OPNsense se recrea en cada `make up` (el disco es un overlay dentro
del contenedor). La configuración debe reaplicarse de forma **determinista y
verificable** en cada despliegue. Los intentos previos (2026-11-21/22)
demostraron tres modos de fallo no evidentes:

1. Reescribir config.xml completo (ElementTree) produce XML inválido que
   OPNsense restaura silenciosamente desde su backup al boot (tres deploys
   perdidos hasta aislarlo).
2. `reboot` de FreeBSD resetea qemu sin flush → rollback del overlay UFS.
3. `configctl interface reconfigure` dice OK pero no aplica en 26.7.

## Decisión

1. **Ediciones quirúrgicas por string** sobre `/conf/config.xml`, con el XML
   resultante **validado localmente** (ElementTree) ANTES de subirlo a la VM.
   Cada bloque insertado lleva marcador y el `edit_config()` es idempotente
   (segunda ejecución = salida idéntica).
2. **Aplicación por `shutdown -r now`** (nunca `reboot` crudo).
3. **Baseline versionado**: `make up` captura el config.xml de la VM fresca a
   `opnsense/config-stock-current.xml` antes del bootstrap; TI-06 parte de ese
   baseline en cada repetición (elimina la dependencia del estado heredado).
4. **Verificación semántica post-boot** (`bootstrap.py --verify`): IPs de las
   4 interfaces, rutas estáticas, reglas pf cargadas y secciones del config.
   El resultado alimenta TI-06 (CSV).
5. La prueba **TI-06** (10 repeticiones) demuestra el ciclo completo:
   baseline → edit → reboot → estado esperado, más la idempotencia
   (re-ejecución de `edit_config` sin cambios).

## Consecuencias

- `make up` vuelve a aplicar el bootstrap automáticamente (había quedado
  desactivado durante el debugging).
- Cualquier cambio de configuración de OPNsense pasa por `edit_config()` +
  protocolo TI-06; queda prohibido editar en caliente fuera del bootstrap.
- La migración al API de OPNsense (colección ansibleguy, AG-2-T2) sustituirá
  las ediciones por string cuando se genere la API key, pero TI-06 seguirá
  siendo la puerta de reproducibilidad.
