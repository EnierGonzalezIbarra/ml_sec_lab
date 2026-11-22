# ADR-0003: Imágenes personalizadas con las herramientas preinstaladas

Fecha: 2026-11-21 · Estado: aceptado · Decide: AG-0 (a petición del usuario) · Referencia: plan-implementacion-agentes.md §4

## Contexto

El despliegue (`lab_up.py`) instalaba herramientas en tiempo de ejecución
(`apt-get install iputils-ping iproute2` en kali, sensor y db). Problemas
observados:

1. **Fragilidad externa**: el mirror de kali devolvió 403 el 2026-11-20 y el
   despliegue falló — un lab no puede depender de mirrors en cada `up`.
2. **No reproducible**: el estado del contenedor tras `apt-get` varía con el
   día en que se levanta el lab; el artículo exige versiones fijadas.
3. **Lento**: cada `netlab up` repetía las descargas.

## Decisión

El laboratorio **solo usa imágenes propias construidas desde las oficiales**,
con las herramientas dentro y tags versionados. La construcción es un target
oficial (`make images`) y los Dockerfiles están versionados:

| Imagen | Base | Contenido | Tag |
|---|---|---|---|
| `lab-kali` | kalilinux/kali-rolling | ping, iproute2, curl, python3 (mínimo funcional). **Pendiente AG-5**: nmap, hping3, tcpdump — la red exterior el 2026-11-20/21 caída a ~20 KB/s hacía inviable la lista de paquetes de kali (86 MB sin comprimir); se añaden en la siguiente reconstrucción cuando la red lo permita | `2026.11` |
| `lab-sensor` | python:3.12-slim | ping, iproute2, tcpdump, libpcap, scapy, requests, prometheus-client (NFStream/sklearn/xgboost llegan con AG-4 como `ids-sensor:<sha>`) | `0.1.0` |
| `lab-db` | postgres:16 | ping, iproute2 | `16` |
| `vrnetlab/opnsense` | OPNsense 26.7 nano | appliance completo (receta hellt/vrnetlab) | `26.7` |

Los nodos alpine por defecto de netlab (cgnat, usr_ext, cli1, cli2) conservan
la imagen oficial (busybox trae ping/ip); cuando AG-3 necesite generadores de
tráfico real, se derivarán imágenes propias por el mismo procedimiento.

## Consecuencias

- `lab_up.py` deja de instalar paquetes en runtime (se elimina `PING_INSTALL`).
- El mirror de kali se fija a `https://kali.download/kali` (el CDN oficial) en
  el Dockerfile; `http.kali.org` quedó excluido por el 403 observado.
- Cada imagen es reconstruible bit-a-bit desde su Dockerfile + tag de base.
