# Plan v5: laboratorio OPNsense + sensor ML en contenedor + Suricata como línea base

Basado en el artículo de la tarea final (detección de anomalías con ML/DL) y en la tesis de Aisida (2024) sobre detección de ataques de día cero.

Este plan incorpora lo verificado en la documentación de netlab, containerlab, OPNsense y Suricata. Lo que no pude verificar está marcado como **[verificar]** y se agrupa en la sección 13.

Revisión v5 (2026-11-16): investigada la viabilidad del modo IPS de OPNsense en máquina virtual. Conclusión: es posible mediante el modo **Divert (IPS)**, que no depende de netmap; el modo Netmap (IPS) sobre virtio tiene regresiones abiertas en la serie 26.x. El IPS se incorpora como variante experimental (B6) tras una validación en la Fase 0. Detalle en 3.4, 9 y 11.

## 1. Cambios respecto a v3

| Tema | v3 | v4 (este documento) |
|---|---|---|
| Baseline | Suricata mencionado como idea | **Suricata integrado en OPNsense (modo IDS)** como línea base formal, con experimentos B1-B5 |
| Respuesta nivel 1 | Matar estados del 5-tupla con `kill_states` | `kill_states` filtra por IP, así que se usa **`queryStates` + `delState/{stateid}/{creatorid}`** para borrar un solo estado |
| Respuesta nivel 2 | `max-src-conn-rate` | **No se usa**: va ligado a la tabla `virusprot`, que bloquea toda la IP. Se usa Traffic Shaper con regla cuyo origen es un alias |
| Reglas en caliente | El sensor creaba reglas | **Reglas fijas creadas con Ansible; el sensor solo añade y quita IPs de aliases** |
| OPNsense en netlab | Asumido | Se usa `device: unknown`; libvirt está en retirada, así que se hace una **prueba previa (spike)** con alternativa de respaldo |
| Modo IPS | Descartado por considerar que exige adaptadores físicos con netmap | **Corregido**: solo el modo Netmap (IPS) depende de netmap; el modo **Divert (IPS)** funciona en VM vía reglas pf `divert-to`. Se valida en la Fase 0 y se añade el experimento **B6** (IPS frente a respuesta graduada). Netmap (IPS) sobre virtio tiene regresiones abiertas en 26.x, así que no se usa |
| Formato de alertas | Solo fast.log por syslog | La documentación confirma la opción **"Enable eve syslog output"** (EVE JSON por syslog); se evalúa EVE como formato preferente en la Fase 4b |

## 2. Objetivo

Simular una red empresarial con servicios telemáticos detrás de OPNsense, con un atacante externo. Dos mecanismos de detección observan el mismo tráfico:

- **Suricata** (firmas), integrado en OPNsense en modo IDS: es la línea base.
- **Sensor ML** (modelos del artículo), en un contenedor sidecar.

El laboratorio mide cómo se complementan, y qué respuesta graduada (sin bloqueo por IP) puede ordenarse a OPNsense con cada fuente o con ambas.

## 3. Decisiones de diseño

**3.1 Dataset y features.** Solo NF-UNSW-NB15-v2. Se eliminan identificadores (IPs, puertos origen) y la etiqueta antes de entrenar. El sensor usa NFStream para reproducir los 43 campos NetFlow v2.

**3.2 Suricata es un detector de referencia, no una fuente de features.** Sus eventos `flow` traen paquetes y bytes por sentido, duración, estado, motivo de cierre y banderas TCP. En su documentación no vi TTL mínimo ni máximo, retransmisiones ni histogramas de tamaño de paquete, que en NF-UNSW-NB15-v2 son de los campos más discriminantes según el análisis K-S de la tesis. Por eso los modelos siguen alimentándose con NFStream.

**3.3 Mismo punto de observación para ambos.** Suricata se activa en la interfaz **WAN** de OPNsense en modo **IDS** (solo alerta). El sensor ML recibe el espejo de la WAN. Así ambos ven el mismo tráfico, antes del filtrado y de NAT, incluidos los intentos que luego se bloqueen.

**3.4 Modo IDS como base; IPS como variante experimental (B6).** Investigación (2026-11): OPNsense ofrece tres modos de captura — **PCAP live (IDS)**, **Netmap (IPS)** y **Divert (IPS)** —. La suposición de la v4 era incorrecta: el requisito de netmap solo aplica al modo Netmap. El modo **Divert (IPS)** redirige los paquetes al motor con reglas pf `divert-to` y funciona en VM virtio. No obstante:

- En la serie 26.x hay reportes de Divert (IPS) que arranca sin inspeccionar nada (issue core#10097, cerrado sin arreglo): ocurre si no existen las reglas `divert-to`, si las reglas rápidas del anti-lockout se evalúan antes, o por el `reply-to` automático en interfaces con gateway. Es configurable, pero frágil y poco documentado.
- El modo Netmap (IPS) sobre virtio en 26.7 puede congelar el reenvío del firewall (issue src#324, abierto, sin arreglo). Como todo el tráfico del laboratorio pasa por OPNsense, ese modo se descarta.
- La propia documentación advierte que en WAN con IPS se descartarían paquetes que el firewall también descartaría, y que se ven direcciones tras NAT.

Por eso la comparación principal (B1-B5) sigue en **IDS**: la respuesta la ordena la política del sensor y no el motor de firmas, y así el espejo de la WAN es un punto de observación pasivo. El IPS se incorpora como variante en el experimento **B6**, condicionado a que la Fase 0 confirme que el Divert (IPS) inspecciona y descarta en la VM elegida. Si la validación falla, se documenta como limitación, como en la v4.

**3.5 Se clasifican flujos, no paquetes.** Los primeros paquetes del ataque pasan. Se mide el tiempo hasta la primera detección de cada fuente.

**3.6 Respuesta sin bloqueo por IP.** Se mantiene el principio de la v2: actuar sobre el flujo o el par (origen, servicio), graduar según confianza y reincidencia, y usar identidad L7 o VPN donde exista.

**3.7 Versiones fijas.** Imagen de OPNsense fijada: **26.7 vga amd64** (`OPNsense-26.7-vga-amd64.img.bz2`, SHA256 `d975ed876e0650f6a5bf30b2e97218c5eaa370bef6597b19f43e22c1b950d3fc`, verificada contra el fichero oficial de checksums del mirror el 2026-11-20; copia local en `~/Projects/ia/`). La serie 26.7 es exactamente la afectada por los issues de IPS documentados en 3.4 (src#324 en 26.7.1, core#10097 en 26.7.1), así que la validación del Divert (IPS) de la Fase 0 es **obligatoria** para B6, no opcional. Se fija también la instantánea del conjunto de reglas de Suricata, con su fecha.

## 4. Arquitectura

```
 kali ─┐
       ├─ cgnat (masquerade) ─ isp(FRR) ─ WAN ─┌──────────────────────────┐
 usr_ext┘   (IP pública compartida)            │        OPNsense          │── DMZ: web, mail, dns, honeypot
                                               │  firewall + NAT          │── LAN: ldap, db, files, clientes
                                               │  Suricata (IDS, en WAN)  │
                                               └───┬──────────────┬───────┘
                       espejo de WAN ──────────────┘              └─ mgmt ── sensor (contenedor)
                       (host: tc mirred)                                      NFStream → modelos
                                                                              recibe alertas Suricata (syslog)
                                                                              política → API OPNsense
```

Flujos de datos hacia el sensor:
1. **Tráfico espejado de la WAN**: NFStream extrae los flujos para los modelos.
2. **Alertas de Suricata**: OPNsense las envía por syslog al sensor, mediante un destino de registro (System ‣ Settings ‣ Logging / Targets, con filtro de aplicación `suricata`). OPNsense ofrece dos formatos por syslog: el clásico `fast.log` y **"Enable eve syslog output"** (EVE JSON, nivel info). EVE aporta más campos (clasificación, severity, ids de firma, metadatos de flujo), así que es el formato preferente si en la versión fijada llega completo al syslog; `fast.log` queda como respaldo. En ambos casos basta para cruzar con los flujos por 5-tupla y ventana de tiempo. Nota de la documentación: los logs de *drop* solo van al registrador interno de OPNsense, no al syslog; si se usa la variante IPS (B6), las caídas se leen de la pestaña Alerts o de los archivos locales.
3. **Órdenes del sensor a OPNsense**: API REST con clave y secreto.

Suricata también puede guardar su registro en formato EVE (la documentación lo enlaza), pero no verifiqué cómo se expone desde OPNsense; por eso el syslog es el camino base.

## 5. Contenedor del sensor

Imagen construida con el laboratorio (`Dockerfile` versionado). Módulos:

```
sensor/src/
├── capture.py        # NFStream → campos NF v2
├── preprocess.py     # idéntico al cuaderno de entrenamiento
├── inference.py      # RF/XGB, MLP, Isolation Forest, Autoencoder
├── suricata_feed.py  # receptor syslog + parser de alertas fast.log
├── correlate.py      # une alertas y flujos (5-tupla + ventana)
├── policy.py         # niveles 0-4, modos M0-M3, verificación de IP compartida
├── opnsense.py       # cliente API (aliases, estados, TTL)
└── metrics.py        # Prometheus + log de decisiones
```

- Capacidades: `privileged: false` más `cap-add: [NET_RAW, NET_ADMIN]`, y límites `cpu` y `memory`. Containerlab los soporta, pero netlab no los pasa por defecto: hay que habilitarlos en `defaults.providers.clab.attributes.node._keys` (valida con `netlab create`). Containerlab ejecuta los contenedores en modo privilegiado por defecto.
- Puerto de escucha para syslog (UDP o TCP 514) en la red de gestión.
- Versiones exactas de `scikit-learn`, `xgboost` y `torch` iguales a las del entrenamiento.
- Etiqueta de imagen: `ids-sensor:<git-sha>`.

## 6. OPNsense en netlab: prueba previa (Fase 0)

Hallazgos verificados:
- OPNsense **no está** entre los dispositivos soportados de netlab. Se usa `device: unknown`, y netlab no configura esos nodos: toda su configuración va por Ansible y API.
- El provider **libvirt está en retirada** (solo correcciones, sin funciones nuevas). El proyecto se centra en `clab` y recomienda vrnetlab para las VM.
- No existe imagen oficial de OPNsense para contenedor. La vía en contenedor sería una VM empaquetada con el **fork de vrnetlab de containerlab** (el vrnetlab original no sirve). Containerlab lista un `kind: freebsd` entre las plataformas VM, pero OPNsense no figura.

Prueba previa de 1-2 días, con criterio de salida claro:

| Opción | Cómo | Si funciona |
|---|---|---|
| A. VM aparte | OPNsense como VM libvirt, o provider `external` | Válida desde el primer día; el resto del laboratorio va en `clab` |
| B. vrnetlab | Construir una imagen desde un disco de VM de OPNsense con el build de FreeBSD **[verificar]** | Todo el laboratorio en `clab`, sin libvirt |

**RESULTADO (2026-11-22): opción B elegida y operativa.** La receta oficial
[`opnsense/` de hellt/vrnetlab](https://github.com/hellt/vrnetlab/tree/master/opnsense)
construye `vrnetlab/opnsense:26.7` desde la imagen nano 26.7 (checksum
verificado); el nodo `fw` entra en la topología netlab como
`device: unknown` + `clab: {kind: generic_vm}`. Todo el laboratorio vive en
containerlab/Docker. La configuración de OPNsense (interfaces, reglas, sshd)
la aplica `lab/opnsense/bootstrap.py` por SSH de forma idempotente — lecciones
críticas en `lab/docs/runbooks/AG1-T2.md` (no tocar `lan`/vtnet0; `shutdown -r`,
nunca `reboot`; no reescribir config.xml con ElementTree). TI-02 (reenvío
end-to-end kali→web a través del firewall): 10/10 OK.

Quedan de la Fase 0: TI-03 (throughput) y TI-04 (validación Divert IPS, tras
configurar Suricata — AG-6).

Prueba adicional (medio día, condiciona B6): con la opción elegida, habilitar **Divert (IPS)** sobre la WAN con una regla canaria de ET Open en acción `drop` (por ejemplo, una firma que `kali` puede provocar de forma controlada) y verificar que: (a) Suricata inspecciona tráfico (no el fallo silencioso de core#10097), (b) el paquete se descarta de verdad, (c) las reglas rápidas del anti-lockout no se evalúan antes que las `divert-to` y (d) el reenvío se mantiene estable durante una carga sostenida. Si algo falla, B6 se ejecuta con IDS y se documenta.

## 7. Topología netlab (borrador, validar con `netlab create`)

```yaml
defaults.device: linux
provider: clab

addressing:
  wan:  {ipv4: 203.0.113.0/24}
  dmz:  {ipv4: 172.16.10.0/24}
  lan:  {ipv4: 10.10.0.0/24}
  ext:  {ipv4: 198.51.100.0/24}

defaults.providers.clab.attributes.node._keys:
  cpu:
  memory:
  privileged:
  cap-add:

nodes:
  isp:      {device: frr}
  cgnat:    {device: linux}
  kali:     {device: linux, image: kalilinux/rolling}
  usr_ext:  {device: linux}
  fw:       {device: unknown, image: opnsense-vrnetlab:26.x, clab: {kind: freebsd}}   # opción B; con la opción A va en libvirt/external
  sensor:   {device: linux, image: ids-sensor:latest,
             clab: {privileged: false, cap-add: [NET_RAW, NET_ADMIN], cpu: 2, memory: 4gb}}
  web:      {device: linux, image: nginx:alpine}
  mail:     {device: linux, image: mailserver/docker-mailserver}
  dns:      {device: linux, image: internetsystemsconsortium/bind9}
  honeypot: {device: linux}
  ldap:     {device: linux, image: osixia/openldap}
  db:       {device: linux, image: postgres:16}
  files:    {device: linux, image: dperson/samba}
  cli1:     {device: linux}
  cli2:     {device: linux}

links:
- {cgnat: , kali: , usr_ext: , pool: ext}
- {cgnat: , isp: }
- {isp: , fw: , pool: wan}
- {fw: , web: , mail: , dns: , honeypot: , pool: dmz}
- {fw: , ldap: , db: , files: , cli1: , cli2: , pool: lan}
- {fw: , sensor: }            # gestión: API y syslog
# Interfaz de captura del sensor: enlace dedicado sin IP, alimentado por tc mirred desde el host
```

Nota: la sintaxis de `clab.kind: freebsd` para un nodo `unknown` y los tipos aceptados en `_keys` deben validarse con `netlab create`.

## 8. Respuesta graduada (sin bloqueo por IP)

Reglas **fijas**, creadas una sola vez con Ansible, cuyo origen es un alias. El sensor solo añade y quita IPs de esos aliases.

| Nivel | Acción | Mecanismo en OPNsense | Colateral |
|---|---|---|---|
| 0 | Solo registrar | Log + métricas | Ninguno |
| 1 | **Cortar el flujo** | `POST /api/diagnostics/firewall/queryStates` para localizar el estado, y `delState/{stateid}/{creatorid}` para borrar solo ese **[verificar camelCase/snake_case]** | Solo esa conexión |
| 2 | **Limitar tasa** del servicio atacado | Traffic Shaper: regla con origen = alias `ml_flag_<servicio>` hacia una pipe **[verificar endpoints]** | Solo si el usuario compartido supera el límite |
| 3 | **Desviar a honeypot** | Regla DNAT con origen = alias `ml_honey_<servicio>` | Todo el tráfico de esa IP hacia ese servicio |
| 4 | **Bloqueo acotado y breve** | Regla `block` con origen = alias `ml_block_<servicio>` y destino = ese servicio | Igual que el 3, con TTL corto |

Alias: `POST /api/firewall/alias_util/add/<alias>` con `{"address":"..."}` (y `delete`). Solo funciona con alias de tipo Host, Network y External. Para los External el contenido no persiste tras un reinicio. Cuando se cambia un alias usado en reglas con seguimiento de estado, puede hacer falta borrar el estado concreto para que el cambio surta efecto (por eso se combina con el nivel 1).

Reglas de la política:
- **No existe bloqueo total de IP**, ni como excepción.
- **No se usa `max-src-conn-rate`**: en OPNsense va ligado a la tabla `virusprot`, que bloquea todo el tráfico de esa IP origen. Es el bloqueo por IP que se quiere evitar.
- **TTL en el sensor.** No encontré caducidad nativa en los aliases de la API.
- **Verificación de IP compartida** antes de los niveles 3 y 4: si esa IP ha generado flujos benignos de alta confianza hacia el mismo servicio en la ventana reciente, se queda en los niveles 1-2.
- *Allowlist* de gestión, DNS interno y el propio sensor.
- Cada decisión se registra con fuente (ML, Suricata o ambas), score, nivel, TTL y colateral estimado.

### Modos de política (para los experimentos)

| Modo | Entrada | Uso |
|---|---|---|
| M0 | Solo ML | Sistema propuesto |
| M1 | Solo alertas de Suricata | Línea base con respuesta |
| M2 | ML o Suricata (unión) | Máxima cobertura |
| M3 | Alerta de Suricata sube un nivel; ML confirma para los niveles ≥3 | Híbrido conservador |

## 9. Suricata en OPNsense

Configuración base (Services ‣ Intrusion Detection; verificar nombres en tu versión):
- **Capture mode**: "PCAP live mode (IDS)" para los experimentos B1-B5. Interfaz **WAN**, **Promiscuous mode** activado.
- Conjunto de reglas: ET Open. Su propia documentación advierte que **no es de cobertura completa**, algo que debe constar en el artículo. Se pueden añadir otros conjuntos incluidos en OPNsense (por ejemplo, de detección de aplicaciones) como variante.
- **Enable syslog alerts** activado (formato `fast.log`) y, si la versión lo expone completo, **Enable eve syslog output** (EVE JSON por syslog, nivel info), con el destino de registro hacia el sensor.
- Instantánea de reglas fijada: se registra la fecha y la versión descargada, y se desactivan las actualizaciones automáticas durante los experimentos.
- **Hardware offloading** (CRC, TSO, LRO): desactivado en Interfaces ‣ Settings; la documentación lo exige para los modos IPS y conviene también para la captura.
- En una VM, si la tarjeta de red no es plenamente compatible con netmap, la documentación indica un parámetro de modo emulado (`dev.netmap.admode=2`).

Variante IPS para B6 (solo si la validación de la Fase 0 pasa):
- **Capture mode**: "Divert (IPS)". No depende de netmap, así que funciona en VM virtio. El modo "Netmap (IPS)" se descarta: sobre virtio en 26.7 puede congelar el reenvío del firewall (src#324).
- **Listeners**: igual al número de CPUs de la VM.
- Reglas pf `divert-to` creadas y ordenadas por Ansible, comprobando que las reglas rápidas del anti-lockout no se evalúan antes y desactivando el `reply-to` automático si rompe las respuestas (pifalls documentados en core#10097).
- Acción `drop` mediante una policy de OPNsense sobre el conjunto ET Open (desde 21.1 las políticas sustituyen a los filtros por ruleset).
- Matiz de la documentación: en WAN el IPS descartaría paquetes que el firewall también descartaría, y ve direcciones tras NAT; se mantiene WAN para que el punto de observación coincida con el del sensor ML, y se documenta el matiz.
- Los logs de drop no llegan al syslog (restricción de Suricata); las caídas se cuentan desde los archivos internos de OPNsense o de la pestaña Alerts mediante script.

Alternativa opcional, solo si hace falta una línea base aislada del firewall: un **contenedor Suricata** sobre el mismo espejo de la WAN, con la misma instantánea de reglas. Sirve para comprobar que los resultados no dependen de la integración con OPNsense. No es parte de la ruta principal.

Automatización: la configuración de Suricata en OPNsense se puede gestionar por API **[verificar endpoints `/api/ids/...`]**; si no, se deja en el `config.xml` base.

## 10. Fases

| Fase | Contenido | Días |
|---|---|---|
| 0 | Prueba previa de OPNsense (sección 6), incluida la validación de Divert (IPS) que condiciona B6, dimensionar el host (~32 GB de RAM), repositorio Git, `Makefile` | 2-3 |
| 1 | Red, servicios y OPNsense reproducible: interfaces, NAT, DNAT, API key, aliases y reglas fijas por servicio, honeypot | 3-4 |
| 2 | Tráfico legítimo variable (web, correo, DNS, SSH, SMB, LDAP, BD), incluido `usr_ext`, con variantes HTTP y HTTPS | 3-4 |
| 3 | Extractor NFStream con mapeo exacto a NF v2, **validado contra los CSV oficiales** (K-S) reproduciendo pcaps de UNSW-NB15 | 4-5 |
| 4 | Sensor: preprocesado idéntico al cuaderno, modelos exportados y versionados, política, cliente API, TTL, métricas | 5-6 |
| 4b | **Suricata:** activación en OPNsense, syslog al sensor (EVE o fast.log), parser, correlación con flujos, instantánea de reglas; si pasó la validación de la Fase 0, reglas pf `divert-to` y policy `drop` para la variante IPS | 2-3 |
| 5 | Ataques desde `kali` con ground truth temporizado, incluidas **variantes evasivas** (sección 11) | 4-5 |
| 6 | Experimentos (sección 11) | 6-7 |
| 7 | Análisis y artículo en formato Revista Telemática | 3-4 |
| 8 (opcional) | HAProxy + identidad L7, VPN para servicios de personal | 3-4 |

Los **Generic y Worms** de UNSW-NB15 son difíciles de reproducir fielmente. Hay que documentar la aproximación o excluirlos.

## 11. Experimentos

### Núcleo (ML)

| Id | Pregunta |
|---|---|
| E1 | ¿Cuánto degradan los modelos del artículo al pasar del dataset al tráfico del laboratorio, sin reentrenar? |
| E2 | ¿Cuánto se recupera reentrenando con datos del laboratorio etiquetados? |
| E3 | Día cero: entrenar sin una categoría y atacar con ella. ¿Aportan los no supervisados? |
| E4 | Comparar niveles de respuesta (0, 1, 1+2, 1-3, 1-4): tiempo hasta contención y colateral |
| E5 | **IP compartida:** `kali` y `usr_ext` con la misma IP pública. Medir daño colateral por nivel, con un control de bloqueo por IP solo como referencia |
| E6 | Carga: flujos/s crecientes, latencia de inferencia, CPU y RAM del contenedor, flujos perdidos |
| E7 | Ablación del timeout activo: velocidad de detección frente a calidad de features |

### Línea base con Suricata

| Id | Pregunta |
|---|---|
| B1 | **Suricata (ET Open, por defecto) frente a ML, por categoría de ataque.** Detección por ejecución de ataque y por flujo, falsos positivos y tiempo hasta la primera detección |
| B2 | **Suricata ajustado** (una sola ronda de ajuste documentada, con límite de esfuerzo) frente a por defecto. Sirve para que la comparación sea justa |
| B3 | **Variantes evasivas y novedosas**: escaneos lentos o fragmentados, fuzzing con cargas personalizadas, cambios de carga que eludan firmas conocidas, mismas pruebas sobre HTTPS. ¿Qué detecta cada fuente cuando no hay firma? |
| B4 | **Modos M0-M3** con respuesta graduada: cobertura, falsos positivos, colateral y tiempo de contención |
| B5 | Coste: CPU y RAM de Suricata frente al sensor ML, a la misma tasa de tráfico |
| B6 | **IPS (firma → descarte) frente a respuesta graduada (solo si pasa la validación de la Fase 0):** mismo tráfico con Suricata en Divert (IPS) y policy `drop` de ET Open, frente a los modos M0-M3. ¿Qué contención y qué colateral produce el bloqueo automático del motor de firmas comparado con la respuesta graduada del sensor? Incluye el caso de firma equivocada (bloqueo de algo legítimo) que el sistema graduado habría dejado en nivel 1-2 |

Diseño para que la comparación sea justa:
- Mismo tráfico, mismo punto de captura, mismo ground truth.
- En B1-B3 el atacante usa una IP distinta de la del usuario legítimo, para etiquetar sin ambigüedad. La IP compartida solo se usa en E5.
- Se reportan las **detecciones solapadas**: detectadas por ambos, solo por ML, solo por Suricata y por ninguno.
- No se presenta como "cuál es mejor": son enfoques complementarios (firmas frente a comportamiento) y el análisis debe mostrar dónde falla cada uno.
- En B6 el IPS actúa dentro de la ruta (in-line): su efecto sobre el colateral y la disponibilidad se mide como el resto, pero la ejecución se aísla (snapshot de la VM antes de cada corrida) porque el modo Divert en 26.x está en revisión activa.

## 12. Métricas

- **Clasificación (ML):** recall por tipo de ataque, FPR sobre tráfico legítimo, F1, AUC-ROC, matriz de confusión.
- **Comparación:** tasa de detección por ejecución de ataque (al menos una alerta o flujo marcado en la ventana), tasa por flujo, falsos positivos por hora y por millón de flujos, tiempo hasta la primera detección, solapamiento entre fuentes.
- **Respuesta:** tiempo hasta contención, paquetes y bytes que pasaron antes de actuar, reincidencia.
- **Colateral:** peticiones legítimas fallidas o ralentizadas y flujos legítimos cortados.
- **Coste:** CPU y RAM de Suricata y del sensor, latencia añadida (debería ser nula, ambos fuera de ruta) y paquetes descartados en la captura.

## 13. Puntos por verificar al implementar

1. Construcción de una imagen vrnetlab de OPNsense con el build de FreeBSD (opción B de la Fase 0), y si OPNsense publica un disco de VM compatible.
2. Sintaxis de `clab.kind` para un nodo `unknown` y de los tipos en `defaults.providers.clab.attributes.node._keys`.
3. Rutas de la API de diagnóstico: camelCase (`queryStates`, `delState`) o snake_case en tu versión.
4. Endpoints del Traffic Shaper, de alta de reglas DNAT y de configuración de Suricata (`/api/ids/...`), incluidas las policies de acción `drop` y, para B6, las reglas pf `divert-to`.
5. Que el EVE por syslog de la versión fijada llegue completo al sensor (campos y nivel info); la documentación confirma la opción "Enable eve syslog output", pero los drops solo van al registrador interno.
6. ✅ RESUELTO (ADR-0005): el Divert (IPS) NO inspecciona en la VM (cero paquetes al motor aunque la regla pf divert-to esté cargada y el socket enlazado); el reenvío se mantiene estable (no intercepta).
7. Que `queryStates` localice bien los estados de flujos con DNAT (los estados guardan la dirección traducida).

## 14. Riesgos

- **Desajuste de features** entre NFStream y el dataset: la causa más probable de fallo. Se mitiga con la validación de la Fase 3.
- **Cobertura del conjunto de reglas:** los resultados de Suricata dependen de las reglas y de su fecha. Se fija la instantánea y se reporta.
- **Tráfico cifrado:** las firmas pierden visibilidad con HTTPS, mientras que los modelos de flujos no dependen de la carga. Hay que medirlo (B3) y no presuponerlo.
- **Desbalance:** en el laboratorio el tráfico legítimo es continuo y el ataque esporádico. Un FPR pequeño sobre millones de flujos sigue produciendo falsas alarmas. Se reporta en términos absolutos por hora.
- **Pérdida de paquetes en la captura:** con CPU limitada, el contenedor puede perder paquetes del espejo y producir flujos incompletos. Se monitorizan los contadores de descarte.
- **IPS no viable en el entorno del lab (verificado, ADR-0005):** el Divert (IPS) no entrega paquetes al motor en VM virtio (core#10097 replicado localmente con evidencia) y el Netmap (IPS) congelaba el reenvío en 26.7 (src#324). La comparación es íntegramente IDS; la limitación se documenta como resultado del artículo. Un IPS en hardware físico podría comportarse distinto.
- **Ataque desde varias IP** (DDoS) o con IP suplantada: no se contiene bien con este mecanismo.
- **Autobloqueo:** acceso de gestión fuera de banda y *allowlist* siempre.
- **Bucle de realimentación:** los flujos ya contenidos aún aparecen en el espejo y no deben reforzar la puntuación.
- **Cautela con la tesis de referencia:** su MLP en NF-UNSW-NB15-v2 reporta F1 ≈ 0.003 (probable fallo de entrenamiento), y su Z-DR es solo recall sobre la clase excluida, por lo que no penaliza falsos positivos. No tomarlos como línea base sin revisarlos.

## 15. Entregables

1. Repositorio con `topology.yml`, `Makefile`, playbooks de OPNsense (incluida la configuración de Suricata) y configuraciones de servicios.
2. `Dockerfile` y código del sensor, con imagen etiquetada por versión de modelos.
3. Scripts de tráfico benigno y de ataques (incluidas las variantes evasivas), con fichero de ground truth.
4. Extractor validado contra los CSV oficiales.
5. Instantánea de reglas de Suricata (versión y fecha), su configuración y, si aplica, las reglas `divert-to` y la policy `drop` de la variante IPS.
6. Dataset propio etiquetado y notebooks de E1-E7 y B1-B6.
7. Dashboard de Grafana: flujos, scores, alertas de Suricata, niveles de respuesta, latencia y descartes de captura.
8. Informe en Word, formato Revista Telemática, con los resultados.

## 16. Estimación

Unas 5-6 semanas de trabajo parcial para tres personas. Las fases 0, 3 y 4 son el camino crítico.

## 17. Referencias consultadas

- netlab: [Supported Platforms](https://netlab.tools/platforms/), [Containerlab](https://netlab.tools/labs/clab/), [libvirt](https://netlab.tools/labs/libvirt/), [Nodes](https://netlab.tools/nodes)
- containerlab: [Nodes](https://containerlab.dev/manual/nodes/), [vrnetlab](https://containerlab.dev/manual/vrnetlab)
- OPNsense: [Intrusion Prevention System](https://docs.opnsense.org/manual/ips.html), [Aliases y alias_util](https://docs.opnsense.org/manual/aliases.html)
- IPS en VM: [issue core#10097 (Divert IPS sin inspeccionar en virtio)](https://github.com/opnsense/core/issues/10097), [issue src#324 (pérdida de reenvío con Netmap IPS en virtio, 26.7)](https://github.com/opnsense/src/issues/324), [foro: 20.7 en KVM con virtio](https://forum.opnsense.org/index.php?topic=20475.0), [foro Proxmox: caídas de Suricata IPS](https://forum.proxmox.com/threads/opnsense-vm-with-suricata-ips-service-crashes-how-to-fix.139828)
- API de diagnóstico: [opnsense_api](https://rubydoc.info/gems/opnsense_api/OPNsenseAPI/Core/Diagnostics/Firewall), [aiopnsense](https://aiopnsense.readthedocs.io/en/stable/_modules/aiopnsense/firewall.html)
- `virusprot`: [foro de OPNsense](https://forum.opnsense.org/index.php?topic=17921.msg81337)
- Suricata: [formato EVE JSON](https://docs.suricata.io/en/suricata-7.0.15/output/eve/eve-json-format.html), [salida EVE](https://docs.suricata.io/en/suricata-8.0.0/_sources/output/eve/eve-json-output.rst.txt)
