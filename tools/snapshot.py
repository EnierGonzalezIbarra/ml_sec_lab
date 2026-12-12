#!/usr/bin/env python3
"""tools/snapshot.py — save/restore del estado del laboratorio (AG0-T4).

Uso:
  python tools/snapshot.py save  <NAME>
  python tools/snapshot.py restore <NAME> [--check-only | --apply]

Guarda en REPO/.snapshots/<NAME>/:
  - config.xml     baseline de OPNsense (fw)
  - containers.json  lista de contenedores clab (nombre, estado, imagen)
  - meta.json      git sha, host, fecha UTC, ¿existe netlab.lock?

restore compara el estado actual con el snapshot y devuelve un diccionario
de diferencias. Sin --apply solo informa; con --apply re-aplica config.xml
del snapshot a opnsense/config-restored.xml. No requiere el lab
desplegado para save; sin contenedores clab, guarda lo que exista.
"""

from __future__ import annotations

import argparse
import datetime
import json
import subprocess
from pathlib import Path
from typing import Any

from datetime import timezone

REPO = Path(__file__).resolve().parent.parent
SNAPSHOTS_DIR = REPO / ".snapshots"


def git_sha() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=REPO, text=True
        ).strip()
    except Exception:
        return "nogit"


def read_opnsense_config() -> str | None:
    """Config baseline de OPNsense: archivo stock si existe, si no None."""
    candidates = [
        REPO / "opnsense" / "config-stock-current.xml",
        REPO / "opnsense" / "config-stock-26.7.xml",
    ]
    for c in candidates:
        if c.exists():
            return c.read_text(encoding="utf-8", errors="replace")
    # Si el lab está desplegado, intentar leer del contenedor fw.
    try:
        out = subprocess.run(
            ["docker", "exec", "clab-lab-fw", "cat", "/conf/config.xml"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if out.returncode == 0 and out.stdout.startswith("<?xml"):
            return out.stdout
    except Exception:
        pass
    return None


def read_clab_containers() -> list[dict[str, Any]]:
    """Lista de contenedores clab con nombre, estado e imagen."""
    try:
        out = subprocess.run(
            ["docker", "ps", "--format", "json"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if out.returncode != 0:
            return []
        containers: list[dict[str, Any]] = []
        for line in out.stdout.strip().splitlines():
            if not line:
                continue
            try:
                c = json.loads(line)
            except json.JSONDecodeError:
                continue
            name = c.get("Names", "")
            if "clab-" not in name:
                continue
            containers.append(
                {
                    "name": name,
                    "state": c.get("State", ""),
                    "status": c.get("Status", ""),
                    "image": c.get("Image", ""),
                }
            )
        return containers
    except Exception:
        return []


def read_netlab_lock() -> bool:
    return (REPO / "netlab.lock").exists()


def _snapshot_path(name: str) -> Path:
    return SNAPSHOTS_DIR / name


def save(name: str, repo: Path | None = None) -> Path:
    """Captura el estado actual en .snapshots/<NAME>/. Devuelve la ruta."""
    repo = repo or REPO
    snap_dir = _snapshot_path(name)
    snap_dir.mkdir(parents=True, exist_ok=True)

    config = read_opnsense_config()
    if config is not None:
        (snap_dir / "config.xml").write_text(config, encoding="utf-8")

    containers = read_clab_containers()
    (snap_dir / "containers.json").write_text(
        json.dumps(containers, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    meta = {
        "name": name,
        "ts_utc": datetime.datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_sha": git_sha(),
        "host": __import__("platform").node(),
        "netlab_lock": read_netlab_lock(),
    }
    (snap_dir / "meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"[snapshot] guardado en {snap_dir}")
    return snap_dir


def restore(name: str, repo: Path | None = None, apply: bool = False) -> dict[str, Any]:
    """Compara el estado actual con el snapshot; devuelve diffs.

    Si apply=True y hay diferencias en config.xml, re-aplica la del snapshot.
    """
    repo = repo or REPO
    snap_dir = _snapshot_path(name)
    if not snap_dir.is_dir():
        raise FileNotFoundError(f"snapshot no encontrado: {snap_dir}")

    snap_meta = {}
    if (snap_dir / "meta.json").exists():
        snap_meta = json.loads((snap_dir / "meta.json").read_text())

    diffs: dict[str, Any] = {"snapshot": name, "differences": []}

    snap_config_path = snap_dir / "config.xml"
    snap_config = (
        snap_config_path.read_text(encoding="utf-8", errors="replace")
        if snap_config_path.exists()
        else None
    )
    cur_config = read_opnsense_config()
    if snap_config is not None and cur_config != snap_config:
        entry: dict[str, Any] = {
            "field": "config.xml",
            "snapshot": "present",
            "current": "present" if cur_config is not None else "absent",
            "identical": cur_config == snap_config,
        }
        if apply and cur_config != snap_config and snap_config is not None:
            dst = repo / "opnsense" / "config-restored.xml"
            dst.write_text(snap_config, encoding="utf-8")
            entry["restored_to"] = str(dst)
        diffs["differences"].append(entry)

    snap_containers_path = snap_dir / "containers.json"
    snap_containers = (
        json.loads(snap_containers_path.read_text())
        if snap_containers_path.exists()
        else []
    )
    cur_containers = read_clab_containers()
    snap_names = {c["name"] for c in snap_containers}
    cur_names = {c["name"] for c in cur_containers}
    if snap_names != cur_names:
        diffs["differences"].append(
            {
                "field": "containers",
                "snapshot": sorted(snap_names),
                "current": sorted(cur_names),
                "missing": sorted(snap_names - cur_names),
                "extra": sorted(cur_names - snap_names),
            }
        )

    diffs["meta"] = {
        "snapshot_git_sha": snap_meta.get("git_sha"),
        "current_git_sha": git_sha(),
        "same_repo": snap_meta.get("git_sha") == git_sha(),
    }
    print(f"[snapshot] restore {name}: {len(diffs['differences'])} diferencia(s)")
    return diffs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="save/restore estado del laboratorio")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_save = sub.add_parser("save", help="guarda snapshot")
    p_save.add_argument("name")
    p_res = sub.add_parser("restore", help="compara/restablece snapshot")
    p_res.add_argument("name")
    p_res.add_argument(
        "--check-only",
        action="store_true",
        default=True,
        help="solo informa diferencias (por defecto)",
    )
    p_res.add_argument(
        "--apply", action="store_true", help="re-aplica config.xml del snapshot"
    )
    args = ap.parse_args(argv)

    if args.cmd == "save":
        save(args.name)
        return 0
    if args.cmd == "restore":
        restore(args.name, apply=args.apply)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
