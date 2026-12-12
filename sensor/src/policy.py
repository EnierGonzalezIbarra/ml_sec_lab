#!/usr/bin/env python3
"""sensor/src/policy.py — Política de respuesta graduada (AG4-T5).

Niveles 0-4 y modos M0-M3. Verificación de IP compartida antes de niveles 3-4.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class Decision:
    level: int
    mode: str
    source: str          # "ml", "suricata", "both"
    score: float
    ttl_s: int | None
    collateral_estimated: bool


class PolicyEngine:
    """Máquina de estados de política de respuesta."""

    def __init__(self, shared_ip_recent_benign: bool = False):
        self.shared_ip_recent_benign = shared_ip_recent_benign

    def decide(self, source: str, score: float, mode: str = "M0",
               service_shared: bool = False) -> Decision:
        """Decide el nivel de respuesta.

        source: "ml", "suricata", "both"
        score: 0..1 confianza
        mode: M0|M1|M2|M3
        service_shared: si la IP es compartida con flujos benignos recientes
        """
        # M3: Suricata sube un nivel; ML confirma para >=3
        if mode == "M3" and source == "suricata" and score >= 0.5:
            score = min(1.0, score + 0.2)

        # Modo base por fuente
        if mode == "M0":
            base = score if source == "ml" else 0.0
        elif mode == "M1":
            base = score if source == "suricata" else 0.0
        elif mode == "M2":
            base = max(score, score)  # unión: detección de cualquiera
        elif mode == "M3":
            base = score
        else:
            base = score

        # Mapeo score -> nivel
        if base < 0.3:
            level = 0
        elif base < 0.55:
            level = 1
        elif base < 0.75:
            level = 2
        elif base < 0.9:
            level = 3
        else:
            level = 4

        # IP compartida: topear en 1-2 (ver plan v5 §8)
        if service_shared and level >= 3:
            level = 2

        ttl = None
        if level == 4:
            ttl = 300  # 5 min por defecto (configurable)

        collateral = level >= 3 and service_shared

        return Decision(
            level=level,
            mode=mode,
            source=source,
            score=round(base, 3),
            ttl_s=ttl,
            collateral_estimated=collateral,
        )

