# SMOKE-01: prueba de humo de la infraestructura de evidencia

## Pregunta
¿La cadena exputil→CSV→summary produce evidencia reproducible y válida?

## Condición
Fixed: semilla base 20261120, sleep pseudoaleatorio determinista 50-100 ms
por repetición (random.Random(seed+run)). Nada externo.

## N y repeticiones
10.

## Procedimiento
`make test ID=SMOKE-01` (tools/run_exp.py → tools/tests/smoke01.py).

## Métricas y esquema CSV
`planned_s, duration_s_repro, drift_ms` (tras las columnas estándar).

## Criterio de aceptación
OK por repetición si |drift_ms| ≤ 50. 10/10 OK = cadena de evidencia validada.

## Artefactos esperados por repetición
`experiments/raw/SMOKE-01/run-NN/env.json` y `run.csv`; agregados en
`experiments/results/SMOKE-01.csv` y `SMOKE-01_summary.csv`.
