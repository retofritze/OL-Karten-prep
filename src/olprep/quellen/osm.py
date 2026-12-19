"""OpenStreetMap data for a map area, in Overpass "out geom" form (elements with geometry).

First choice since 2026-12-19: our own monthly tiles of the Geofabrik extract of Austria
(quellen/osm_kacheln.py), because the public Overpass servers were mostly unreachable.
Outside Austria, or without tiles, the online services are used.
Overpass is the intended service for read-only use. Several public servers are tried in
order (the main one was down on 2026-11-02 and 2026-11-29). Locally, the OSM editing API is
a last fallback for the small map areas; on the public website it is not allowed.
"""

from __future__ import annotations

import os
import time
from typing import Callable

import requests

from . import osm_kacheln
from .datenablage import ablage
from .netz import USER_AGENT, QuelleNichtErreichbar

# Public Overpass servers, tried in this order (checked 2026-11-29, datenquellen.md):
# private.coffee: Austrian non-profit, free, no rate limit, use in projects explicitly allowed;
# overpass-api.de: the main instance; kumi.systems: well-known free instance.
# Not used: maps.mail.ru (answered, but returned no buildings in Vienna).
OVERPASS = (
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
)
if os.environ.get("OLPREP_OVERPASS"):              # comma-separated list, e.g. to test or to drop a server
    OVERPASS = tuple(u.strip() for u in os.environ["OLPREP_OVERPASS"].split(",") if u.strip())
OVERPASS_ZEIT_S = 180           # all servers together; a hanging server must not block the job
SERVER_ZEIT_S = 60              # per server (normal answers take 5-30 s); the last one gets all that is left
OSM_API = "https://api.openstreetmap.org/api/0.6"


class OsmNichtErreichbar(QuelleNichtErreichbar):
    """Overpass is down and the OSM API fallback is not allowed (public website)."""

    def __init__(self, text: str | None = None):
        super().__init__("osm", text)


def api_fallback_allowed() -> bool:
    """The OSM editing API may serve as fallback for single users only, not for a public
    website (OSM API usage policy). Set OLPREP_OSM_API_ERSATZ=0 in the cloud."""
    return os.environ.get("OLPREP_OSM_API_ERSATZ", "1") != "0"


def download(bbox_wgs84: tuple[float, float, float, float], keys: list[str],
             wanted: Callable[[dict[str, str]], bool]) -> dict:
    """All objects with one of the OSM keys (e.g. 'highway') in the area.

    wanted(tags): whether an object is used at all; only needed by the fallback to
    complete multipolygons that reach outside the area.
    """
    a = ablage()
    if a is not None:
        try:
            data = osm_kacheln.laden(bbox_wgs84, keys, a)
        except Exception as err:           # storage trouble must not stop the map: use the services
            print(f"  Eigene OSM-Kacheln nicht lesbar ({type(err).__name__}: {err}), frage Overpass")
            data = None
        if data is not None:
            print(f"  OpenStreetMap aus eigenen Kacheln geladen (Geofabrik-Auszug, Stand {data['stand']})")
            return data
    try:
        data = _overpass(bbox_wgs84, keys)
    except (requests.RequestException, ValueError) as err:
        if not api_fallback_allowed():
            raise OsmNichtErreichbar("OpenStreetMap ist gerade nicht erreichbar (alle Overpass-Server "
                                     "gestört). Du kannst die Karte ohne OpenStreetMap erstellen "
                                     "oder es später noch einmal versuchen.") from err
        print(f"  Overpass nicht erreichbar ({err}), lade über die OSM-API")
        data = _osm_api(bbox_wgs84, wanted)
    return data


def overpass_query(bbox_wgs84, keys: list[str]) -> str:
    w, s, e, n = bbox_wgs84
    bb = f"({s:.6f},{w:.6f},{n:.6f},{e:.6f})"
    parts = "".join(f'node["{k}"]{bb};way["{k}"]{bb};relation["{k}"]["type"="multipolygon"]{bb};'
                    for k in keys)
    return f"[out:json][timeout:90];({parts});out geom;"


def _overpass(bbox_wgs84, keys: list[str], servers=OVERPASS, budget_s: float = OVERPASS_ZEIT_S,
              post=requests.post, clock=time.monotonic) -> dict:
    """Ask the servers in order until one answers with data. Raises the last error."""
    query = overpass_query(bbox_wgs84, keys)
    deadline = clock() + budget_s
    last: Exception = requests.ConnectionError("no Overpass server tried")
    for i, url in enumerate(servers):
        remaining = deadline - clock()
        if remaining < 15:
            break
        letzter = i == len(servers) - 1
        try:
            r = post(url, data={"data": query}, headers={"User-Agent": USER_AGENT},
                     timeout=(10, remaining if letzter else min(SERVER_ZEIT_S, remaining)))
            r.raise_for_status()
            data = r.json()
            # a server under load may answer 200 with a "runtime error" remark and no data
            if "runtime error" in str(data.get("remark", "")).lower():
                raise ValueError(data["remark"])
            print(f"  OpenStreetMap über Overpass geladen ({url.split('/')[2]})")
            return data
        except (requests.RequestException, ValueError) as err:
            print(f"  Overpass {url.split('/')[2]} nicht erreichbar ({type(err).__name__})")
            last = err
    raise last


def _api_get(path: str, **params) -> list[dict]:
    r = requests.get(f"{OSM_API}/{path}", params=params, headers={"User-Agent": USER_AGENT}, timeout=120)
    r.raise_for_status()
    return r.json()["elements"]


def _osm_api(bbox_wgs84, wanted: Callable[[dict[str, str]], bool]) -> dict:
    """/map call (split into quarters if the area has too many nodes), incomplete
    multipolygons completed with /relation/<id>/full, converted to "out geom" form."""
    elements: dict[tuple[str, int], dict] = {}

    def fetch(w, s, e, n, depth=0):
        try:
            for el in _api_get("map.json", bbox=f"{w:.6f},{s:.6f},{e:.6f},{n:.6f}"):
                elements[(el["type"], el["id"])] = el
        except requests.HTTPError as err:
            if err.response.status_code != 400 or depth > 3:
                raise
            mx, my = (w + e) / 2, (s + n) / 2       # too many nodes: split
            for b in ((w, s, mx, my), (mx, s, e, my), (w, my, mx, n), (mx, my, e, n)):
                fetch(*b, depth + 1)

    fetch(*bbox_wgs84)
    for (typ, oid), el in list(elements.items()):
        if (typ == "relation" and el.get("tags", {}).get("type") == "multipolygon"
                and wanted(el["tags"])
                and any(("way", m["ref"]) not in elements for m in el["members"] if m["type"] == "way")):
            try:
                for sub in _api_get(f"relation/{oid}/full.json"):
                    elements.setdefault((sub["type"], sub["id"]), sub)
            except requests.RequestException as err:
                print(f"  Fläche relation/{oid} unvollständig ({err}), übersprungen")

    nodes = {oid: el for (typ, oid), el in elements.items() if typ == "node"}
    ways = {}
    out = []
    for (typ, oid), el in elements.items():
        if typ == "way":
            geom = [{"lat": nodes[r]["lat"], "lon": nodes[r]["lon"]} for r in el["nodes"] if r in nodes]
            ways[oid] = geom
            if el.get("tags"):
                out.append({"type": "way", "id": oid, "tags": el["tags"], "geometry": geom})
        elif typ == "node" and el.get("tags"):
            out.append(el)
    for (typ, oid), el in elements.items():
        if typ == "relation" and el.get("tags", {}).get("type") == "multipolygon":
            members = [{**m, "geometry": ways[m["ref"]]} for m in el["members"]
                       if m["type"] == "way" and m["ref"] in ways]
            out.append({"type": "relation", "id": oid, "tags": el["tags"], "members": members})
    return {"elements": out, "source": "api.openstreetmap.org"}
