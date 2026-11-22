# lab-sensor — placeholder del sensor ML con herramientas base (ADR-0003).
# La imagen definitiva con NFStream/sklearn/xgboost/torch será
# ids-sensor:<git-sha> en AG-4 (plan v5 §5); esta sirve para TI-01/TI-02.
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
        iputils-ping \
        iproute2 \
        tcpdump \
        libpcap0.8 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir scapy requests prometheus-client

CMD ["sleep", "infinity"]
