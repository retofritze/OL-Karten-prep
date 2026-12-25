"""Flächen-Mehrzweckkarte (FMZK) of Vienna assigned to orienteering symbols.

Data comes from quellen.wien_fmzk. Each land use class (F_KLASSE, list in
https://www.wien.gv.at/pdf/ma41/fmzk-attribute-wertebereiche.pdf) gets an area symbol;
polygons with the same symbol are merged first, so that bounding lines only appear where the
use changes. Walls and low walls with fences are thin polygons (about 0.25 m); they are drawn as
lines along their centre line. Steps are single polygons per step; they are merged into areas.

Where the FMZK is used, OSM objects of the symbols listed in OSM_ERSETZT are skipped
(verarbeitung.osm.add_to_map); OSM still supplies paths, points and details the FMZK lacks.
"""

from __future__ import annotations

import math

import numpy as np
import shapely
from shapely.geometry import LineString, MultiPoint, Polygon, box
from shapely.ops import unary_union

from ..quellen.wien_fmzk import Flaeche
from .flaechen import papier, zeichnen

LINIE = "Linie"    # marker: draw the centre line of the polygon with this line symbol

# F_KLASSE -> symbol code per symbol set. Missing classes are not drawn (e.g. 31 street
# furniture, 91 pipelines, 99 unknown).
ZUORDNUNG: dict[str, dict[int, str | tuple[str, str]]] = {
    "ISSprOM 2019": {
        **dict.fromkeys((11, 14, 16, 19, 82, 83, 84, 86, 92), "521"),        # buildings, kiosks ...
        **dict.fromkeys((12, 13), "522"),                                    # overbuilding, canopy
        **dict.fromkeys((21, 22, 27, 28, 30, 32, 33), "501.10"),             # carriageway: heavy traffic
        **dict.fromkeys((23, 24, 25, 26, 39, 51, 59, 74), "501"),            # pavement, squares, steps
        29: "520",                                                           # railway (ÖBB) area
        **dict.fromkeys((41, 42, 43, 44, 49, 93), "301"),                    # water
        52: "405", 53: "403", 54: "412", 55: "414",
        **dict.fromkeys((57, 60, 62, 63), "520"),                            # cemetery, building site ...
        **dict.fromkeys((58, 61, 69), "401"),                                # lawn, sports field
        64: "213",
        71: (LINIE, "515"), 73: (LINIE, "518"),                               # walls, low wall with fence
        81: "521",
    },
    "ISOM 2017-2": {
        **dict.fromkeys((11, 14, 16, 19, 82, 83, 84, 86, 92), "521"),
        **dict.fromkeys((12, 13), "522"),
        # roads stay OSM lines (502-504) on forest maps; only squares and car parks as areas
        **dict.fromkeys((24, 25, 26, 51, 59, 74), "501"),
        29: "520",
        **dict.fromkeys((41, 42, 43, 44, 49, 93), "301"),
        52: "405", 53: "403", 54: "412", 55: "414",
        **dict.fromkeys((57, 60, 62, 63), "520"),
        **dict.fromkeys((58, 61, 69), "401"),
        64: "213",
        71: (LINIE, "515"), 73: (LINIE, "518"),
        81: "521",
    },
    # like forest maps; the ski set has no canopy, cultivated land or sand symbol. No walls and
    # fences: at 1:10 000 thousands of garden walls cover the whole map (tried 2026-12-25)
    "ISSkiOM 2019": {
        **dict.fromkeys((11, 14, 16, 19, 81, 82, 83, 84, 86, 92), "521"),
        **dict.fromkeys((24, 25, 26, 51, 59, 74), "501"),
        29: "520",
        **dict.fromkeys((41, 42, 43, 44, 49, 93), "301.2"),
        52: "405", 53: "403", 54: "401", 55: "414",
        **dict.fromkeys((57, 60, 62, 63), "520"),
        **dict.fromkeys((58, 61, 69), "401"),
    },
    # other numbers than ISOM: 526 building. No walls as on ski maps. No out-of-bounds areas
    # (cemeteries, building sites, railway stay empty); roads are drawn by hand as lines
    "ISMTBOM": {
        **dict.fromkeys((11, 14, 16, 19, 81, 82, 83, 84, 86, 92), "526"),
        **dict.fromkeys((24, 25, 26, 51, 59, 74), "529.2"),
        **dict.fromkeys((41, 42, 43, 44, 49, 93), "301.2"),
        52: "405", 53: "403", 54: "401", 55: "413",
        **dict.fromkeys((58, 61, 69), "401"),
        64: "211",
    },
}

# OSM symbols the FMZK replaces (main symbol number, e.g. "501" also covers 501.8)
OSM_ERSETZT = {
    "ISSprOM 2019": {"213", "301", "302", "401", "403", "405", "412", "414", "501", "515", "520", "521", "522"},
    "ISOM 2017-2": {"213", "301", "302", "401", "403", "405", "412", "414", "501", "515", "520", "521", "522"},
    "ISSkiOM 2019": {"301", "302", "401", "403", "405", "414", "501", "520", "521"},     # ISMTBOM: no OSM
}


def osm_ersetzt(symbolsatz: str, code: str) -> bool:
    return code.split(".")[0] in OSM_ERSETZT.get(symbolsatz, set())


def add_to_map(doc, g, flaechen: list[Flaeche], bounds, symbolsatz: str) -> dict[str, int]:
    """Write FMZK areas and wall lines into the map. Returns counts per symbol name."""
    zuordnung = ZUORDNUNG[symbolsatz]
    clip = box(*bounds)
    gruppen: dict[object, list[Polygon]] = {}
    for f in flaechen:
        ziel = zuordnung.get(f.klasse)
        if ziel is not None:
            gruppen.setdefault(ziel, []).append(f.geom)

    counts: dict[str, int] = {}

    def zaehle(code, n=1):
        name = f"{code} {doc.symbol_names.get(code, code)}"
        if n:
            counts[name] = counts.get(name, 0) + n

    for ziel, polys in gruppen.items():
        merged = unary_union(polys).intersection(clip)
        if isinstance(ziel, tuple):                 # walls: centre lines
            teile = [p for p in getattr(merged, "geoms", [merged]) if isinstance(p, Polygon) and not p.is_empty]
            code = ziel[1]
            for p in teile:
                for ln in mittellinie(p):
                    pts = papier(g, ln.coords)
                    if len(pts) >= 2:
                        doc.add_line(code, pts, tags={"fmzk": "F_KLASSE"})
                        zaehle(code)
            continue
        zaehle(ziel, zeichnen(doc, g, ziel, merged))
    return counts


ZELLE_M = 20.0     # long walls are processed in 20 m cells (Voronoi of long thin shapes is slow)
UEBERLAPPUNG_M = 1.0


def mittellinie(poly: Polygon) -> list[LineString]:
    """Centre line of a thin polygon (walls): inner edges of the Voronoi diagram of the densified
    outline, merged, with short side branches at the corners removed.

    GEOS needs minutes for the Voronoi diagram of a long wall (thousands of almost collinear
    points). Long walls are therefore cut into cells of ZELLE_M with an overlap; the edges are
    computed per cell and clipped to the cell without overlap, so the artificial branches at the
    cuts (within a wall width of the cut) fall away."""
    breite = 2 * poly.area / max(poly.exterior.length, 1e-9)
    xmin, ymin, xmax, ymax = poly.bounds
    zellen = [box(x, y, x + ZELLE_M, y + ZELLE_M)
              for x in _schritte(xmin, xmax) for y in _schritte(ymin, ymax)]
    innen = []
    for zelle in zellen:
        stueck = poly.intersection(zelle.buffer(UEBERLAPPUNG_M, join_style="mitre"))
        for teil in getattr(stueck, "geoms", [stueck]):
            if isinstance(teil, Polygon) and not teil.is_empty:
                kanten = _innere_kanten(teil, breite)
                if len(zellen) > 1:
                    kanten = [k for k in shapely.get_parts(shapely.intersection(kanten, zelle))
                              if k.geom_type == "LineString" and not k.is_empty]
                innen += list(kanten)
    if not innen:
        return [_laengsachse(poly)]
    linien = shapely.line_merge(shapely.union_all(innen))
    linien = list(getattr(linien, "geoms", [linien]))
    if len(zellen) > 1:                             # join the pieces at the cell borders
        linien = _verbinden(linien, 0.05)
    for _ in range(3):                              # prune short branches at corners, then re-merge
        if len(linien) <= 1:
            break
        lang = [ln for ln in linien if ln.length > 2 * breite]
        if not lang or len(lang) == len(linien):
            break
        linien = shapely.line_merge(shapely.union_all(lang))
        linien = list(getattr(linien, "geoms", [linien]))
    return [ln.simplify(0.02) for ln in linien if ln.length > 0]


def _verbinden(linien: list[LineString], toleranz: float) -> list[LineString]:
    """Move line ends that lie within toleranz of another line end onto their midpoint, then
    merge the lines (the pieces from neighbouring cells end a few millimetres apart)."""
    coords = [list(ln.coords) for ln in linien]
    enden = [(i, j) for i in range(len(coords)) for j in (0, -1)]
    for a in range(len(enden)):
        i, j = enden[a]
        for b in range(a + 1, len(enden)):
            k, m = enden[b]
            if i == k:
                continue
            p, q = coords[i][j], coords[k][m]
            if p != q and math.dist(p, q) <= toleranz:
                mitte = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
                coords[i][j] = coords[k][m] = mitte
    merged = shapely.line_merge(shapely.union_all([LineString(c) for c in coords if len(c) >= 2]))
    return list(getattr(merged, "geoms", [merged]))


def _schritte(a: float, b: float) -> list[float]:
    n = max(1, int((b - a) // ZELLE_M) + 1)
    return [a + i * ZELLE_M for i in range(n)]


def _innere_kanten(poly: Polygon, breite: float):
    """Voronoi edges of the densified outline that lie inside the polygon."""
    # outline points about half a wall width apart: enough for a clean centre line
    dicht = shapely.segmentize(poly, max(0.05, breite / 2))
    xy = np.array([c for r in [dicht.exterior, *dicht.interiors] for c in r.coords])
    # evenly spaced points on parallel edges are co-circular, a degenerate case for the Voronoi
    # diagram (GEOS becomes very slow and leaves gaps); a fixed jitter of at most 2 mm avoids it
    xy += np.random.default_rng(0).uniform(-0.002, 0.002, xy.shape)
    kanten = shapely.get_parts(shapely.voronoi_polygons(MultiPoint(xy), only_edges=True))
    shapely.prepare(poly)
    return kanten[shapely.contains(poly, kanten)]


def _laengsachse(poly: Polygon) -> LineString:
    """Fallback: long axis of the minimum rotated rectangle."""
    r = list(poly.minimum_rotated_rectangle.exterior.coords)
    a, b, c = r[0], r[1], r[2]
    if LineString([a, b]).length < LineString([b, c]).length:
        return LineString([((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), ((c[0] + r[3][0]) / 2, (c[1] + r[3][1]) / 2)])
    return LineString([((b[0] + c[0]) / 2, (b[1] + c[1]) / 2), ((r[3][0] + a[0]) / 2, (r[3][1] + a[1]) / 2)])
