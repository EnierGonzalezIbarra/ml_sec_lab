# lab-db — postgres con herramientas de diagnóstico mínimas (ADR-0003)
FROM postgres:16

RUN apt-get update && apt-get install -y --no-install-recommends \
        iputils-ping \
        iproute2 \
    && rm -rf /var/lib/apt/lists/*
