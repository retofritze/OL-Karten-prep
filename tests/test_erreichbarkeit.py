"""Servers checked before a job (olprep.erreichbarkeit), the 503 answer of the API, and maps
built without a source whose server is down. Answers are faked, no internet needed."""

import requests
from fastapi.testclient import TestClient

from api.auftraege import Auftragsverwaltung, fehlercode
from api.main import PREFIX, create_app
from olprep import erreichbarkeit
from olprep.auftrag import Auftrag, ausfuehren
from olprep.erreichbarkeit import pruefen as echt_pruefen      # conftest replaces the module attribute
from olprep.quellen import osm as osm_quelle
from olprep.quellen.netz import QuelleNichtErreichbar

STADION = (16.415, 48.203, 16.427, 48.211)
MELK = (15.33, 48.225, 15.34, 48.23)


class Antwort:
    def __init__(self, status=200, inhalt=b"", text=None):
        self.status_code, self.content = status, inhalt
        self.text = text if text is not None else inhalt.decode("latin-1")

    def json(self):
        import json
        return json.loads(self.text)


class Sitzung:
    """Fake requests: answers by URL part; an Exception value is raised."""

    def __init__(self, **regeln):
        # the test's own rules first: they win over the default answers
        self.regeln = {k.replace("_", "."): v for k, v in regeln.items()}
        for k, v in {"mapsneu.wien.gv.at/wmts": Antwort(inhalt=b"\xff\xd8 jpeg"),
                     "basemap": Antwort(inhalt=b"\xff\xd8 jpeg"),
                     "kataster.bev.gv.at": Antwort(inhalt=b""),
                     "data.bev.gv.at": Antwort(206, b"II+\x00 tiff"),
                     "interpreter": Antwort(text='{"elements": []}'),
                     "capabilities": Antwort(text='<status api="online"/>')}.items():
            self.regeln.setdefault(k, v)
        self.urls = []

    def _antwort(self, url):
        self.urls.append(url)
        for teil, a in self.regeln.items():
            if teil in url:
                if isinstance(a, Exception):
                    raise a
                return a
        raise AssertionError(f"unerwartete Anfrage {url}")

    def get(self, url, **kw):
        return self._antwort(url)

    def post(self, url, **kw):
        return self._antwort(url)


def auftrag(**kw):
    return Auftrag("test", STADION, 4000, **kw).geprueft()


def test_all_up():
    assert echt_pruefen(auftrag(), Sitzung()) == {}


def test_bev_down():
    s = Sitzung(**{"data_bev_gv_at": requests.ConnectionError()})
    assert echt_pruefen(auftrag(), s) == {"gelaende": "ConnectionError"}


def test_cadastre_down_outside_vienna():
    s = Sitzung(**{"kataster_bev_gv_at": requests.ConnectionError()})
    assert echt_pruefen(Auftrag("t", MELK, 4000).geprueft(), s) == {"kataster": "ConnectionError"}
    s = Sitzung(**{"kataster_bev_gv_at": Antwort(inhalt=b"<html>Wartung</html>")})
    assert echt_pruefen(Auftrag("t", MELK, 4000).geprueft(), s) == {"kataster": "Antwort unlesbar"}
    # all kinds of maps use it (user, 2026-12-25), unless it is left out
    s = Sitzung(**{"kataster_bev_gv_at": requests.ConnectionError()})
    for massstab, satz in ((5000, "ISMTBOM"), (5000, "ISSkiOM 2019"), (10000, "ISOM 2017-2")):
        assert echt_pruefen(Auftrag("t", MELK, massstab, satz).geprueft(), s) == {"kataster": "ConnectionError"}
    s = Sitzung(**{"kataster_bev_gv_at": requests.ConnectionError()})
    assert echt_pruefen(Auftrag("t", MELK, 4000, kataster=False).geprueft(), s) == {}


def test_cadastre_down_does_not_matter_inside_vienna(monkeypatch):
    def pruefe():
        return echt_pruefen(auftrag(), Sitzung(**{"kataster_bev_gv_at": requests.ConnectionError()}))
    monkeypatch.setattr(erreichbarkeit.wien_fmzk, "available", lambda: True)
    monkeypatch.setattr(erreichbarkeit.wien, "inside_vienna", lambda bounds: True)
    assert pruefe() == {}
    monkeypatch.setattr(erreichbarkeit.wien, "inside_vienna", lambda bounds: False)     # city limits
    assert pruefe() == {"kataster": "ConnectionError"}

    def weg(bounds):
        raise requests.ConnectionError()
    monkeypatch.setattr(erreichbarkeit.wien, "inside_vienna", weg)      # job would need the cadastre
    assert pruefe() == {"kataster": "ConnectionError"}


def test_vienna_orthophoto_missing_falls_back_to_basemap():
    s = Sitzung(**{"mapsneu_wien_gv_at/wmts": Antwort(404)})
    assert echt_pruefen(Auftrag("t", MELK, 4000).geprueft(), s) == {}
    assert any("basemap" in u for u in s.urls)


def test_tile_server_down_the_bev_orthophoto_is_enough():
    s = Sitzung(**{"mapsneu_wien_gv_at": requests.Timeout()})
    assert echt_pruefen(auftrag(), s) == {}
    assert sum("mapsneu" in u for u in s.urls) == 1            # same server: asked only once
    assert any("/DOP/" in u for u in s.urls)


def test_all_orthophoto_servers_down():
    s = Sitzung(**{"mapsneu_wien_gv_at": requests.Timeout(), "data_bev_gv_at/download/DOP": Antwort(503)})
    assert echt_pruefen(auftrag(), s) == {"orthofoto": "Timeout"}


def test_overpass_runtime_error_counts_as_down(monkeypatch):
    monkeypatch.setenv("OLPREP_OSM_API_ERSATZ", "0")
    s = Sitzung(interpreter=Antwort(text='{"remark": "runtime error: open64", "elements": []}'))
    assert echt_pruefen(auftrag(), s) == {"osm": "HTTP 200"}


def test_own_osm_tiles_need_no_overpass(monkeypatch):
    monkeypatch.setattr(erreichbarkeit, "ablage", lambda: object())
    monkeypatch.setattr(erreichbarkeit.osm_kacheln, "abgedeckt", lambda bbox, a: True)
    s = Sitzung(interpreter=AssertionError("Overpass darf nicht gefragt werden"))
    assert echt_pruefen(auftrag(), s) == {}
    assert not any("interpreter" in u for u in s.urls)


def test_sources_left_out_are_not_checked():
    s = Sitzung(**{"data_bev_gv_at": requests.ConnectionError(), "mapsneu_wien_gv_at": requests.Timeout()})
    assert echt_pruefen(auftrag(gelaende=False, orthofoto=False), s) == {}
    # MTB-O maps import no OSM (no .crt table), so Overpass is not asked either
    s = Sitzung(interpreter=requests.ConnectionError())
    assert echt_pruefen(Auftrag("t", STADION, 5000, "ISMTBOM").geprueft(), s) == {}


def test_message_names_the_sources():
    assert erreichbarkeit.meldung({"gelaende": "x"}).startswith("Geländemodell (BEV) ist gerade nicht erreichbar")
    assert erreichbarkeit.meldung({"gelaende": "x", "osm": "y"}).startswith(
        "Geländemodell (BEV) und OpenStreetMap sind gerade nicht erreichbar")


def test_api_refuses_job_before_starting_it(tmp_path):
    gestartet = []
    verwaltung = Auftragsverwaltung(tmp_path, runner=lambda a, z, m: gestartet.append(a))
    client = TestClient(create_app(verwaltung, vorabpruefung=lambda a: {"gelaende": "ConnectionError"}
                                   if a.gelaende else {}))
    daten = {"name": "test", "bbox": list(STADION), "massstab": 4000}
    r = client.post(f"{PREFIX}/auftraege", json=daten)
    assert r.status_code == 503
    assert r.json()["fehlercode"] == "quellen_nicht_erreichbar"
    assert r.json()["nicht_erreichbar"] == {"gelaende": "ConnectionError"}
    assert "Geländemodell" in r.json()["fehler"]
    r = client.post(f"{PREFIX}/auftraege", json=daten | {"gelaende": False})
    assert r.status_code == 202 and r.json()["einstellungen"]["gelaende"] is False
    verwaltung.beenden()


def test_error_codes_per_source():
    assert fehlercode(QuelleNichtErreichbar("gelaende")) == "gelaende_nicht_erreichbar"
    assert fehlercode(QuelleNichtErreichbar("orthofoto")) == "orthofoto_nicht_erreichbar"
    assert fehlercode(osm_quelle.OsmNichtErreichbar()) == "osm_nicht_erreichbar"
    assert "ohne Geländemodell (BEV)" in str(QuelleNichtErreichbar("gelaende"))


def test_map_without_orthophoto_and_terrain_model(tmp_path, monkeypatch):
    """Both servers down: the map still gets built, without hillshade, orthophoto and (outside
    the city's contours) without contours; QUELLEN.txt says so."""
    from olprep.quellen import wien

    def weg(*a, **k):
        raise requests.ConnectionError("weg")
    monkeypatch.setattr(wien, "inside_vienna", weg)                 # city WFS down as well
    monkeypatch.setattr("olprep.quellen.wien_fmzk.available", lambda: False)
    erg = ausfuehren(Auftrag("ohne", STADION, 4000, osm=False, orthofoto=False, gelaende=False,
                             kataster=False),
                     tmp_path, mit_zip=False)
    text = (erg.ordner / "QUELLEN.txt").read_text(encoding="utf-8")
    assert "Höhenlinien: nicht erstellt" in text and "Schummerung: nicht erstellt" in text
    assert "Orthofoto: nicht geladen" in text
    assert "bev.gv.at" not in text and "basemap" not in text.lower()
    assert not (erg.ordner / "daten" / "orthofoto.jpg").exists()
