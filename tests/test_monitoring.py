"""Server monitoring (api/monitoring.py): checks by answer content, storage, hourly summary
and the two endpoints. Answers are faked, no internet needed."""

import gzip
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests
from fastapi.testclient import TestClient

from api import monitoring
from api.main import create_app

KATASTER_KACHEL = gzip.decompress(
    (Path(__file__).parent / "daten" / "kataster_16_35456_22791.pbf.gz").read_bytes())
ZEIT = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)


class Antwort:
    def __init__(self, status=200, inhalt=b"", kopf=None):
        self.status_code = status
        self.content = inhalt
        self.headers = kopf or {}
        self.text = inhalt.decode("utf-8", "replace")

    def json(self):
        return json.loads(self.text)


class FalscheSitzung:
    """Answers by URL part; everything else: a valid answer for the service."""

    def __init__(self, ausnahmen=None):
        self.ausnahmen = ausnahmen or {}

    def request(self, methode, url, **kwargs):
        for teil, antwort in self.ausnahmen.items():
            if teil in url or teil in json.dumps(kwargs.get("params") or {}):
                if isinstance(antwort, Exception):
                    raise antwort
                return antwort
        if url.endswith(".jpeg"):
            return Antwort(inhalt=b"\xff\xd8\xff\xe0 JPEG")
        if "daten/geo" in url:
            return Antwort(inhalt=b'{"type":"FeatureCollection","features":[{"type":"Feature"}]}')
        if "kataster.bev" in url:
            return Antwort(inhalt=KATASTER_KACHEL)
        if url.endswith((".zip", ".pbf")):
            return Antwort(kopf={"content-length": "639985266"})
        if url.endswith(".tif"):
            return Antwort(206, b"II+\x00\x08\x00rest")
        if "interpreter" in url:
            return Antwort(inhalt=b'{"version":0.6,"elements":[]}')
        if "capabilities" in url:
            return Antwort(inhalt=b'<osm><api><status database="online" api="online"/></api></osm>')
        if "symbolsaetze" in url:
            return Antwort(inhalt=b'[{"name":"ISSprOM 2019"}]')
        return Antwort(inhalt=b"<!doctype html><html lang='de'>")


def test_all_services_ok_with_valid_answers():
    ergebnisse = monitoring.pruefe_alle(session=FalscheSitzung())
    assert set(ergebnisse) == {d.key for d in monitoring.DIENSTE if d.aktiv}
    assert all(e["ok"] and e["f"] is None for e in ergebnisse.values()), ergebnisse


def test_wfs_error_inside_200_is_a_failure():
    xml = (b'<?xml version="1.0"?><ows:ExceptionReport><ows:Exception><ows:ExceptionText>'
           b'java.lang.RuntimeException: java.io.IOException</ows:ExceptionText></ows:Exception></ows:ExceptionReport>')
    e = monitoring.pruefe_alle(session=FalscheSitzung({"FMZKGEBOGD": Antwort(inhalt=xml)}))
    assert not e["wien_fmzk_wfs"]["ok"] and "IOException" in e["wien_fmzk_wfs"]["f"]
    assert e["wien_hoehenlinien"]["ok"]


def test_overpass_html_runtime_error_is_a_failure():
    html = (b'<?xml version="1.0"?><html><body><p>The data included in this document is from '
            b'www.openstreetmap.org.</p><p><strong>Error</strong>: runtime error: open64: 2 No such file '
            b'or directory /opt/osm/db//osm3s_osm_base</p></body></html>')
    e = monitoring.pruefe_alle(session=FalscheSitzung({"overpass-api.de": Antwort(inhalt=html)}))
    assert not e["overpass_de"]["ok"] and "runtime error" in e["overpass_de"]["f"]


@pytest.mark.parametrize("antwort, text", [
    (Antwort(502, b"# 502 Gateway Timeout\n\nThis Overpass API server is currently at capacity"), "HTTP 502"),
    (requests.Timeout(), "keine Antwort"),
    (requests.ConnectionError(), "nicht erreichbar"),
])
def test_http_errors_timeouts_and_connection_errors(antwort, text):
    e = monitoring.pruefe_alle(session=FalscheSitzung({"overpass-api.de": antwort}))
    assert not e["overpass_de"]["ok"] and text in e["overpass_de"]["f"]


def test_small_fmzk_file_and_missing_partial_download_fail():
    e = monitoring.pruefe_alle(session=FalscheSitzung({
        ".zip": Antwort(kopf={"content-length": "1234"}), ".tif": Antwort(200, b"II+\x00")}))
    assert not e["wien_fmzk_download"]["ok"] and not e["bev_dgm"]["ok"]


def test_measure_store_and_summarise(tmp_path):
    speicher = monitoring.DateiSpeicher(tmp_path)
    for i in range(4):                                  # one hour, the last check fails
        fehler = {"overpass-api.de": Antwort(500, b"kaputt")} if i == 3 else {}
        monitoring.messen(speicher, ZEIT + timedelta(minutes=15 * i), session=FalscheSitzung(fehler))
    z = monitoring.zusammenfassung(speicher, ZEIT + timedelta(hours=1))
    d = {x["key"]: x for x in z["dienste"]}
    stunde = int((ZEIT - monitoring.BEGINN).total_seconds() // 3600)
    assert d["overpass_de"]["stunden"][stunde] == [4, 3, 0]
    assert d["overpass_de"]["verfuegbar_24h"] == 75.0
    assert d["overpass_de"]["aktuell"]["ok"] is False
    assert "HTTP 500" in d["overpass_de"]["letzter_fehler"]["text"]
    assert d["website"]["verfuegbar_gesamt"] == 100.0 and d["website"]["letzter_fehler"] is None
    assert sum(1 for h in d["website"]["stunden"] if h[0]) == 1


def test_pause_is_recognised_and_measuring_can_go_on(tmp_path):
    speicher = monitoring.DateiSpeicher(tmp_path)
    assert monitoring.zusammenfassung(speicher, ZEIT)["pausiert"] is False         # nothing measured yet
    monitoring.messen(speicher, ZEIT, session=FalscheSitzung())
    assert monitoring.zusammenfassung(speicher, ZEIT + timedelta(minutes=30))["pausiert"] is False
    z = monitoring.zusammenfassung(speicher, ZEIT + timedelta(days=60))
    assert z["pausiert"] is True and z["letzte_pruefung"] == "2026-12-09T10:00+00:00"
    d = {x["key"]: x for x in z["dienste"]}["website"]
    assert len(d["stunden"]) == 35 and d["stunden"][-1] == [1, 1, 0]                # axis ends with the last check
    assert d["verfuegbar_24h"] == 100.0
    spaeter = ZEIT + timedelta(days=60)                                             # resumed: no end date
    monitoring.messen(speicher, spaeter, session=FalscheSitzung())
    assert monitoring.zusammenfassung(speicher, spaeter + timedelta(minutes=5))["pausiert"] is False


def test_endpoints(tmp_path, monkeypatch):
    monkeypatch.setattr(monitoring, "pruefe_alle",
                        lambda **kw: {d.key: {"ok": True, "ms": 5, "f": None} for d in monitoring.DIENSTE})
    speicher = monitoring.DateiSpeicher(tmp_path)
    gesperrt = TestClient(create_app(verwaltung=object(), messspeicher=speicher, pruefung_erlaubt=lambda r: False))
    assert gesperrt.post("/api/v1/intern/pruefen").status_code == 403
    offen = TestClient(create_app(verwaltung=object(), messspeicher=speicher, pruefung_erlaubt=lambda r: True))
    assert offen.post("/api/v1/intern/pruefen").json()["ergebnisse"]["api"]["ok"] is True
    r = offen.get("/api/v1/verfuegbarkeit")
    assert r.status_code == 200 and "max-age=300" in r.headers["cache-control"]
    assert {d["key"] for d in r.json()["dienste"]} == {d.key for d in monitoring.DIENSTE}
    # the internal endpoint is not part of the public API documentation
    assert "/api/v1/intern/pruefen" not in offen.get("/api/openapi.json").json()["paths"]


KONTO = "olprep-runner@ol-karten-prep.iam.gserviceaccount.com"


class Anfrage:
    def __init__(self, kopf=None):
        self.headers = kopf or {}


@pytest.mark.parametrize("kopf, token_info, erlaubt", [
    ({}, None, False),                                                         # no token
    ({"authorization": "Bearer x"}, ValueError("ungültig"), False),            # invalid token
    ({"authorization": "Bearer x"}, {"email": "jemand@example.org", "email_verified": True}, False),
    ({"authorization": "Bearer x"}, {"email": KONTO, "email_verified": True}, True),
])
def test_only_the_scheduler_may_check_in_the_cloud(monkeypatch, kopf, token_info, erlaubt):
    monkeypatch.setenv("OLPREP_BETRIEB", "cloud")
    monkeypatch.setenv("OLPREP_PRUEF_KONTO", KONTO)
    from google.oauth2 import id_token

    def pruefen(token, anfrage, audience):
        assert audience == monitoring.AUDIENZ
        if isinstance(token_info, Exception):
            raise token_info
        return token_info
    monkeypatch.setattr(id_token, "verify_oauth2_token", pruefen)     # no download of Google's keys
    from api.main import _scheduler_erlaubt
    assert _scheduler_erlaubt(Anfrage(kopf)) is erlaubt


def test_cadastre_tile_without_land_use_is_a_failure():
    e = monitoring.pruefe_alle(session=FalscheSitzung({"kataster.bev": Antwort(inhalt=b"")}))
    assert not e["bev_kataster"]["ok"] and "Nutzungsflächen" in e["bev_kataster"]["f"]
    e = monitoring.pruefe_alle(session=FalscheSitzung({"kataster.bev": Antwort(inhalt=b"<html>Wartung")}))
    assert not e["bev_kataster"]["ok"]


def test_blocked_overpass_servers_are_shown_but_not_asked(tmp_path):
    verboten = AssertionError("must not be asked")
    e = monitoring.pruefe_alle(session=FalscheSitzung({"private.coffee": verboten, "kumi.systems": verboten}))
    assert "overpass_de" in e and not {"overpass_coffee", "overpass_kumi"} & set(e)
    speicher = monitoring.DateiSpeicher(tmp_path)
    speicher.anhaengen(ZEIT.date(), {"overpass_coffee": {"t": "10:00", "ok": False, "ms": 9, "f": "HTTP 429"}})
    d = {x["key"]: x for x in monitoring.zusammenfassung(speicher, ZEIT + timedelta(minutes=5))["dienste"]}
    assert d["overpass_coffee"]["messungen"] == 1 and d["overpass_coffee"]["aktiv"] is False
