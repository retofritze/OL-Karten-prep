"""BEV cadastre: reading vector tiles, merging at tile borders, assignment to symbols and the
interplay with OSM. No internet: two real tiles of Waidhofen an der Ybbs are stored in
tests/daten (2026-12-25; BEV, CC BY 4.0, https://www.bev.gv.at/public.html)."""

import gzip
from pathlib import Path

import pytest
import requests
import shapely
from pyproj import Transformer
from shapely.geometry import LineString, box

from api.auftraege import fehlercode
from olprep import auftrag as auftrag_modul
from olprep.auftrag import Auftrag, ausfuehren
from olprep.ausgabe.omap import OmapDocument
from olprep.quellen import kataster as quelle
from olprep.quellen.netz import QuelleNichtErreichbar
from olprep.ressourcen import SYMBOL_SETS, symbol_set_file
from olprep.verarbeitung import kataster

DATEN = Path(__file__).parent / "daten"
KACHELN = {(x, 22791): gzip.decompress((DATEN / f"kataster_16_{x}_22791.pbf.gz").read_bytes())
           for x in (35456, 35457)}
EPSG = 31255


def _bounds():
    """Map area around the border between the two tiles, inside both."""
    m = 2 * quelle.HALF_WORLD_M / 2 ** 16
    x, y = 35457 * m - quelle.HALF_WORLD_M, quelle.HALF_WORLD_M - 22791.5 * m
    cx, cy = Transformer.from_crs(3857, EPSG, always_xy=True).transform(x, y)
    return cx - 150, cy - 150, cx + 150, cy + 150


def test_tiles_of_an_area():
    assert quelle.kacheln((14.765, 47.955, 14.781, 47.965))[0] == (35455, 22790)
    assert len(quelle.kacheln((14.765, 47.955, 14.781, 47.965))) == 16


def test_merged_areas_cover_the_map_without_gaps():
    bounds = _bounds()
    fl = quelle.zusammenfuegen(KACHELN, bounds, EPSG)
    assert {41, 52, 95} <= set(fl)                          # buildings, gardens, roads
    alles = shapely.union_all(list(fl.values()))
    assert alles.area == pytest.approx(box(*bounds).area, rel=1e-3)
    assert sum(g.area for g in fl.values()) == pytest.approx(alles.area, rel=1e-3)   # no overlaps
    for g in fl.values():
        assert g.is_valid and g.geom_type in ("Polygon", "MultiPolygon")


def test_polygons_are_not_cut_at_the_tile_border():
    bounds = _bounds()
    x = (bounds[0] + bounds[2]) / 2
    fl = quelle.zusammenfuegen(KACHELN, bounds, EPSG)
    # some area continues across the border as one polygon
    assert any(p.bounds[0] < x - 20 and p.bounds[2] > x + 20
               for g in fl.values() for p in shapely.get_parts(g))


def test_damaged_and_empty_tiles():
    daten = KACHELN[(35456, 22791)]
    with pytest.raises(ValueError):
        quelle.nutzungsflaechen(daten[:len(daten) // 2])
    assert quelle.nutzungsflaechen(b"") == []
    assert quelle.zusammenfuegen({(35456, 22791): b""}, _bounds(), EPSG) == {}


@pytest.mark.parametrize("symbolsatz", sorted(kataster.ZUORDNUNG))
def test_assigned_symbols_exist(symbolsatz):
    codes = set(kataster.ZUORDNUNG[symbolsatz].values())
    for scale in SYMBOL_SETS[symbolsatz]:
        known = OmapDocument(symbol_set_file(symbolsatz, scale)).symbol_ids
        assert sorted(codes - set(known)) == [], (symbolsatz, scale)


def test_osm_dropped_only_where_the_cadastre_has_the_same():
    k = kataster.Kataster({41: box(0, 0, 10, 10), 95: box(0, 20, 100, 30)}, "ISSprOM 2019")
    assert k.ersetzt("521", box(1, 1, 11, 11))              # the same building
    assert not k.ersetzt("521", box(50, 50, 60, 60))        # building missing in the cadastre
    assert k.ersetzt("501.8", LineString([(0, 25), (90, 25)]))          # road in the road area
    assert not k.ersetzt("501.8", LineString([(50, 25), (50, 90)]))     # driveway off the road
    assert k.ersetzt("520", box(50, 50, 60, 60)) and k.ersetzt("405", box(50, 50, 60, 60))
    assert not k.ersetzt("520.2", box(50, 50, 60, 60))      # military area stays
    assert not k.ersetzt("505.1", LineString([(0, 25), (90, 25)]))      # paths stay


def test_symbols_with_other_numbers():
    ski = kataster.Kataster({60: box(0, 0, 10, 10)}, "ISSkiOM 2019")
    assert ski.ersetzt("301.2", box(0, 0, 10, 10)) and not ski.ersetzt("301.2", box(50, 0, 60, 10))
    mtb = kataster.Kataster({41: box(0, 0, 10, 10), 52: box(20, 0, 30, 10)}, "ISMTBOM")
    assert set(mtb.symbole) == {"526", "527"}               # 521 would be a stone wall
    assert set(kataster.ZUORDNUNG) == set(SYMBOL_SETS)


def test_osm_clearing_and_park_win(monkeypatch):
    class F:
        def __init__(self, geom, tags):
            self.geom, self.tags = geom, tags
    monkeypatch.setattr(kataster.osm_zuordnung, "features", lambda data, epsg: [
        F(box(0, 0, 10, 10), {"landuse": "meadow"}), F(box(200, 0, 210, 10), {"leisure": "park"}),
        F(box(220, 0, 230, 10), {"landuse": "grass"}), F(box(240, 0, 250, 10), {"leisure": "garden"}),
        F(box(260, 0, 270, 10), {"leisure": "garden", "access": "private"}), F(box(20, 0, 30, 10), {"landuse": "forest"})])
    rules = kataster.osm_zuordnung.load_rules("ISOM 2017-2")
    k = kataster.Kataster({56: box(0, 0, 100, 10), 52: box(200, 0, 300, 10)}, "ISOM 2017-2", {"x": 1}, EPSG, rules)
    assert k.symbole["405"].area == pytest.approx(900)      # clearing cut out, OSM forest not
    # park and garden without access tag cut out; lawn and private garden not
    assert k.symbole["520"].area == pytest.approx(800)


def _karte(tmp_path, monkeypatch, flaechen, **kw):
    monkeypatch.setattr(auftrag_modul.kataster_quelle, "flaechen", flaechen)
    a = Auftrag("k", (14.768, 47.957, 14.774, 47.961), 4000, osm=False, orthofoto=False, gelaende=False, **kw)
    return (ausfuehren(a, tmp_path, mit_zip=False).ordner / "QUELLEN.txt").read_text(encoding="utf-8")


def test_map_with_cadastre(tmp_path, monkeypatch):
    text = _karte(tmp_path, monkeypatch, lambda b, epsg: {41: box(b[0] + 100, b[1] + 100, b[0] + 120, b[1] + 120)})
    assert "Kataster des Bundesamts" in text and "1 Flächen" in text
    assert "Datenquelle: bev.gv.at/public.html" in text


def _aus(bounds, epsg):
    raise requests.ConnectionError("aus")


def test_job_fails_with_a_clear_code_when_the_server_goes_down(tmp_path, monkeypatch):
    with pytest.raises(QuelleNichtErreichbar, match="ohne Kataster") as e:
        _karte(tmp_path, monkeypatch, _aus)
    assert fehlercode(e.value) == "kataster_nicht_erreichbar"


def test_map_without_cadastre(tmp_path, monkeypatch):
    text = _karte(tmp_path, monkeypatch, _aus, kataster=False)      # the server is not asked
    assert "Kataster: nicht verwendet" in text and "bev.gv.at" not in text
