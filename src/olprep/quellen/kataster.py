"""Austrian cadastre (BEV): land use polygons (Nutzungsflächen) from the official vector tiles.

    https://kataster.bev.gv.at/tiles/kataster/{z}/{x}/{y}.pbf
Mapbox Vector Tiles, EPSG:3857, updated daily, centimetre accuracy at zoom 16 according to BEV,
CC BY 4.0. Only the tiles of the map area are downloaded. Layer "nfl", attribute "ns" = kind
of land use. Codes and accuracy: documentation/datenquellen.md.

Neighbouring tiles overlap by a few metres and cut polygons at that border. All polygons of a
kind are therefore merged in one integer grid (1 unit = 1/65536 tile, less than 1 cm).
"""

from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pyproj
import requests
import shapely
from requests.adapters import HTTPAdapter
from shapely.geometry import Polygon
from urllib3.util.retry import Retry

from .netz import USER_AGENT

URL = "https://kataster.bev.gv.at/tiles/kataster/{z}/{x}/{y}.pbf"
ZOOM = 16
EXTENT = 65536                      # units per tile
HALF_WORLD_M = 20037508.342789244   # EPSG:3857
TIMEOUT = (5, 30)
THREADS = 6


def kacheln(bbox: tuple[float, float, float, float]) -> list[tuple[int, int]]:
    """Tiles (x, y) at ZOOM that cover bbox (west, south, east, north in degrees)."""
    west, south, east, north = bbox
    n = 2 ** ZOOM

    def col(lon):
        return int((lon + 180) / 360 * n)

    def row(lat):
        return int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)

    return [(x, y) for x in range(col(west), col(east) + 1) for y in range(row(north), row(south) + 1)]


def flaechen(bounds: tuple[float, float, float, float], epsg: int) -> dict[int, object]:
    """Land use in bounds (map CRS): {ns: merged Polygon or MultiPolygon in the map CRS}.
    Raises requests.RequestException if the server does not deliver, ValueError if a tile
    is damaged."""
    bbox = pyproj.Transformer.from_crs(epsg, 4326, always_xy=True).transform_bounds(*bounds, densify_pts=21)
    liste = kacheln(bbox)
    with requests.Session() as s:
        s.headers["User-Agent"] = USER_AGENT
        s.mount("https://", HTTPAdapter(max_retries=Retry(
            total=2, backoff_factor=0.5, status_forcelist=(500, 502, 503, 504))))
        with ThreadPoolExecutor(THREADS) as pool:
            inhalte = list(pool.map(lambda k: _laden(s, *k), liste))
    return zusammenfuegen(dict(zip(liste, inhalte)), bounds, epsg)


def _laden(session, x: int, y: int) -> bytes:
    r = session.get(URL.format(z=ZOOM, x=x, y=y), timeout=TIMEOUT)
    if r.status_code in (204, 404):         # no data (outside Austria)
        return b""
    r.raise_for_status()
    return r.content


def zusammenfuegen(inhalte: dict[tuple[int, int], bytes], bounds, epsg: int) -> dict[int, object]:
    """Merge the polygons of all tiles per kind, project them to epsg and clip to bounds."""
    if not inhalte:
        return {}
    x0, y0 = min(x for x, _ in inhalte), min(y for _, y in inhalte)
    gruppen: dict[int, list[Polygon]] = {}
    for (x, y), daten in inhalte.items():
        for ns, poly in nutzungsflaechen(daten):
            gruppen.setdefault(ns, []).append(
                shapely.transform(poly, lambda c: c + ((x - x0) * EXTENT, (y - y0) * EXTENT)))

    einheit = 2 * HALF_WORLD_M / 2 ** ZOOM / EXTENT
    zur_karte = pyproj.Transformer.from_crs(3857, epsg, always_xy=True)

    def projizieren(c: np.ndarray) -> np.ndarray:
        return np.column_stack(zur_karte.transform(
            (x0 * EXTENT + c[:, 0]) * einheit - HALF_WORLD_M, HALF_WORLD_M - (y0 * EXTENT + c[:, 1]) * einheit))

    rahmen = shapely.box(*bounds)
    out = {}
    for ns, polys in sorted(gruppen.items()):
        # simplify by 1 unit: removes the extra points where the tiles met
        geom = shapely.union_all(shapely.make_valid(polys)).simplify(1.0)
        geom = nur_flaechen(shapely.make_valid(shapely.transform(geom, projizieren)).intersection(rahmen))
        if not geom.is_empty:
            out[ns] = geom
    return out


def nur_flaechen(geom):
    """The area parts of a geometry (intersections can also leave points and lines)."""
    teile = [p for p in shapely.get_parts(geom, return_index=False)]
    teile = [q for p in teile for q in shapely.get_parts(p) if q.geom_type == "Polygon"]
    return shapely.union_all(teile) if teile else Polygon()


# --- Mapbox Vector Tile (protobuf), only what is needed here -------------------------
# https://github.com/mapbox/vector-tile-spec/tree/master/2.1

def nutzungsflaechen(daten: bytes) -> list[tuple[int, Polygon]]:
    """(ns, polygon in tile units, y downwards) for every land use polygon of a tile."""
    out = []
    for nr, layer in _felder(daten):
        if nr != 3:
            continue
        name, extent, keys, values, features = "", 4096, [], [], []
        for k, v in _felder(layer):
            if k == 1:
                name = v.decode()
            elif k == 2:
                features.append(v)
            elif k == 3:
                keys.append(v.decode())
            elif k == 4:
                values.append(_wert(v))
            elif k == 5:
                extent = v
        if name != "nfl":
            continue
        if extent != EXTENT:
            raise ValueError(f"Kataster-Kachel mit unerwarteter Auflösung {extent}")
        for f in features:
            tags, geometrie, typ = [], [], 0
            for k, v in _felder(f):
                if k == 2:
                    tags = _zahlen(v)
                elif k == 3:
                    typ = v
                elif k == 4:
                    geometrie = _zahlen(v)
            attribute = {keys[a]: values[b] for a, b in zip(tags[::2], tags[1::2])}
            if typ == 3 and isinstance(attribute.get("ns"), int):
                out += [(attribute["ns"], p) for p in _polygone(geometrie)]
    return out


def _varint(b: bytes, i: int) -> tuple[int, int]:
    ergebnis = schieben = 0
    while True:
        if i >= len(b):
            raise ValueError("Kataster-Kachel unvollständig")
        c = b[i]
        i += 1
        ergebnis |= (c & 0x7F) << schieben
        if c < 0x80:
            return ergebnis, i
        schieben += 7


def _felder(b: bytes):
    """(field number, value) of a protobuf message; value is int or bytes."""
    i = 0
    while i < len(b):
        kopf, i = _varint(b, i)
        art = kopf & 7
        if art == 0:
            wert, i = _varint(b, i)
        elif art in (1, 2, 5):
            n = 8 if art == 1 else 4
            if art == 2:
                n, i = _varint(b, i)
            wert = b[i:i + n]
            i += n
            if i > len(b):
                raise ValueError("Kataster-Kachel unvollständig")
        else:
            raise ValueError("Kataster-Kachel nicht lesbar")
        yield kopf >> 3, wert


def _zahlen(b: bytes) -> list[int]:
    out, i = [], 0
    while i < len(b):
        v, i = _varint(b, i)
        out.append(v)
    return out


def _zigzag(n: int) -> int:
    return (n >> 1) ^ -(n & 1)


def _wert(b: bytes):
    """Attribute value: integers and strings; other types are not needed (None)."""
    for k, v in _felder(b):
        if k == 1:
            return v.decode()
        if k in (4, 5):
            return v
        if k == 6:
            return _zigzag(v)
    return None


def _polygone(befehle: list[int]) -> list[Polygon]:
    ringe, ring, x, y, i = [], [], 0, 0, 0
    while i < len(befehle):
        befehl, anzahl = befehle[i] & 7, befehle[i] >> 3
        i += 1
        if befehl == 7:                     # close path
            ringe.append(ring)
            ring = []
            continue
        for _ in range(anzahl):
            x += _zigzag(befehle[i])
            y += _zigzag(befehle[i + 1])
            i += 2
            if befehl == 1:                 # move to: new ring
                ring = [(x, y)]
            else:
                ring.append((x, y))
    # positive area (y downwards) = outer ring, negative = hole of the ring before
    paare: list[tuple[list, list]] = []
    for r in ringe:
        if len(r) < 3:
            continue
        flaeche = sum(r[j - 1][0] * r[j][1] - r[j][0] * r[j - 1][1] for j in range(len(r)))
        if flaeche > 0:
            paare.append((r, []))
        elif flaeche < 0 and paare:
            paare[-1][1].append(r)
    return [Polygon(a, l) for a, l in paare]
