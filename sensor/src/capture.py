#!/usr/bin/env python3
"""sensor/src/capture.py — Extracción de flujos con NFStream (AG4-T1).

Extrae los 43 campos NetFlow v2 de pcaps/tráfico en vivo usando NFStream,
mapeados idénticos al cuaderno de entrenamiento. La salida se valida contra
sensor/schemas/features_v1.md (contrato C3).
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


def extract_flows(source: str, output_csv: str | None = None) -> list[dict[str, Any]]:
    """Extrae flujos de un pcap (o interfaz) y devuelve lista de dicts.

    source: ruta a .pcap o nombre de interfaz de red.
    output_csv: si se indica, escribe el CSV de features.
    """
    try:
        from nfstream import NFStreamer
    except ImportError:
        raise RuntimeError("nfstream no instalado. Ejecutar: make venv")

    streamer = NFStreamer(
        source=source,
        statistical_analysis=False,
        n_dissections=20,
        sparse_analysis=False,
        udps=None,
        promiscuous_mode=False,
        system_visibility_mode=None,
    )

    flows: list[dict[str, Any]] = []
    for flow in streamer:
        row = {
            # Identificadores del flujo (se eliminan antes de entrenar)
            "src_ip": flow.src_ip,
            "dst_ip": flow.dst_ip,
            "src_port": flow.src_port,
            "dst_port": flow.dst_port,
            "protocol": flow.protocol,
            # Temporales
            "start_time": flow.start_time,
            "end_time": flow.end_time,
            "duration": flow.duration,
            # Volumen
            "src_bytes": flow.src_bytes,
            "dst_bytes": flow.dst_bytes,
            "src_packets": flow.src_packets,
            "dst_packets": flow.dst_packets,
            # TCP
            "src_tcp_flags": flow.src_tcp_flags,
            "dst_tcp_flags": flow.dst_tcp_flags,
            "src_window_size": flow.src_window_size,
            "dst_window_size": flow.dst_window_size,
            # Otras características NetFlow v2
            "src_ttl": flow.src_ttl,
            "dst_ttl": flow.dst_ttl,
            "src_tos": flow.src_tos,
            "dst_tos": flow.dst_tos,
            "forward_status": flow.forward_status,
            "src_to_dst_avg_bytes": flow.src_to_dst_avg_bytes / 1e6,
            "dst_to_src_avg_bytes": flow.dst_to_src_avg_bytes / 1e6,
            "src_to_dst_avg_packets": flow.src_to_dst_avg_packets / 1e6,
            "dst_to_src_avg_packets": flow.dst_to_src_avg_packets / 1e6,
            "avg_rtt": flow.avg_rtt / 1e6,
            "std_rtt": flow.std_rtt / 1e6,
            "max_rtt": flow.max_rtt / 1e6,
            "min_rtt": flow.min_rtt / 1e6,
            "src_idle_time": flow.src_idle_time / 1e6,
            "dst_idle_time": flow.dst_idle_time / 1e6,
            "src_active_time": flow.src_active_time / 1e6,
            "dst_active_time": flow.dst_active_time / 1e6,
            "src_to_dst_avg_duration": flow.src_to_dst_avg_duration,
            "dst_to_src_avg_duration": flow.dst_to_src_avg_duration,
            "src_to_dst_min_duration": flow.src_to_dst_min_duration,
            "dst_to_src_min_duration": flow.dst_to_src_min_duration,
            "src_to_dst_max_duration": flow.src_to_dst_max_duration,
            "dst_to_src_max_duration": flow.dst_to_src_max_duration,
            "src_to_dst_avg_piat": flow.src_to_dst_avg_piat / 1e6,
            "dst_to_src_avg_piat": flow.dst_to_src_avg_piat / 1e6,
            "src_to_dst_std_piat": flow.src_to_dst_std_piat / 1e6,
            "dst_to_src_std_piat": flow.dst_to_src_std_piat / 1e6,
            "src_to_dst_min_piat": flow.src_to_dst_min_piat / 1e6,
            "dst_to_src_min_piat": flow.dst_to_src_min_piat / 1e6,
            "src_to_dst_max_piat": flow.src_to_dst_max_piat / 1e6,
            "dst_to_src_max_piat": flow.dst_to_src_max_piat / 1e6,
            "tcp_handshake_duration": flow.tcp_handshake_duration / 1e6,
        }
        flows.append(row)

    if output_csv:
        _write_csv(flows, output_csv)

    return flows


def _write_csv(flows: list[dict[str, Any]], path: str) -> None:
    if not flows:
        return
    fields = list(flows[0].keys())
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(flows)


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("uso: capture.py <pcap|interfaz> [output.csv]")
        raise SystemExit(2)
    flows = extract_flows(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    print(f"flujos extraídos: {len(flows)}")

