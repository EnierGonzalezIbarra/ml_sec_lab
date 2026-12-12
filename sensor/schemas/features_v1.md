# Esquema de features v1 (contrato C3)

Los 43 campos NetFlow v2 en el orden exacto del cuaderno de entrenamiento,
con tipos. El extractor (capture.py) y el preprocesado (preprocess.py)
validan contra este esquema.

| # | Campo | Tipo | Descripción |
|---|-------|------|-------------|
| 1 | src_ip | string | IP origen (eliminada antes de entrenar) |
| 2 | dst_ip | string | IP destino (eliminada antes de entrenar) |
| 3 | src_port | int | Puerto origen (eliminado antes de entrenar) |
| 4 | dst_port | int | Puerto destino (eliminado antes de entrenar) |
| 5 | protocol | int | Protocolo IP |
| 6 | start_time | float | Inicio del flujo (epoch) |
| 7 | end_time | float | Fin del flujo (epoch) |
| 8 | duration | float | Duración (s) |
| 9 | src_bytes | int | Bytes origen |
| 10 | dst_bytes | int | Bytes destino |
| 11 | src_packets | int | Paquetes origen |
| 12 | dst_packets | int | Paquetes destino |
| 13 | src_tcp_flags | int | Flags TCP origen |
| 14 | dst_tcp_flags | int | Flags TCP destino |
| 15 | src_window_size | int | Ventana TCP origen |
| 16 | dst_window_size | int | Ventana TCP destino |
| 17 | src_ttl | int | TTL origen |
| 18 | dst_ttl | int | TTL destino |
| 19 | src_tos | int | ToS origen |
| 20 | dst_tos | int | ToS destino |
| 21 | forward_status | int | Estado de reenvío |
| 22 | src_to_dst_avg_bytes | float | Bytes promedio o→d (MB) |
| 23 | dst_to_src_avg_bytes | float | Bytes promedio d→o (MB) |
| 24 | src_to_dst_avg_packets | float | Paquetes promedio o→d |
| 25 | dst_to_src_avg_packets | float | Paquetes promedio d→o |
| 26 | avg_rtt | float | RTT medio (s) |
| 27 | std_rtt | float | RTT std (s) |
| 28 | max_rtt | float | RTT máximo (s) |
| 29 | min_rtt | float | RTT mínimo (s) |
| 30 | src_idle_time | float | Tiempo inactivo origen (s) |
| 31 | dst_idle_time | float | Tiempo inactivo destino (s) |
| 32 | src_active_time | float | Tiempo activo origen (s) |
| 33 | dst_active_time | float | Tiempo activo destino (s) |
| 34-43 | src_to_dst_*_duration/piat | float | Estadísticas de duración/piat o→d y d→o |

Reglas:
- Antes de entrenar se eliminan: src_ip, dst_ip, src_port, dst_port y la etiqueta.
- El orden de columnas debe ser idéntico al cuaderno de entrenamiento.
- Validación: TE-01 compara pcaps UNSW-NB15 vs CSV oficiales (K-S).
