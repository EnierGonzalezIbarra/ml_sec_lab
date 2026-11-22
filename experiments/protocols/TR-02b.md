# TR-02b: delState + bloqueo breve por alias — la combinación de la política

## Pregunta
¿delState + bloqueo temporal del origen por alias (la combinación que la
política graduada debe usar según el hallazgo de TR-02) corta la conexión
real?

## Condición
Descarga limitada (--limit-rate 60M, ~8.3 s para 500 MB). En t+3 s:
delState del estado + alias_add(origen) en ml_block_web. El curl debe
abortar. Tras la verificación: alias_delete (desbloqueo) y se comprueba
que el tráfico vuelve.

## N y repeticiones
10.

## Procedimiento
`make test ID=TR-02B`.

## Métricas y esquema CSV
`connection_killed, curl_exit, unblock_ok, kill_latency_ms`.

## Criterio de aceptación
OK por repetición si connection_killed=True y unblock_ok=True.

## Artefactos
`curl_output.txt` por repetición.
