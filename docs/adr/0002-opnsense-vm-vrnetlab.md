# ADR-0002: OPNsense como VM empaquetada con vrnetlab (opción B del plan v5)

Fecha: 2026-11-21 · Estado: aceptado · Decide: AG-1 · Referencia: plan v5 §6

## Contexto

El plan v5 planteaba dos vías para integrar OPNsense en el laboratorio:
**A** (VM libvirt aparte, resto del lab en clab) y **B** (VM empaquetada con
vrnetlab para que todo viva en containerlab). El usuario prefirió explícitamente
Docker para los componentes.

## Decisión

**Opción B**: receta oficial [`opnsense/` de hellt/vrnetlab](https://github.com/hellt/vrnetlab/tree/master/opnsense).

- Base: `OPNsense-26.7-nano-amd64.img.bz2` (consola serie, sin instalador).
  SHA256 verificado contra el fichero oficial de checksums del mirror:
  `28d5e2f37e40d87468a924e3006ef10e2ddc6de485b85333d9e3958c84d0cb9d`.
  La imagen **vga** descargada primero (para la opción A) se conserva sin usar.
- Build: `bunzip2` → `qemu-img convert -O qcow2` → `make docker-image`
  (fichero nombrado `OPNsense-26.7.0.qcow2` para el regex de versión del
  Makefile, que exige x.y.z).
- Resultado: imagen docker `vrnetlab/opnsense:26.7` (3.5 GB, disco ampliado
  a ~8 GB por la receta).
- Integración en netlab: nodo `device: unknown` con `clab: {kind: generic_vm}`
  (verificado: el atributo pasa al `clab.yml` generado).
- Interfaces: vtnet0 = gestión (vrnetlab), vtnet1 = WAN, vtnet2 = DMZ,
  vtnet3 = LAN, vtnet4 = mgmt del sensor. Misma posición de enlaces que
  `fwstub`, que desaparece.
- Primer arranque: `launch.py` configura la gestión y habilita SSHD
  (~90 s + un reinicio). Credenciales del appliance: root/opnsense.
- RAM de la VM: 2 GB (cabe en el host de 7.6 GiB: 3.7 GiB disponibles con el
  lab levantado).

## Consecuencias

- Todo el laboratorio (contenedores + VM) se gestiona desde containerlab/Docker:
  un solo `make up`, snapshots a nivel de docker, sin libvirt en el camino
  crítico. La opción A queda como respaldo si la VM resultara inestable.
- El nodo `fw` no recibe configuración de netlab (grupo `unprovisioned`);
  toda su configuración va por Ansible + API (AG-2), como anticipaba el plan v5.
- `fwstub` se elimina de la topología activa; sus lecciones de cableado
  (pools por enlace, rutas estáticas) se conservan en `lab_up.py` con
  descubrimiento dinámico de next-hops.
- La validación del Divert (IPS) (TI-04) queda condicionada a AG-2/AG-6
  (configuración de Suricata), tal como requiere el protocolo TI-04.
