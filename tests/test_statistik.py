"""Usage statistics (api/statistik.py): counting, deletion after 30 days, answer for the page."""

import json
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from api import cloud, statistik as st
from api.main import PREFIX, create_app
from tests.test_cloud import STADION, FakeAblage, FakeSpeicher, FakeStarter, fake_runner

CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0 Safari/537.36"
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 19_1 like Mac OS X) AppleWebKit/605.1 Version/19.1 Mobile/15E148 Safari/604.1"
HEUTE = date(2027, 1, 20)


def abruf(minute=0, ip="1.1.1.1", ua=CHROME, pfad="/", methode="GET", status=200, referer=None, tag=HEUTE):
    zeit = datetime(tag.year, tag.month, tag.day, 9, tzinfo=timezone.utc) - timedelta(days=1) + timedelta(minutes=minute)
    return {"zeit": zeit, "ip": ip, "ua": ua, "url": f"https://{st.HOST}{pfad}", "methode": methode,
            "status": status, "referer": referer, "land": "AT"}


def test_users_sessions_and_pages():
    z = st.besuche_zaehlen([
        abruf(0, referer="https://www.oefol.at/links"), abruf(5, pfad="/projektuebersicht.html", status=304),
        abruf(50),                                                      # same user after a break: new session
        abruf(1, ua=IPHONE), abruf(2, ip="2.2.2.2"),
        abruf(3, ua="Googlebot/2.1"), abruf(3, ua=""),                  # not people
        abruf(4, pfad="/wp-login.php", status=404),
        abruf(6, pfad=st.AUFTRAEGE, methode="POST", status=202), abruf(7, pfad=st.AUFTRAEGE, methode="POST", status=429),
        abruf(8, pfad="/style.css")], b"k")
    assert (z["nutzer"], z["sessions"], z["bots"], z["besteller"]) == (3, 4, 2, 1)
    assert z["aufrufe"] == {"Startseite": 4, "Projektübersicht": 1}
    assert z["herkunft"] == {"oefol.at": 1, "direkt oder unbekannt": 3}
    assert z["stunden"][10] == 5 and z["land"] == {"AT": 3}             # 9:00 UTC = 10:00 in Vienna
    assert z["geraet"] == {"Computer": 2, "Handy": 1} and z["system"] == {"Windows": 2, "iOS": 1}
    assert z["fehler"] == {"404": 1} and z["abgelehnt"] == {"zu viele gleichzeitig": 1}


def test_no_ip_or_browser_identification_is_stored():
    z = st.besuche_zaehlen([abruf(ip="203.0.113.77", ua=IPHONE)], b"k")
    text = json.dumps({**z, "karte": z["karte"].hex()})
    assert "203.0" not in text and "Mozilla" not in text


@pytest.mark.parametrize("anzahl", [1, 30, 1000, 5000])
def test_users_of_several_days_are_not_counted_twice(anzahl):
    def karte(von, bis):
        return st.besuche_zaehlen([abruf(ip=str(i)) for i in range(von, bis)], b"k")["karte"]
    halb = anzahl // 2
    assert st.nutzer_schaetzen([karte(0, anzahl), karte(halb, anzahl + halb)]) == pytest.approx(anzahl + halb, rel=.03, abs=.5)


@pytest.mark.parametrize("referer, domain", [
    ("https://www.oefol.at/x?y=1", "oefol.at"), (f"https://{st.HOST}/", None), (None, None), ("", None),
    ("https://<script>/", None), ("http://[kaputt", None), ("android-app://com.google", "com.google")])
def test_referer(referer, domain):
    assert st.herkunft(referer) == domain


@pytest.mark.parametrize("lon, lat, land", [(16.42, 48.207, "Wien"), (15.335, 48.227, "Niederösterreich"),
                                             (11.40, 47.265, "Tirol"), (9.74, 47.49, "Vorarlberg"),
                                             (15.44, 47.07, "Steiermark"), (11.35, 46.5, "Grenzgebiet")])
def test_state(lon, lat, land):
    assert st.bundesland((lon, lat, lon + .001, lat + .001)) == land


class StatistikSpeicher:
    def __init__(self, auftraege):
        self.docs, self.auftragsdocs, self.fehler = {}, auftraege, False

    def tage(self):
        return {t: dict(d) for t, d in self.docs.items()}

    def tag_schreiben(self, tag, werte):
        if self.fehler:
            raise OSError("Firestore")
        self.docs.setdefault(tag, {}).update(werte)

    def schluessel(self):
        return b"k"

    def auftraege(self, seit):
        return {i: {**d, "auftrag": dict(d["auftrag"])} for i, d in self.auftragsdocs.items() if d["erstellt"].date() >= seit}

    def auftrag_kuerzen(self, i):
        d = self.auftragsdocs[i]
        del d["auftrag"]["name"], d["auftrag"]["bbox"]
        d["zip"] = None


class Protokoll:
    def __init__(self):
        self.gelesen = []

    def lesen(self, von, bis):
        self.gelesen.append(von.date())
        return [abruf(tag=von.date() + timedelta(days=1))]

    def bytes_gesendet(self, von, bis):
        return 1000


@pytest.fixture
def auftraege():
    """One finished and downloaded job per age, created through the real job management."""
    sp, ab = FakeSpeicher(), FakeAblage()
    v = cloud.CloudAuftragsverwaltung(sp, FakeStarter(), ab, max_gleichzeitig=99)
    for alter in (1, 29, 31, 60):
        e = v.anlegen(STADION, weg="Website")
        cloud.auftrag_bearbeiten(e.id, sp, ab, runner=fake_runner)
        v.download(v.holen(e.id))
        zeit = datetime(2027, 1, 20, 12, tzinfo=timezone.utc) - timedelta(days=alter)
        sp.docs[e.id] |= {"erstellt": zeit, "fertig_um": zeit + timedelta(seconds=60)}
    return sp.docs


def test_night_counts_first_then_deletes_name_and_area(auftraege):
    s, p = StatistikSpeicher(auftraege), Protokoll()
    st.auswerten(s, p, HEUTE, date(2026, 12, 30))
    assert ["bbox" in d["auftrag"] for d in auftraege.values()] == [True, True, False, False]
    assert "stadion" not in str(list(auftraege.values())[3])
    assert p.gelesen == [date(2027, 1, 18), date(2027, 1, 19)]            # only what the log still has completely
    z = st.zusammenfassung(s)
    a = z["gesamt"]["auftraege"]
    assert a["anzahl"] == 4 and a["heruntergeladen"] == 4 and a["dauer_s"] / a["dauer_n"] == 60
    assert a["art"] == {"Sprint": 4} and a["papier"] == {"bis A3": 4} and a["bundesland"] == {"Wien": 4}
    assert a["weg"] == {"Website": 4} and z["monat"]["auftraege"]["anzahl"] == 2
    assert z["monat"]["besuche"]["nutzer"] == 1 and z["monat"]["besuche"]["nutzer_pro_tag"] == 1
    assert z["besuche_seit"] == "2027-01-18" and z["stand"] == "2027-01-19"
    assert "karte" not in json.dumps(z)
    # next night: sums of shortened jobs stay
    st.auswerten(s, p, HEUTE + timedelta(days=1), date(2026, 12, 30))
    assert st.zusammenfassung(s)["gesamt"]["auftraege"]["anzahl"] == 4
    assert p.gelesen[2:] == [date(2027, 1, 20)]


def test_nothing_is_deleted_when_storing_the_sums_fails(auftraege):
    s = StatistikSpeicher(auftraege)
    s.fehler = True
    with pytest.raises(OSError):
        st.auswerten(s, Protokoll(), HEUTE, None)
    assert all("bbox" in d["auftrag"] for d in auftraege.values())


def test_bitmaps_are_deleted_after_30_days(auftraege):
    s = StatistikSpeicher(auftraege)
    s.docs[HEUTE - timedelta(days=31)] = {"auftraege": st.auftraege_zaehlen([]), "besuche": st.besuche_zaehlen([abruf()], b"k")}
    st.auswerten(s, Protokoll(), HEUTE, date(2026, 12, 1))
    b = s.docs[HEUTE - timedelta(days=31)]["besuche"]
    assert b["karte"] is None and b["nutzer"] == 1
    assert st.zusammenfassung(s)["gesamt"]["besuche"]["nutzer"] is None


def test_shortened_job_is_unknown_to_the_api_and_way_is_recorded(auftraege):
    sp = FakeSpeicher()
    sp.docs = auftraege
    client = TestClient(create_app(cloud.CloudAuftragsverwaltung(sp, FakeStarter(), FakeAblage())))
    alt = list(auftraege)[3]
    StatistikSpeicher(auftraege).auftrag_kuerzen(alt)
    assert client.get(f"{PREFIX}/auftraege/{alt}").status_code == 404
    daten = {"name": "a", "bbox": list(STADION.bbox), "massstab": 4000}
    neu = [client.post(f"{PREFIX}/auftraege", json=daten, headers=h).json()["id"]
           for h in ({"origin": f"https://{st.HOST}"}, {})]
    assert [auftraege[i]["weg"] for i in neu] == ["Website", "API"]


def test_endpoint(auftraege):
    s = StatistikSpeicher(auftraege)
    client = TestClient(create_app(verwaltung=object(), statistikspeicher=s))
    assert client.get(f"{PREFIX}/statistik").json()["stand"] is None      # nothing counted yet
    st.auswerten(s, Protokoll(), HEUTE, None)
    client = TestClient(create_app(verwaltung=object(), statistikspeicher=s))
    r = client.get(f"{PREFIX}/statistik")
    assert "max-age=3600" in r.headers["cache-control"]
    assert r.json()["gesamt"]["besuche"] is None and r.json()["gesamt"]["auftraege"]["anzahl"] == 4
