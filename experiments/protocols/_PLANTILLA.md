# <ID>: <título>

## Pregunta
(¿qué se quiere saber?)

## Condición
(qué varía y qué es fijo: perfil, versiones, red)

## N y repeticiones
Siempre 10 repeticiones **por condición**.

## Procedimiento
Pasos exactos (o referencia al runbook `docs/runbooks/<ID>.md`). Debe poder
ejecutarse con `make test ID=<ID>` sin intervención manual.

## Métricas y esquema CSV
Cabecera completa de `experiments/results/<ID>.csv` (tras las columnas
estándar: exp_id, run, param_set, ts_start_utc, ts_end_utc, duration_s,
git_sha, status).

## Criterio de aceptación
Qué cuenta como OK y qué como FAIL **por repetición**.

## Artefactos esperados por repetición
Logs, JSON, pcaps — ubicación: `experiments/raw/<ID>/run-NN/`.
