"""Flächen-Mehrzweckkarte (FMZK) of the City of Vienna: land use polygons, EPSG:31256.

The city's WFS layers ogdwien:FMZK* return server errors (checked 2026-12-04 and 2026-12-07);
the data is read from the GeoPackage download instead (one file for all of Vienna, about
1.6 GB unpacked, CC BY 4.0, "Datenquelle: Stadt Wien – data.wien.gv.at"):
    https://www.wien.gv.at/ma41datenviewer/downloads/Wien/FMZK/FMZK_WIEN_20260112_GP.zip
Location: environment variable OLPREP_FMZK, otherwise <cache>/fmzk/FMZK_WIEN_GP.gpkg. Without
the file (cloud) the polygons come from our own 1 km tiles in the data storage
(quellen/datenablage.py), built monthly by olprep.aufbereitung.fmzk_kacheln:
    fmzk/aktuell.json                         manifest: date, folder, tiles
    fmzk/<date>/k/<ix>_<iy>.json.gz           [[id, F_KLASSE, KLASSE_SUB, WKB base64], ...]
See documentation/datenquellen.md.

The GeoPackage is read with sqlite3 and its R-tree index (no GDAL vector driver needed).
Some polygons contain circular arcs (CurvePolygon); they are approximated by straight
segments deviating at most MAX_DEVIATION_M from the arc.
"""

from __future__ import annotations

import base64
import gzip
import json
import math
import os
import sqlite3
import struct
from dataclasses import dataclass
from pathlib import Path

import shapely
from shapely.geometry import Polygon

from .datenablage import ablage
from .netz import CACHE_DIR

URL = "https://www.wien.gv.at/ma41datenviewer/downloads/Wien/FMZK/FMZK_WIEN_20260112_GP.zip"
MAX_DEVIATION_M = 0.01


def gpkg_path() -> Path:
    return Path(os.environ.get("OLPREP_FMZK", CACHE_DIR / "fmzk" / "FMZK_WIEN_GP.gpkg"))


KACHEL_M = 1000


def available() -> bool:
    if gpkg_path().is_file():
        return True
    a = ablage()
    return a is not None and a.lesen("fmzk/aktuell.json") is not None


@dataclass
class Flaeche:
    klasse: int            # F_KLASSE, land use class (see verarbeitung/fmzk.py)
    sub: int | None        # KLASSE_SUB, use of the ground below overlapping areas
    geom: Polygon          # EPSG:31256
    id: int = 0            # row id in the GeoPackage (a polygon can be in several tiles)


def flaechen(bounds: tuple[float, float, float, float], path: Path | None = None) -> list[Flaeche]:
    """All FMZK polygons whose bounding box touches bounds (EPSG:31256)."""
    path = path or gpkg_path()
    if path.is_file():
        return _aus_gpkg(bounds, path)
    return _aus_kacheln(bounds)


def _aus_gpkg(bounds, path: Path) -> list[Flaeche]:
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        (table,) = con.execute("select table_name from gpkg_contents where data_type = 'features'").fetchone()
        xmin, ymin, xmax, ymax = bounds
        rows = con.execute(
            f'select f.id, f.F_KLASSE, f.KLASSE_SUB, f.geom from "{table}" f '
            f'join "rtree_{table}_geom" r on f.id = r.id '
            "where r.maxx >= ? and r.minx <= ? and r.maxy >= ? and r.miny <= ?",
            (xmin, xmax, ymin, ymax)).fetchall()
    finally:
        con.close()
    out = []
    for fid, klasse, sub, blob in rows:
        geom = gpkg_geometry(blob)
        if geom is not None and not geom.is_empty:
            out.append(Flaeche(int(klasse), int(sub) if sub else None, geom, int(fid)))
    return out


def kacheln(bounds) -> list[tuple[int, int]]:
    xmin, ymin, xmax, ymax = bounds
    return [(x, y) for x in range(math.floor(xmin / KACHEL_M), math.floor(xmax / KACHEL_M) + 1)
            for y in range(math.floor(ymin / KACHEL_M), math.floor(ymax / KACHEL_M) + 1)]


def _aus_kacheln(bounds) -> list[Flaeche]:
    a = ablage()
    manifest = json.loads(a.lesen("fmzk/aktuell.json"))
    vorhanden = set(manifest["kacheln"])
    xmin, ymin, xmax, ymax = bounds
    gesehen, out = set(), []
    for ix, iy in kacheln(bounds):
        name = f"{ix}_{iy}"
        if name not in vorhanden:
            continue
        for fid, klasse, sub, wkb in json.loads(gzip.decompress(a.lesen(f"{manifest['ordner']}/k/{name}.json.gz"))):
            if fid in gesehen:
                continue
            geom = shapely.from_wkb(base64.b64decode(wkb))
            bx0, by0, bx1, by1 = geom.bounds
            if bx1 >= xmin and bx0 <= xmax and by1 >= ymin and by0 <= ymax:
                gesehen.add(fid)
                out.append(Flaeche(klasse, sub, geom, fid))
    return out


# --- GeoPackage geometry blobs ---------------------------------------------------

def gpkg_geometry(blob: bytes):
    """Shapely geometry from a GeoPackage blob (header + WKB); curves are linearised."""
    flags = blob[3]
    envelope = (0, 32, 48, 48, 64)[(flags >> 1) & 7]
    wkb = bytes(blob[8 + envelope:])
    if _wkb_type(wkb, 0)[0] in (1, 2, 3, 4, 5, 6, 7):
        geom = shapely.from_wkb(wkb)
    else:
        geom, _ = _read(wkb, 0)
    # a few source polygons are self-intersecting; keep only their area parts
    if not geom.is_valid:
        geom = shapely.make_valid(geom)
        parts = [p for p in getattr(geom, "geoms", [geom]) if p.geom_type in ("Polygon", "MultiPolygon")]
        geom = shapely.union_all(parts) if parts else Polygon()
    return geom


def _wkb_type(wkb: bytes, pos: int) -> tuple[int, str]:
    order = "<" if wkb[pos] == 1 else ">"
    t = struct.unpack_from(order + "I", wkb, pos + 1)[0]
    return t % 1000, order          # ISO WKB: +1000 Z, +2000 M, +3000 ZM


def _dims(wkb: bytes, pos: int) -> int:
    order = "<" if wkb[pos] == 1 else ">"
    t = struct.unpack_from(order + "I", wkb, pos + 1)[0]
    return {0: 2, 1: 3, 2: 3, 3: 4}[t // 1000]


def _points(wkb, pos, order, dims) -> tuple[list[tuple[float, float]], int]:
    (n,) = struct.unpack_from(order + "I", wkb, pos)
    pos += 4
    pts = []
    for _ in range(n):
        v = struct.unpack_from(order + "d" * dims, wkb, pos)
        pts.append((v[0], v[1]))
        pos += 8 * dims
    return pts, pos


def _curve(wkb, pos) -> tuple[list[tuple[float, float]], int]:
    """LineString (2), CircularString (8) or CompoundCurve (9) -> point list."""
    t, order = _wkb_type(wkb, pos)
    dims = _dims(wkb, pos)
    pos += 5
    if t == 2:
        return _points(wkb, pos, order, dims)
    if t == 8:
        pts, pos = _points(wkb, pos, order, dims)
        out = [pts[0]]
        for i in range(0, len(pts) - 2, 2):
            out += arc(pts[i], pts[i + 1], pts[i + 2])[1:]
        return out, pos
    if t == 9:
        (n,) = struct.unpack_from(order + "I", wkb, pos)
        pos += 4
        out: list[tuple[float, float]] = []
        for _ in range(n):
            part, pos = _curve(wkb, pos)
            out += part if not out else part[1:]
        return out, pos
    raise ValueError(f"WKB curve type {t} not supported")


def _read(wkb, pos):
    """Polygon (3), CurvePolygon (10), MultiPolygon (6), MultiSurface (12)."""
    t, order = _wkb_type(wkb, pos)
    dims = _dims(wkb, pos)
    pos += 5
    if t in (3, 10):
        (n,) = struct.unpack_from(order + "I", wkb, pos)
        pos += 4
        rings = []
        for _ in range(n):
            if t == 3:
                ring, pos = _points(wkb, pos, order, dims)
            else:
                ring, pos = _curve(wkb, pos)
            rings.append(ring)
        # degenerate rings (fewer than 4 points after linearising) are dropped
        holes = [r for r in rings[1:] if len(r) >= 4]
        poly = Polygon(rings[0], holes) if rings and len(rings[0]) >= 4 else Polygon()
        return poly, pos
    if t in (6, 12):
        (n,) = struct.unpack_from(order + "I", wkb, pos)
        pos += 4
        parts = []
        for _ in range(n):
            g, pos = _read(wkb, pos)
            parts.append(g)
        return shapely.union_all(parts), pos
    raise ValueError(f"WKB surface type {t} not supported")


def arc(p0, p1, p2, max_dev: float = MAX_DEVIATION_M) -> list[tuple[float, float]]:
    """Points on the circular arc from p0 through p1 to p2 (straight line if collinear)."""
    (x0, y0), (x1, y1), (x2, y2) = p0, p1, p2
    if p0 == p2 and p0 != p1:
        # full circle: p1 is the opposite point
        ux, uy = (x0 + x1) / 2, (y0 + y1) / 2
        r = math.hypot(x0 - ux, y0 - uy)
        a0 = math.atan2(y0 - uy, x0 - ux)
        step = 2 * math.acos(max(0.0, 1 - max_dev / r)) if r > max_dev else math.pi / 2
        n = max(8, math.ceil(2 * math.pi / max(step, 1e-6)))
        pts = [(ux + r * math.cos(a0 + 2 * math.pi * i / n), uy + r * math.sin(a0 + 2 * math.pi * i / n))
               for i in range(n + 1)]
        pts[0] = pts[-1] = p0
        return pts
    d = 2 * (x0 * (y1 - y2) + x1 * (y2 - y0) + x2 * (y0 - y1))
    if abs(d) < 1e-12:
        return [p0, p2] if p0 != p2 else [p0]
    ux = ((x0**2 + y0**2) * (y1 - y2) + (x1**2 + y1**2) * (y2 - y0) + (x2**2 + y2**2) * (y0 - y1)) / d
    uy = ((x0**2 + y0**2) * (x2 - x1) + (x1**2 + y1**2) * (x0 - x2) + (x2**2 + y2**2) * (x1 - x0)) / d
    r = math.hypot(x0 - ux, y0 - uy)
    a0, a1, a2 = (math.atan2(y - uy, x - ux) for x, y in (p0, p1, p2))
    # sweep from a0 to a2 in the direction that passes a1
    ccw = (a1 - a0) % (2 * math.pi) <= (a2 - a0) % (2 * math.pi) if p0 != p2 else True
    sweep = (a2 - a0) % (2 * math.pi) if ccw else -((a0 - a2) % (2 * math.pi))
    if p0 == p2:
        sweep = 2 * math.pi
    step = 2 * math.acos(max(0.0, 1 - max_dev / r)) if r > max_dev else math.pi / 2
    n = max(2, math.ceil(abs(sweep) / max(step, 1e-6)))
    pts = [(ux + r * math.cos(a0 + sweep * i / n), uy + r * math.sin(a0 + sweep * i / n)) for i in range(n + 1)]
    pts[0], pts[-1] = p0, p2
    return pts
