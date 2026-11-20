# lab — Laboratorio OPNsense + sensor ML

Repositorio de implementación. Los documentos de diseño están en `~/Projects/ia/plan-laboratorio-ml.md` (v5) y `~/Projects/ia/plan-implementacion-agentes.md` (ejecución por agentes).

## Estructura

- `topologies/` — topología netlab (containerlab)
- `ansible/` — playbooks de OPNsense y servicios
- `opnsense/` — cliente API Python (contrato C5)
- `sensor/` — captura NFStream, modelos, política del sensor ML
- `load/` — tráfico benigno: k6 (`k6/`), Python (`py/`), perfiles (`profiles/`)
- `attacks/` — ataques + ground truth (contrato C1)
- `suricata/` — configuración Suricata/IPS y regla canaria
- `lib/` — `exputil.py`: disciplina de evidencia (10 repeticiones → CSV)
- `tools/` — runners de pruebas (`tests/<ID>.py`)
- `experiments/` — `protocols/` (diseño previo), `raw/` (crudo por repetición), `results/` (CSV)
- `docs/` — `runbooks/`, `adr/` (decisiones), `verifications/` (verificación cruzada)

## Reglas de oro

1. Toda prueba: 10 repeticiones, protocolo previo en `experiments/protocols/<ID>.md`, resultados en `experiments/results/` + `env.json` por repetición.
2. Todo procedimiento oficial es un target de `make`.
3. Los CSV crudos no se editan a mano.

## Uso rápido

```sh
make status          # salud del entorno y del lab
make test ID=SMOKE-01  # prueba de humo de la infraestructura de evidencia
```

## Entorno actual (preflight 2026-11-20)

- Host: Arch (omarchy), 4 vCPU / 7.6 GiB RAM / 46 GB libres disco
- KVM disponible (/dev/kvm), Docker 29.9.2, qemu-img 11.1.2, libvirt 12.8.0, ansible-core 2.21.5
- **Restricción**: RAM limitada → límites de memoria por contenedor; perfiles de carga menores a los del plan si hace falta (se registra en env.json)
- Imagen OPNsense fijada: 26.7 vga amd64 (SHA256 verificado contra mirror, ver plan v5 §3.7)
