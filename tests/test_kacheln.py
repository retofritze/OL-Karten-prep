"""Own data copies: OSM tiles built from a small hand-made .osm.pbf and read back in Overpass
form, the .poly reader, and FMZK tiles. No internet needed."""

import base64
import gzip
import json

import pytest
from shapely.geometry import box

from olprep.quellen import osm_kacheln, wien_fmzk
from olprep.quellen.datenablage import OrdnerAblage

osmium = pytest.importorskip("osmium")
from olprep.aufbereitung import osm_kacheln as bau  # noqa: E402

GEBIET = bau.poly_lesen("austria\n1\n   16.0 48.0\n   17.0 48.0\n   17.0 48.5\n   16.0 48.5\n   16.0 48.0\nEND\nEND\n")


def _pbf(pfad):
    """Nodes 1-8 near 16.42/48.20, a tagged building way, an untagged way as member of a
    multipolygon relation (natural=wood), a tree node, and a way crossing a tile border."""
    with osmium.SimpleWriter(str(pfad)) as w:
        koord = {1: (16.410, 48.201), 2: (16.412, 48.201), 3: (16.412, 48.203), 4: (16.410, 48.203),
                 5: (16.420, 48.205), 6: (16.425, 48.205), 7: (16.425, 48.208), 8: (16.420, 48.208),
                 9: (16.398, 48.204), 10: (16.402, 48.204)}
        for nid, (lon, lat) in koord.items():
            w.add_node(osmium.osm.mutable.Node(id=nid, location=(lon, lat), tags={}))
        w.add_node(osmium.osm.mutable.Node(id=20, location=(16.415, 48.206), tags={"natural": "tree"}))
        w.add_node(osmium.osm.mutable.Node(id=21, location=(16.416, 48.206), tags={"name": "nur Name"}))
        w.add_way(osmium.osm.mutable.Way(id=100, nodes=[1, 2, 3, 4, 1], tags={"building": "yes"}))
        w.add_way(osmium.osm.mutable.Way(id=101, nodes=[5, 6, 7, 8, 5], tags={}))
        w.add_way(osmium.osm.mutable.Way(id=102, nodes=[9, 10], tags={"highway": "footway"}))   # crosses 16.4
        w.add_relation(osmium.osm.mutable.Relation(
            id=200, members=[("w", 101, "outer")], tags={"type": "multipolygon", "natural": "wood"}))


@pytest.fixture
def ablage(tmp_path):
    pbf = tmp_path / "test.osm.pbf"
    _pbf(pbf)
    zahlen = bau.bauen(pbf, tmp_path / "arbeit", GEBIET, "2026-12-18", melde=lambda *a: None)
    assert zahlen == {"punkte": 1, "wege": 2, "multipolygone": 1, "gross": 0}
    a = OrdnerAblage(tmp_path / "daten")
    bau.hochladen(tmp_path / "arbeit", a, GEBIET, "2026-12-18", {"test": True}, melde=lambda *a: None)
    return a


def test_tiles_give_overpass_form(ablage):
    data = osm_kacheln.laden((16.405, 48.200, 16.430, 48.210), ["building", "natural", "highway"], ablage)
    assert data["stand"] == "2026-12-18"
    els = {(e["type"], e["id"]): e for e in data["elements"]}
    assert set(els) == {("way", 100), ("relation", 200), ("node", 20)}     # way 102 lies west of the area
    assert els[("way", 100)]["geometry"][0] == {"lat": 48.201, "lon": 16.41}
    member = els[("relation", 200)]["members"][0]
    assert member["role"] == "outer" and len(member["geometry"]) == 5     # untagged member way included


def test_way_across_tile_border_comes_once(ablage):
    assert osm_kacheln.kachel(16.398, 48.2) != osm_kacheln.kachel(16.402, 48.2)
    data = osm_kacheln.laden((16.390, 48.200, 16.430, 48.210), ["highway"], ablage)
    assert [(e["type"], e["id"]) for e in data["elements"]] == [("way", 102)]


def test_only_requested_keys_and_area(ablage):
    data = osm_kacheln.laden((16.405, 48.200, 16.4135, 48.2045), ["building"], ablage)
    assert [(e["type"], e["id"]) for e in data["elements"]] == [("way", 100)]


def test_outside_the_extract_or_without_tiles_is_none(ablage, tmp_path):
    assert osm_kacheln.laden((16.9, 48.4, 17.2, 48.6), ["building"], ablage) is None   # leaves the area
    assert osm_kacheln.laden((16.4, 48.2, 16.5, 48.3), ["building"], OrdnerAblage(tmp_path / "leer")) is None


def test_large_multipolygon_stored_once(tmp_path, monkeypatch):
    monkeypatch.setattr(bau, "GROSS_PUNKTE", 3)
    pbf = tmp_path / "test.osm.pbf"
    _pbf(pbf)
    zahlen = bau.bauen(pbf, tmp_path / "arbeit", GEBIET, "s", melde=lambda *a: None)
    assert zahlen["gross"] == 1 and (tmp_path / "arbeit" / "r" / "200.json.gz").exists()
    a = OrdnerAblage(tmp_path / "daten")
    bau.hochladen(tmp_path / "arbeit", a, GEBIET, "s", {}, melde=lambda *a: None)
    data = osm_kacheln.laden((16.405, 48.200, 16.430, 48.210), ["natural"], a)
    rel = [e for e in data["elements"] if e["type"] == "relation"][0]
    assert "ausgelagert" not in rel and len(rel["members"][0]["geometry"]) == 5


def test_poly_with_hole():
    g = bau.poly_lesen("x\n1\n 0 0\n 4 0\n 4 4\n 0 4\nEND\n!2\n 1 1\n 2 1\n 2 2\n 1 2\nEND\nEND\n")
    assert g.area == pytest.approx(15)


def test_download_uses_tiles_first(ablage, monkeypatch):
    from olprep.quellen import osm
    monkeypatch.setattr(osm, "ablage", lambda: ablage)
    monkeypatch.setattr(osm, "_overpass", lambda *a, **k: pytest.fail("Overpass must not be asked"))
    data = osm.download((16.405, 48.200, 16.430, 48.210), ["building"], lambda tags: True)
    assert data["source"].startswith("Geofabrik")


def test_fmzk_from_tiles(tmp_path, monkeypatch):
    a = OrdnerAblage(tmp_path)
    teil = box(7300, 340700, 7310, 340710)                        # straddles no border
    rand = box(7995, 340700, 8005, 340710)                       # in tiles 7_340 and 8_340
    eintrag = lambda fid, g: [fid, 11, None, base64.b64encode(g.wkb).decode()]  # noqa: E731
    a.schreiben("fmzk/aktuell.json", json.dumps({"ordner": "fmzk/x", "kacheln": ["7_340", "8_340"]}).encode())
    a.schreiben("fmzk/x/k/7_340.json.gz", gzip.compress(json.dumps([eintrag(1, teil), eintrag(2, rand)]).encode()))
    a.schreiben("fmzk/x/k/8_340.json.gz", gzip.compress(json.dumps([eintrag(2, rand)]).encode()))
    monkeypatch.setattr(wien_fmzk, "ablage", lambda: a)
    monkeypatch.setenv("OLPREP_FMZK", str(tmp_path / "keine.gpkg"))
    assert wien_fmzk.available()
    fl = wien_fmzk.flaechen((7000, 340000, 8500, 340900))
    assert sorted(f.id for f in fl) == [1, 2] and fl[0].klasse == 11
    assert [f.id for f in wien_fmzk.flaechen((8001, 340000, 8500, 340900))] == [2]
