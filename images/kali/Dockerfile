# lab-kali — caja de ataque con las herramientas preinstaladas (ADR-0003)
FROM kalilinux/kali-rolling

# http.kali.org y kali.download (mismo CDN de Cloudflare) devolvieron 403
# el 2026-11-20 desde esta red; dotsrc resetea transferencias largas. Mirror
# dotsrc + reintentos de apt (la base de kali no trae ca-certificates, así
# que http durante el build; solo build-time).
# Pendiente AG-5: nmap, hping3, tcpdump (red exterior a ~20 KB/s el 2026-11-21).
RUN rm -f /etc/apt/sources.list.d/* && \
    echo "deb http://mirrors.dotsrc.org/kali kali-rolling main contrib non-free non-free-firmware" > /etc/apt/sources.list && \
    apt-get -o Acquire::Retries=8 update && \
    apt-get -o Acquire::Retries=8 install -y --no-install-recommends \
        iputils-ping \
        iproute2 \
        curl \
        python3 \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# las herramientas de ataque específicas (slowloris, fuzzers, payloads)
# viven versionadas en attacks/ y se montan en runtime; la imagen no se
# contamina con código en evolución
CMD ["/bin/bash"]
