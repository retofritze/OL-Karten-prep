"""Flächen-Mehrzweckkarte Wien: reading GeoPackage geometries (with circular arcs), the
assignment to symbols and the centre lines of walls. No download needed."""

import math
import struct

import pytest
from shapely.geometry import Polygon, box

from olprep.quellen import wien_fmzk
from olprep.verarbeitung import fmzk
from olprep.ressourcen import SYMBOL_SETS, symbol_set_file
from olprep.ausgabe.omap import OmapDocument


def test_arc_quarter_circle_within_tolerance():
    pts = wien_fmzk.arc((10, 0), (10 / math.sqrt(2), 10 / math.sqrt(2)), (0, 10))
    assert pts[0] == (10, 0) and pts[-1] == (0, 10)
    # chord midpoints deviate at most MAX_DEVIATION_M from the circle
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        assert 10 - math.hypot((x0 + x1) / 2, (y0 + y1) / 2) <= wien_fmzk.MAX_DEVIATION_M + 1e-9


def test_arc_full_circle_from_three_points():
    pts = wien_fmzk.arc((10, 0), (-10, 0), (10, 0))
    assert Polygon(pts).area == pytest.approx(math.pi * 100, rel=0.01)


def _gpkg_blob(wkb: bytes) -> bytes:
    return b"GP" + bytes([0, 0b0000_0001]) + struct.pack("<i", 31256) + wkb    # no envelope


def test_curve_polygon_from_gpkg_blob():
    # CurvePolygon with one CompoundCurve: straight line, then a half circle back to the start
    line = struct.pack("<BII", 1, 2, 2) + struct.pack("<4d", 0, 0, 10, 0)
    circ = struct.pack("<BII", 1, 8, 3) + struct.pack("<6d", 10, 0, 5, 5, 0, 0)
    compound = struct.pack("<BII", 1, 9, 2) + line + circ
    wkb = struct.pack("<BII", 1, 10, 1) + compound
    g = wien_fmzk.gpkg_geometry(_gpkg_blob(wkb))
    assert g.geom_type == "Polygon" and g.is_valid
    assert g.area == pytest.approx(math.pi * 25 / 2, rel=0.01)       # half disc, radius 5


def test_plain_polygon_from_gpkg_blob():
    wkb = box(0, 0, 2, 3).wkb
    assert wien_fmzk.gpkg_geometry(_gpkg_blob(wkb)).area == pytest.approx(6)


@pytest.mark.parametrize("symbolsatz", sorted(fmzk.ZUORDNUNG))
def test_assigned_symbols_exist(symbolsatz):
    codes = {z[1] if isinstance(z, tuple) else z for z in fmzk.ZUORDNUNG[symbolsatz].values()}
    for scale in SYMBOL_SETS[symbolsatz]:
        known = OmapDocument(symbol_set_file(symbolsatz, scale)).symbol_ids
        assert sorted(codes - set(known)) == [], (symbolsatz, scale)


def test_osm_symbols_replaced_only_where_fmzk_has_them():
    assert fmzk.osm_ersetzt("ISSprOM 2019", "501.8")         # road line with footprint
    assert fmzk.osm_ersetzt("ISSprOM 2019", "521")
    assert not fmzk.osm_ersetzt("ISSprOM 2019", "505.1")     # footpaths stay from OSM
    assert not fmzk.osm_ersetzt("ISSprOM 2019", "417")       # trees stay from OSM
    assert fmzk.osm_ersetzt("ISSkiOM 2019", "301.2")
    assert not fmzk.osm_ersetzt("ISSkiOM 2019", "515")        # no FMZK walls there, those of OSM stay
    assert not fmzk.osm_ersetzt("ISMTBOM", "521")             # no OSM import for this set


def test_centre_line_of_straight_wall():
    wall = box(0, 0, 10, 0.25)
    lines = fmzk.mittellinie(wall)
    assert sum(ln.length for ln in lines) == pytest.approx(10, abs=0.5)
    for ln in lines:
        assert all(abs(y - 0.125) < 0.03 for _, y in ln.coords)


def test_centre_line_of_long_wall_uses_cells():
    wall = box(0, 0, 95, 0.25)                                  # several 20 m cells
    lines = fmzk.mittellinie(wall)
    assert sum(ln.length for ln in lines) == pytest.approx(95, abs=1)


def test_centre_line_of_l_shaped_wall():
    wall = box(0, 0, 10, 0.25).union(box(0, 0, 0.25, 6))
    total = sum(ln.length for ln in fmzk.mittellinie(wall))
    assert total == pytest.approx(10 + 6, abs=1)
