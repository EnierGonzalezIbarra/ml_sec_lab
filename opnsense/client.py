#!/usr/bin/env python3
"""Cliente OPNsense por API REST (contrato C5, plan-implementacion §3).

Único punto autorizado para hablar con la API de OPNsense (los endpoints
exactos se resuelven aquí dentro). Credenciales en api-credentials.json.
"""
import json
from pathlib import Path

import requests
import urllib3

urllib3.disable_warnings()

CREDS = Path(__file__).resolve().parent / "api-credentials.json"


class OPNsenseClient:
    def __init__(self, base_url: str | None = None, key: str | None = None,
                 secret: str | None = None, verify: bool = False, timeout: int = 20):
        creds = json.loads(CREDS.read_text())
        self.base_url = (base_url or creds["mgmt_url"]).rstrip("/")
        self.auth = (key or creds["key"], secret or creds["secret"])
        self.verify = verify
        self.timeout = timeout
        self.session = requests.Session()
        self.session.auth = self.auth
        self.session.verify = verify

    def _url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    # --- estados (diagnóstico) -------------------------------------------
    def query_states(self, search_phrase: str = "") -> list[dict]:
        """POST queryStates con searchPhrase (src/dst/…)."""
        r = self.session.post(self._url("/api/diagnostics/firewall/queryStates"),
                              data={"searchPhrase": search_phrase,
                                    "rowCount": "9999"},
                              timeout=self.timeout)
        r.raise_for_status()
        return r.json().get("rows", [])

    def del_state(self, state_id: str, creator_id: str) -> dict:
        """POST delState/{stateid}/{creatorid} (POST obligatorio)."""
        r = self.session.post(
            self._url(f"/api/diagnostics/firewall/delState/{state_id}/{creator_id}"),
            timeout=self.timeout)
        r.raise_for_status()
        return r.json()

    def kill_states_by_filter(self, search_phrase: str) -> int:
        """Localiza estados por frase y los mata; devuelve los eliminados."""
        killed = 0
        for st in self.query_states(search_phrase):
            sid = st.get("id", "")
            if "/" in sid:
                state_id, creator_id = sid.split("/", 1)
                res = self.del_state(state_id, creator_id)
                if "killed" in str(res.get("result", "")):
                    killed += 1
        return killed

    def alias_create(self, name: str, atype: str = "host") -> bool:
        """Crea el alias vía el modelo (POST addItem) — el único camino que
        garantiza formato/persistencia correctos (ADR-0004-amend). Idempotente."""
        if name in [a.get("name") for a in self.alias_search()]:
            return True
        # el alias NO puede nacer vacío: una regla block con tabla vacía
        # bloquea TODO el tráfico (verificado con kali→web). Se inicia con una
        # IP inocua de TEST-NET-1 para que no bloquee nada real.
        payload = {"alias": {"enabled": "1", "name": name, "type": atype,
                             "content": "192.0.2.1",
                             "description": "respuesta graduada nivel 4 (sensor ML)"}}
        r = self.session.post(self._url("/api/firewall/alias/addItem"),
                              json=payload, timeout=self.timeout)
        r.raise_for_status()
        body = r.json()
        if body.get("validations"):
            raise RuntimeError(f"alias_create validaciones: {body['validations']}")
        return True

    def alias_search(self) -> list[dict]:
        r = self.session.get(self._url("/api/firewall/alias/searchItem"),
                             timeout=self.timeout)
        r.raise_for_status()
        return r.json().get("rows", [])

    # --- aliases (firewall) ----------------------------------------------
    def _alias_util(self, action: str, name: str, addr: str | None = None) -> dict:
        """POST alias_util/{action}/{name}; lanza si el body dice failed."""
        if action == "list":
            r = self.session.get(self._url(f"/api/firewall/alias_util/list/{name}"),
                                 timeout=self.timeout)
            r.raise_for_status()
            return r.json()
        data = {"address": addr} if addr else None
        r = self.session.post(self._url(f"/api/firewall/alias_util/{action}/{name}"),
                              data=data, timeout=self.timeout)
        r.raise_for_status()
        body = r.json()
        # HTTP 200 NO implica éxito: alias_util responde
        # {"status": "failed", "status_msg": "nonexistent alias ..."}
        if str(body.get("status", "")).lower() not in ("ok", "done", "successful", ""):
            raise RuntimeError(f"alias_util {action}: {body.get('status_msg', body)}")
        return body

    def alias_add(self, name: str, addresses: list[str]) -> bool:
        """POST alias_util/add/<name>. Idempotente: si la IP ya está en el
        alias no se vuelve a añadir (alias_util add no deduplica; delete solo
        borra UNA ocurrencia por llamada)."""
        current = set(self.alias_list(name))
        for addr in addresses:
            if addr not in current:
                self._alias_util("add", name, addr)
        return True

    def alias_delete(self, name: str, addresses: list[str]) -> bool:
        """Borra TODAS las ocurrencias: alias_util delete solo quita una por
        llamada (y add no deduplica, así que puede haber duplicados)."""
        for addr in addresses:
            for _ in range(10):
                if addr not in self.alias_list(name):
                    break
                self._alias_util("delete", name, addr)
        return True

    def alias_list(self, name: str) -> list[str]:
        body = self._alias_util("list", name)
        rows = body.get("rows", [])
        # alias_util/list devuelve rows con clave 'ip'
        return [r.get("ip", r.get("address", r.get("name", ""))) for r in rows] if rows else \
            body.get("aliases", {}).get(name, [])



    # --- traffic shaper (nivel 2 de respuesta graduada) ------------------
    def shaper_apply(self, pipe_name: str, bandwidth: str,
                     alias_name: str) -> dict:
        """Traffic Shaper: regla con origen = alias hacia una pipe (nivel 2).

        [verificar endpoint exacto de OPNsense shaper /api/firewall/shaper/...]
        Sigue el patrón de alias_util: HTTP 200 no implica éxito.
        """
        payload = {"shaper": {
            "name": pipe_name,
            "bandwidth": bandwidth,
            "source_alias": alias_name,
            "enabled": "1",
        }}
        r = self.session.post(
            self._url("/api/firewall/shaper/addItem"),
            json=payload, timeout=self.timeout)
        r.raise_for_status()
        body = r.json()
        if str(body.get("status", "")).lower() not in ("ok", "done", "successful", ""):
            raise RuntimeError(
                f"shaper_apply: {body.get('status_msg', body)}")
        return body

    # --- Suricata/IDS configuración (AG6) --------------------------------
    def ids_config(self, enable: bool = True, mode: str = "IDS",
                   interface: str = "WAN") -> dict:
        """Configura Suricata IDS/IPS en OPNsense.

        [verificar endpoint exacto /api/ids/... o vía config.xml base]
        """
        payload = {"ids": {
            "enabled": "1" if enable else "0",
            "mode": mode,           # IDS | IPS
            "interface": interface,
        }}
        r = self.session.post(
            self._url("/api/ids/set"), json=payload, timeout=self.timeout)
        r.raise_for_status()
        body = r.json()
        if str(body.get("status", "")).lower() not in ("ok", "done", "successful", ""):
            raise RuntimeError(f"ids_config: {body.get('status_msg', body)}")
        return body


    # --- NAT DNAT (nivel 3: desviar a honeypot) --------------------------
    def nat_dnat(self, alias_name: str, service_port: int,
                 honeypot_ip: str) -> dict:
        """Regla DNAT: origen = alias, destino = honeypot (nivel 3).

        Desvía el tráfico de las IPs del alias hacia el honeypot en el
        servicio indicado.

        [verificar endpoint exacto de OPNsense NAT /api/firewall/nat/...]
        """
        payload = {"nat": {
            "rule": {
                "source": alias_name,
                "destination_port": str(service_port),
                "target": honeypot_ip,
                "enabled": "1",
                "descr": f"respuesta graduada nivel 3 -> {honeypot_ip}",
            }
        }}
        r = self.session.post(
            self._url("/api/firewall/nat/addItem"),
            json=payload, timeout=self.timeout)
        r.raise_for_status()
        body = r.json()
        if str(body.get("status", "")).lower() not in ("ok", "done", "successful", ""):
            raise RuntimeError(f"nat_dnat: {body.get('status_msg', body)}")
        return body

    # --- regla block (nivel 4: bloqueo acotado y breve) ------------------
    def rule_block(self, alias_name: str, service_port: int) -> dict:
        """Regla block: origen = alias, destino = servicio (nivel 4).

        Bloquea el tráfico del alias hacia el servicio. El sensor debe
        retirar la IP del alias tras el TTL.

        [verificar endpoint exacto de OPNsense reglas /api/firewall/rule/...]
        """
        payload = {"rule": {
            "source": alias_name,
            "destination_port": str(service_port),
            "action": "block",
            "enabled": "1",
            "descr": f"respuesta graduada nivel 4 (alias {alias_name})",
        }}
        r = self.session.post(
            self._url("/api/firewall/rule/addItem"),
            json=payload, timeout=self.timeout)
        r.raise_for_status()
        body = r.json()
        if str(body.get("status", "")).lower() not in ("ok", "done", "successful", ""):
            raise RuntimeError(f"rule_block: {body.get('status_msg', body)}")
        return body

if __name__ == "__main__":
    cli = OPNsenseClient()
    states = cli.query_states()
    print(f"estados actuales: {len(states)}")
