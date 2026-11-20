#!/usr/bin/env python3
"""make status — salud del entorno y del lab (lo usan todos los agentes)."""
import shutil
import subprocess


def run(cmd: list[str]) -> str:
    try:
        return subprocess.check_output(cmd, text=True, timeout=15).strip()
    except Exception as e:
        return f"inaccesible ({e.__class__.__name__})"


def main() -> None:
    import datetime
    print(f"== status @ {datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')} ==")
    with open("/proc/meminfo") as fh:
        mem_total = mem_avail = 0
        for line in fh:
            if line.startswith("MemTotal:"):
                mem_total = int(line.split()[1]) // 1024
            elif line.startswith("MemAvailable:"):
                mem_avail = int(line.split()[1]) // 1024
    print(f"RAM: {mem_avail} MiB disponibles de {mem_total} MiB")
    df = shutil.disk_usage("/home")
    print(f"Disco /home: {df.free // 2**30} GiB libres de {df.total // 2**30} GiB")
    kvm = "/dev/kvm existe" if __import__("os").path.exists("/dev/kvm") else "SIN /dev/kvm"
    print(f"KVM: {kvm}")
    print(f"docker: {run(['docker', 'ps', '--format', '{{.Names}}|{{.Status}}']) or 'sin contenedores'}")
    if shutil.which("containerlab"):
        print(f"clab lab: {run(['sudo', '-n', 'containerlab', 'inspect', '--all', '-f', 'json'])[:200] or 'no desplegado'}")
    else:
        print("clab lab: containerlab no instalado")


if __name__ == "__main__":
    main()
