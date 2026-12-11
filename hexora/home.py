"""Smart home: Philips Hue (talks to the bridge on your network directly) and Home Assistant
(which in turn reaches Tuya, Xiaomi, IKEA, Shelly and most other brands).

Nothing here needs a cloud account from Hexora's side: Hue pairs with the bridge's own button,
Home Assistant with a token you create in your own Home Assistant.
"""

from __future__ import annotations

import json
import urllib.request

COLORS = {"kirmizi": ("red", 0), "mavi": ("blue", 46920), "yesil": ("green", 25500), "sari": ("yellow", 12750),
          "turuncu": ("orange", 5000), "mor": ("purple", 50000), "pembe": ("pink", 56100), "beyaz": ("white", None),
          "sicak": ("warm", None), "soguk": ("cold", None), "turkuaz": ("turquoise", 33000), "lacivert": ("navy", 46000)}


def _http(method: str, url: str, body=None, headers=None, timeout: float = 5):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    return json.loads(raw) if raw else {}


# ------------------------------------------------------------------ Philips Hue
def hue_discover() -> list[str]:
    """Bridge addresses on this network (Philips' discovery service, then nothing else needed)."""
    try:
        return [b["internalipaddress"] for b in _http("GET", "https://discovery.meethue.com", timeout=6)]
    except Exception:
        return []


def hue_pair(ip: str) -> str | None:
    """Call right after the round button on the bridge was pressed. Returns the key to keep."""
    try:
        r = _http("POST", f"http://{ip}/api", {"devicetype": "hexora#pc"})
        for item in r:
            if "success" in item:
                return item["success"]["username"]
    except Exception:
        pass
    return None


class Home:
    def __init__(self, cfg: dict):
        self.cfg = cfg   # {"hue_ip", "hue_key", "ha_url", "ha_token"}

    # ---------------------------------------------------------------- listing
    def devices(self) -> list[dict]:
        """Everything that can be switched: {id, name, kind: light|room|switch|climate, system}."""
        out = []
        c = self.cfg
        if c.get("hue_ip") and c.get("hue_key"):
            base = f"http://{c['hue_ip']}/api/{c['hue_key']}"
            try:
                for gid, g in _http("GET", base + "/groups").items():
                    if g.get("type") in ("Room", "Zone"):
                        out.append({"id": f"hue:g:{gid}", "name": g["name"], "kind": "room", "system": "hue"})
                for lid, li in _http("GET", base + "/lights").items():
                    out.append({"id": f"hue:l:{lid}", "name": li["name"], "kind": "light", "system": "hue"})
            except Exception:
                pass
        if c.get("ha_url") and c.get("ha_token"):
            try:
                states = _http("GET", c["ha_url"].rstrip("/") + "/api/states",
                               headers={"Authorization": "Bearer " + c["ha_token"]}, timeout=8)
                for s in states:
                    eid = s["entity_id"]
                    domain = eid.split(".")[0]
                    if domain in ("light", "switch", "fan", "climate", "cover", "media_player"):
                        name = s.get("attributes", {}).get("friendly_name") or eid
                        kind = {"light": "light", "climate": "climate"}.get(domain, "switch")
                        out.append({"id": f"ha:{eid}", "name": name, "kind": kind, "system": "ha"})
            except Exception:
                pass
        return out

    # ---------------------------------------------------------------- doing
    def set(self, ids: list[str], on: bool | None = None, bri: int | None = None, color: str | None = None,
            temp: float | None = None) -> int:
        """Switch devices; bri is 0-100. Returns how many answered."""
        done = 0
        c = self.cfg
        for i in ids:
            try:
                if i.startswith("hue:"):
                    _sys, kind, num = i.split(":", 2)
                    state = {}
                    if on is not None:
                        state["on"] = on
                    if bri is not None:
                        state.update(on=bri > 0, bri=max(1, min(254, round(bri * 2.54))))
                    if color:
                        name, hue = COLORS.get(color, (None, None))
                        if hue is not None:
                            state.update(on=True, hue=hue, sat=254)
                        elif name in ("white", "cold"):
                            state.update(on=True, ct=200 if name == "cold" else 300)
                        elif name == "warm":
                            state.update(on=True, ct=454)
                    path = f"/groups/{num}/action" if kind == "g" else f"/lights/{num}/state"
                    _http("PUT", f"http://{c['hue_ip']}/api/{c['hue_key']}{path}", state)
                    done += 1
                elif i.startswith("ha:"):
                    eid = i[3:]
                    domain = eid.split(".")[0]
                    hdr = {"Authorization": "Bearer " + c["ha_token"]}
                    base = c["ha_url"].rstrip("/") + "/api/services/"
                    if domain == "climate" and temp is not None:
                        _http("POST", base + "climate/set_temperature", {"entity_id": eid, "temperature": temp}, hdr)
                    elif domain == "light" and (bri is not None or color) and on is not False:
                        body = {"entity_id": eid}
                        if bri is not None:
                            body["brightness_pct"] = bri
                        if color:
                            name = COLORS.get(color, (None, None))[0]
                            if name in ("warm", "cold"):
                                body["color_temp_kelvin"] = 2700 if name == "warm" else 6000
                            elif name:
                                body["color_name"] = name
                        _http("POST", base + "light/turn_on", body, hdr)
                    else:
                        svc = "turn_on" if on is not False else "turn_off"
                        if domain == "cover":
                            svc = "open_cover" if on is not False else "close_cover"
                        _http("POST", base + f"{domain}/{svc}", {"entity_id": eid}, hdr)
                    done += 1
            except Exception:
                continue
        return done
