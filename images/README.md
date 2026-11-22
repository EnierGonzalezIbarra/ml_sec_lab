# Imágenes personalizadas del laboratorio

| Directorio | Imagen | Base |
|---|---|---|
| `kali/` | `lab-kali:2026.11` | kalilinux/kali-rolling |
| `sensor/` | `lab-sensor:0.1.0` | python:3.12-slim |
| `db/` | `lab-db:16` | postgres:16 |

Construcción oficial: `make images` (desde la raíz del repo).

Reglas (ADR-0003):
- Todo nodo que necesite herramientas fuera de su imagen oficial lleva imagen propia derivada.
- Los tags fijan versiones; los Dockerfiles son la fuente de verdad.
- La imagen del sensor ML definitivo (`ids-sensor:<git-sha>`) se construye en AG-4 desde `sensor/` con las versiones del entrenamiento.
