"""Writing area objects into the map; shared by the Vienna FMZK and the cadastre."""

from __future__ import annotations

from shapely.geometry import Polygon


def zeichnen(doc, g, code: str, geom, tags=None) -> int:
    """Write the polygons of geom (map CRS) with an area symbol. Returns the number written.
    Areas below 0.3 x 0.3 mm on paper are dropped, as for OSM."""
    min_area = (0.3 * g.scale / 1000) ** 2
    n = 0
    for p in getattr(geom, "geoms", [geom]):
        if not isinstance(p, Polygon) or p.is_empty or p.area < min_area:
            continue
        rings = [papier(g, p.exterior.coords)] + [papier(g, r.coords) for r in p.interiors]
        doc.add_rings(code, [r for r in rings if len(r) >= 3], True, tags)
        n += 1
    return n


def papier(g, coords) -> list[tuple[int, int]]:
    """Map CRS -> paper, dropping duplicate points and the closing repeat of a ring."""
    pts = []
    for x, y in coords:
        p = g.to_paper(x, y)
        if not pts or p != pts[-1]:
            pts.append(p)
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts.pop()
    return pts
