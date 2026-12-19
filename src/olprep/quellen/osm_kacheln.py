"""OpenStreetMap from our own tiles of the Geofabrik extract of Austria, in Overpass "out geom" form.

Why: the public Overpass servers were reachable only 3-12 % of the time in the monitoring
(2026-12-08 to 2026-12-19), and the OSM editing API must not serve a public website.
The tiles are built monthly by olprep.aufbereitung.osm_kacheln:

    osm/aktuell.json                      manifest: date of the extract, folder, tiles, area
    osm/<date>/k/<ix>_<iy>.json.gz        {"elements": [...]} of one tile (0.1° x 0.05°)
    osm/<date>/r/<id>.json.gz             very large multipolygons, stored once

An object is stored in every tile its bounding box touches. Reading an area returns the
objects whose bounding box intersects it, like Overpass (clipping follows later).
"""

from __future__ import annotations

import gzip
import json
import math

from shapely.geometry import box, shape

from .datenablage import Ablage

KACHEL_LON = 0.1        # degrees; about 7.4 km in Austria
KACHEL_LAT = 0.05       # about 5.6 km


def kachel(lon: float, lat: float) -> tuple[int, int]:
    return math.floor(lon / KACHEL_LON), math.floor(lat / KACHEL_LAT)


def kacheln(bbox: tuple[float, float, float, float]) -> list[tuple[int, int]]:
    w, s, e, n = bbox
    (x0, y0), (x1, y1) = kachel(w, s), kachel(e, n)
    return [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]


def name(ix: int, iy: int) -> str:
    return f"{ix}_{iy}"


def element_bbox(el: dict) -> tuple[float, float, float, float] | None:
    if el["type"] == "node":
        return el["lon"], el["lat"], el["lon"], el["lat"]
    pts = el.get("geometry") or [p for m in el.get("members", []) for p in m.get("geometry") or []]
    if not pts:
        return None
    lons = [p["lon"] for p in pts]
    lats = [p["lat"] for p in pts]
    return min(lons), min(lats), max(lons), max(lats)


def _schneidet(a, b) -> bool:
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def abgedeckt(bbox_wgs84: tuple[float, float, float, float], ablage: Ablage) -> bool:
    """Whether our tiles exist and cover the whole area (then no online service is needed)."""
    roh = ablage.lesen("osm/aktuell.json")
    return roh is not None and shape(json.loads(roh)["gebiet"]).contains(box(*bbox_wgs84))


def laden(bbox_wgs84: tuple[float, float, float, float], keys: list[str], ablage: Ablage) -> dict | None:
    """Objects with one of the keys in the area, or None if there are no tiles for it (no
    tiles built yet, or the area is not completely inside the extract)."""
    roh = ablage.lesen("osm/aktuell.json")
    if roh is None:
        return None
    manifest = json.loads(roh)
    if not shape(manifest["gebiet"]).contains(box(*bbox_wgs84)):
        return None
    vorhanden = set(manifest["kacheln"])
    ordner = manifest["ordner"]
    schluessel = set(keys)
    gesehen: set[tuple[str, int]] = set()
    out = []
    for ix, iy in kacheln(bbox_wgs84):
        if name(ix, iy) not in vorhanden:
            continue                                # no objects in this tile
        daten = ablage.lesen(f"{ordner}/k/{name(ix, iy)}.json.gz")
        if daten is None:
            raise RuntimeError(f"OSM-Kachel {name(ix, iy)} fehlt in {ordner}")
        for el in json.loads(gzip.decompress(daten))["elements"]:
            key = (el["type"], el["id"])
            if key in gesehen:
                continue
            if el.get("ausgelagert"):               # large multipolygon stored once
                el = json.loads(gzip.decompress(ablage.lesen(f"{ordner}/r/{el['id']}.json.gz")))
            bb = element_bbox(el)
            tags = el.get("tags", {})
            if bb is None or not _schneidet(bb, bbox_wgs84) or not schluessel.intersection(tags):
                continue
            if el["type"] == "relation" and tags.get("type") != "multipolygon":
                continue
            gesehen.add(key)
            out.append(el)
    return {"elements": out, "source": "Geofabrik-Auszug Österreich", "stand": manifest["stand"]}
