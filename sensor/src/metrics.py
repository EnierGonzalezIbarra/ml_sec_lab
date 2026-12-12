#!/usr/bin/env python3
"""sensor/src/metrics.py — Métricas Prometheus (contrato C6).

Publica en puerto propio con prefijo ml_sensor_*.
"""
from __future__ import annotations

from prometheus_client import Counter, Histogram, Gauge, start_http_server


FLOWS_SCORED = Counter("ml_sensor_flows_scored_total", "Flujos puntuados")
DETECTIONS = Counter("ml_sensor_detections_total", "Detecciones por fuente", ["source"])
LEVELS = Counter("ml_sensor_response_level_total", "Niveles de respuesta aplicados", ["level"])
LATENCY = Histogram("ml_sensor_inference_latency_ms", "Latencia de inferencia")
CPU_PCT = Gauge("ml_sensor_cpu_percent", "CPU del contenedor sensor")
MEM_MB = Gauge("ml_sensor_memory_mb", "RAM del contenedor sensor")


def start_metrics_server(port: int = 9091) -> None:
    start_http_server(port)


def record_flow(source: str, level: int, latency_ms: float) -> None:
    FLOWS_SCORED.inc()
    DETECTIONS.labels(source=source).inc()
    LEVELS.labels(level=str(level)).inc()
    LATENCY.observe(latency_ms)

