"""Availability monitoring of all servers the program uses (since 2026-12-08, paused since 2026-12-28).

Purpose: decide how the Vienna FMZK and other data get into the cloud (project.md, point 2).
Cloud Scheduler calls POST /api/v1/intern/pruefen every 15 minutes (deploy/monitoring.ps1);
all checks run in parallel, each with a small request like the program makes, and the answer
is checked by content: several servers answer "200 OK" with an error inside (Vienna WFS:
XML exception; Overpass: HTML page "runtime error"). Results are stored per UTC day
(Firestore collection "monitoring" in the cloud, JSON files locally); GET
/api/v1/verfuegbarkeit returns hourly summaries for web/verfuegbarkeit.html.

Pause and resume (deploy/monitoring.ps1 -Pause / -Fortsetzen) only stop and start the
schedule; the page recognises a pause by the age of the last check.
"""

from __future__ import annotations

import json
import math
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Protocol

import requests

from olprep.quellen import kataster
from olprep.quellen.netz import USER_AGENT

BEGINN = datetime(2026, 12, 8, tzinfo=timezone.utc)
INTERVALL_MIN = 15
PAUSE_AB = timedelta(minutes=35)          # two checks missing: the monitoring is paused
LANGSAM_S = 10.0          # answers slower than this count as "slow" (yellow)
TIMEOUT_S = 30.0
AUDIENZ = "ol-karten-prep-monitoring"     # audience of the Cloud Scheduler OIDC token

WFS = "https://data.wien.gv.at/daten/geo"
STADION_31256 = "7274,340626,7497,340849,EPSG:31256"      # 220 m square at the Vienna stadium
OVERPASS_ABFRAGE = "[out:json][timeout:10];node(48.2060,16.4200,48.2070,16.4210);out ids 1;"


def _kachel(lon: float, lat: float, z: int) -> str:
    n = 2 ** z
    x = int((lon + 180) / 360 * n)
    y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    return f"{z}/{y}/{x}"


# --- checks of the answer content (raise ValueError with a short German text) -------

def _jpeg(r: requests.Response) -> None:
    if not r.content.startswith(b"\xff\xd8"):
        raise ValueError(f"kein JPEG ({r.headers.get('content-type', '?')})")


def _geojson(r: requests.Response) -> None:
    try:
        data = r.json()
    except ValueError:
        raise ValueError(_kurz("keine JSON-Antwort: " + _text(r))) from None
    if not data.get("features"):
        raise ValueError("keine Objekte in der Antwort")


def _grosse_datei(r: requests.Response) -> None:
    groesse = int(r.headers.get("content-length", 0))
    if groesse < 100_000_000:
        raise ValueError(f"Datei nur {groesse} Bytes")


def _tiff(r: requests.Response) -> None:
    if r.status_code != 206 or r.content[:4] not in (b"II*\x00", b"II+\x00", b"MM\x00*", b"MM\x00+"):
        raise ValueError(f"kein Teil-Download einer TIFF-Datei (HTTP {r.status_code})")


def _kataster(r: requests.Response) -> None:
    if not kataster.nutzungsflaechen(r.content):        # raises ValueError if damaged
        raise ValueError("keine Nutzungsflächen in der Kachel")


def _overpass(r: requests.Response) -> None:
    try:
        data = r.json()
    except ValueError:
        raise ValueError(_kurz("keine JSON-Antwort: " + _text(r))) from None
    if "runtime error" in str(data.get("remark", "")).lower():
        raise ValueError(_kurz(data["remark"]))
    if "elements" not in data:
        raise ValueError("Antwort ohne „elements“")


def _osm_api(r: requests.Response) -> None:
    if 'api="online"' not in r.text:
        raise ValueError(_kurz("API nicht „online“: " + _text(r)))


def _html(r: requests.Response) -> None:
    if b"<html" not in r.content[:500].lower():
        raise ValueError("keine HTML-Seite")


def _eigene_api(r: requests.Response) -> None:
    if not any(s.get("name") == "ISSprOM 2019" for s in r.json()):
        raise ValueError("Symbolsätze fehlen")


def _text(r: requests.Response) -> str:
    """Readable gist of an error page (tags removed)."""
    import re
    t = re.sub(r"<[^>]+>", " ", r.text[:3000])
    t = re.sub(r"\s+", " ", t).strip()
    i = t.lower().find("error")
    return t[i:] if i >= 0 else t


def _kurz(text: str, n: int = 160) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n - 1] + "…"


@dataclass(frozen=True)
class Dienst:
    key: str
    name: str
    gruppe: str
    url: str
    pruefe: Callable[[requests.Response], None]
    methode: str = "GET"
    params: dict | None = None
    daten: dict | None = None
    kopf: dict | None = None
    hinweis: str = ""
    aktiv: bool = True        # False: not asked any more, earlier results stay on the page


NICHT_MEHR_GEPRUEFT = ("Seit 28.12.2026 nicht mehr geprüft: Der Server hat die Adresse des Monitorings gesperrt. "
                       "Rot heißt hier daher meist „gesperrt“, nicht „ausgefallen“.")

DIENSTE: list[Dienst] = [
    Dienst("wien_orthofoto", "Orthofoto Wien (Kachel)", "Stadt Wien",
           f"https://mapsneu.wien.gv.at/wmts/lb/farbe/google3857/{_kachel(16.421, 48.207, 17)}.jpeg", _jpeg),
    Dienst("wien_hoehenlinien", "Höhenlinien Wien (WFS)", "Stadt Wien", WFS, _geojson,
           params={"service": "WFS", "version": "1.1.0", "request": "GetFeature",
                   "typeName": "ogdwien:HOEHENLINIEOGD", "srsName": "EPSG:31256", "outputFormat": "json",
                   "maxFeatures": "1", "bbox": STADION_31256}),
    Dienst("wien_stadtgrenze", "Stadtgrenze Wien (WFS)", "Stadt Wien", WFS, _geojson,
           params={"service": "WFS", "version": "1.1.0", "request": "GetFeature",
                   "typeName": "ogdwien:LANDESGRENZEOGD", "srsName": "EPSG:31256", "outputFormat": "json"}),
    Dienst("wien_fmzk_wfs", "Flächen-Mehrzweckkarte (WFS, Gebäude)", "Stadt Wien", WFS, _geojson,
           params={"service": "WFS", "version": "1.1.0", "request": "GetFeature",
                   "typeName": "ogdwien:FMZKGEBOGD", "srsName": "EPSG:31256", "outputFormat": "json",
                   "maxFeatures": "1", "bbox": STADION_31256},
           hinweis="Die anderen sieben FMZK-Ebenen liegen auf demselben Server."),
    Dienst("wien_fmzk_download", "Flächen-Mehrzweckkarte (Download)", "Stadt Wien",
           "https://www.wien.gv.at/ma41datenviewer/downloads/Wien/FMZK/FMZK_WIEN_20260112_GP.zip",
           _grosse_datei, methode="HEAD", hinweis="Nur die Dateigröße wird abgefragt, nicht die 640 MB."),
    Dienst("basemap", "basemap.at Orthofoto (Kachel)", "Österreich",
           f"https://mapsneu.wien.gv.at/basemap/bmaporthofoto30cm/normal/google3857/{_kachel(15.33, 48.227, 17)}.jpeg",
           _jpeg),
    Dienst("bev_dgm", "BEV Geländemodell (Teil-Download)", "Österreich",
           "https://data.bev.gv.at/download/ALS/DTM/20250915/ALS_DTM_CRS3035RES50000mN2800000E4750000.tif",
           _tiff, kopf={"Range": "bytes=0-16383"}),
    Dienst("bev_kataster", "BEV Kataster (Kachel)", "Österreich",
           kataster.URL.format(z=kataster.ZOOM, x=35456, y=22791), _kataster,
           hinweis="Geprüft seit dem Einbau des Katasters (Dezember 2026)."),
    # private.coffee and kumi.systems blocked our address, and every further request prolongs the
    # block: aktiv must stay False
    Dienst("overpass_coffee", "Overpass private.coffee", "OpenStreetMap",
           "https://overpass.private.coffee/api/interpreter", _overpass, methode="POST",
           daten={"data": OVERPASS_ABFRAGE}, aktiv=False, hinweis=NICHT_MEHR_GEPRUEFT),
    Dienst("overpass_de", "Overpass overpass-api.de", "OpenStreetMap",
           "https://overpass-api.de/api/interpreter", _overpass, methode="POST",
           daten={"data": OVERPASS_ABFRAGE}, hinweis="Winzige echte Abfrage (ein Punkt)."),
    Dienst("overpass_kumi", "Overpass kumi.systems", "OpenStreetMap",
           "https://overpass.kumi.systems/api/interpreter", _overpass, methode="POST",
           daten={"data": OVERPASS_ABFRAGE}, aktiv=False, hinweis=NICHT_MEHR_GEPRUEFT),
    Dienst("geofabrik", "Geofabrik Österreich-Auszug", "OpenStreetMap",
           "https://download.geofabrik.de/europe/austria-latest.osm.pbf", _grosse_datei, methode="HEAD",
           hinweis="Quelle der eigenen OSM-Kacheln (monatlich, seit 19.12.2026); nur die Dateigröße."),
    Dienst("osm_api", "OSM-API (Ersatzweg)", "OpenStreetMap",
           "https://api.openstreetmap.org/api/capabilities", _osm_api),
    Dienst("website", "Website ol-karten-prep.web.app", "OL-Karten-prep",
           "https://ol-karten-prep.web.app/", _html),
    Dienst("api", "API (Symbolsätze)", "OL-Karten-prep",
           "https://ol-karten-prep.web.app/api/v1/symbolsaetze", _eigene_api),
]


# --- running the checks --------------------------------------------------------------

def pruefe(d: Dienst, session=requests) -> dict:
    """One check: {"ok": bool, "ms": int, "f": error text or None}."""
    t = time.monotonic()
    fehler = None
    try:
        r = session.request(d.methode, d.url, params=d.params, data=d.daten, timeout=TIMEOUT_S,
                            headers={"User-Agent": USER_AGENT, **(d.kopf or {})}, allow_redirects=True)
        if r.status_code >= 400:
            fehler = _kurz(f"HTTP {r.status_code}: {_text(r)}")
        else:
            d.pruefe(r)
    except requests.Timeout:
        fehler = f"keine Antwort in {TIMEOUT_S:.0f} s"
    except requests.RequestException as e:
        fehler = _kurz(f"nicht erreichbar ({type(e).__name__})")
    except ValueError as e:
        fehler = _kurz(str(e))
    return {"ok": fehler is None, "ms": round((time.monotonic() - t) * 1000), "f": fehler}


def pruefe_alle(session=requests) -> dict[str, dict]:
    dienste = [d for d in DIENSTE if d.aktiv]
    with ThreadPoolExecutor(max_workers=len(dienste)) as pool:
        ergebnisse = list(pool.map(lambda d: pruefe(d, session), dienste))
    return {d.key: e for d, e in zip(dienste, ergebnisse)}


# --- storage: one record per UTC day, {key: [{"t": "HH:MM", "ok", "ms", "f"}, ...]} ---

class MessSpeicher(Protocol):
    def anhaengen(self, tag: date, eintraege: dict[str, dict]) -> None: ...
    def tage(self, von: date, bis: date) -> dict[date, dict[str, list[dict]]]: ...


class DateiSpeicher:
    """Locally: one JSON file per day."""

    def __init__(self, ordner: Path):
        self.ordner = ordner

    def anhaengen(self, tag, eintraege):
        self.ordner.mkdir(parents=True, exist_ok=True)
        datei = self.ordner / f"{tag.isoformat()}.json"
        daten = json.loads(datei.read_text(encoding="utf-8")) if datei.exists() else {}
        for key, e in eintraege.items():
            daten.setdefault(key, []).append(e)
        datei.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")

    def tage(self, von, bis):
        out = {}
        for datei in sorted(self.ordner.glob("*.json")):
            tag = date.fromisoformat(datei.stem)
            if von <= tag <= bis:
                out[tag] = json.loads(datei.read_text(encoding="utf-8"))
        return out


class FirestoreMessSpeicher:
    """Cloud: collection "monitoring", one document per day (about 40 KB, far below 1 MB)."""

    def __init__(self, sammlung: str = "monitoring"):
        from google.cloud import firestore
        self._fs = firestore
        self._col = firestore.Client().collection(sammlung)

    def anhaengen(self, tag, eintraege):
        self._col.document(tag.isoformat()).set(
            {key: self._fs.ArrayUnion([e]) for key, e in eintraege.items()}, merge=True)

    def tage(self, von, bis):
        out = {}
        for doc in self._col.stream():
            tag = date.fromisoformat(doc.id)
            if von <= tag <= bis:
                out[tag] = doc.to_dict()
        return out


def messen(speicher: MessSpeicher, jetzt: datetime | None = None, session=requests) -> dict:
    """Run all checks and store them."""
    jetzt = jetzt or datetime.now(timezone.utc)
    ergebnisse = pruefe_alle(session=session)
    t = jetzt.strftime("%H:%M")
    speicher.anhaengen(jetzt.date(), {k: {"t": t, **e} for k, e in ergebnisse.items()})
    return {"zeit": jetzt.isoformat(timespec="seconds"), "ergebnisse": ergebnisse}


# --- summary for the page ----------------------------------------------------------------

def zusammenfassung(speicher: MessSpeicher, jetzt: datetime | None = None) -> dict:
    """Hourly buckets per service since BEGINN: [checks, ok, slow]; plus availability and the
    latest state. Hours are UTC; the page shows them in local time. During a pause the time axis
    and the "last 24 hours" end with the last check."""
    jetzt = jetzt or datetime.now(timezone.utc)
    tage = speicher.tage(BEGINN.date(), jetzt.date())
    letzte = max((_zeit(tag, e) for tag, daten in tage.items() for liste in daten.values() for e in liste),
                 default=None)
    pausiert = letzte is not None and jetzt - letzte > PAUSE_AB
    bis = letzte + timedelta(minutes=1) if pausiert else jetzt
    stunden = max(1, math.ceil((bis - BEGINN).total_seconds() / 3600))
    dienste = []
    for d in DIENSTE:
        eimer = [[0, 0, 0] for _ in range(stunden)]
        alle = []
        for tag, daten in tage.items():
            for e in daten.get(d.key, []):
                zeit = _zeit(tag, e)
                i = int((zeit - BEGINN).total_seconds() // 3600)
                if 0 <= i < stunden:
                    eimer[i][0] += 1
                    eimer[i][1] += e["ok"]
                    eimer[i][2] += e["ok"] and e["ms"] > LANGSAM_S * 1000
                alle.append((zeit, e))
        alle.sort(key=lambda z: z[0])
        letzte24 = [e for z, e in alle if z > bis - timedelta(hours=24)]
        fehler = [(z, e) for z, e in alle if not e["ok"]]
        dienste.append({
            "key": d.key, "name": d.name, "gruppe": d.gruppe, "hinweis": d.hinweis,
            "aktiv": d.aktiv,
            "stunden": eimer,
            "verfuegbar_24h": _anteil(letzte24),
            "verfuegbar_gesamt": _anteil([e for _, e in alle]),
            "antwortzeit_ms": round(statistics.median(e["ms"] for _, e in alle if e["ok"]))
            if any(e["ok"] for _, e in alle) else None,
            "aktuell": ({"zeit": alle[-1][0].isoformat(timespec="minutes"), "ok": alle[-1][1]["ok"],
                         "ms": alle[-1][1]["ms"], "fehler": alle[-1][1]["f"]} if alle else None),
            "letzter_fehler": ({"zeit": fehler[-1][0].isoformat(timespec="minutes"), "text": fehler[-1][1]["f"]}
                               if fehler else None),
            "messungen": len(alle),
        })
    return {"beginn": BEGINN.isoformat(), "stand": jetzt.isoformat(timespec="seconds"),
            "intervall_min": INTERVALL_MIN, "langsam_s": LANGSAM_S, "pausiert": pausiert,
            "letzte_pruefung": letzte.isoformat(timespec="minutes") if letzte else None,
            "dienste": dienste}


def _zeit(tag: date, e: dict) -> datetime:
    hh, mm = (int(x) for x in e["t"].split(":"))
    return datetime(tag.year, tag.month, tag.day, hh, mm, tzinfo=timezone.utc)


def _anteil(eintraege: list[dict]) -> float | None:
    return round(100 * sum(e["ok"] for e in eintraege) / len(eintraege), 1) if eintraege else None
