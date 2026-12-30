"""Usage statistics from server data only: no cookies, no script in the browser
(documentation/nutzungsstatistik.md, decisions of the user 2026-12-30).

Every night the Cloud Run job olprep-statistik (deploy/statistik.ps1) runs main():
  1. visits: reads the Firebase Hosting request log of the days not counted yet (Cloud Logging,
     kept only a few days), counts users, sessions, page views ... per Vienna day
  2. jobs: counts the map jobs in the Firestore collection "auftraege"
  3. stores only sums, one document per day, in the collection "statistik"
  4. deletes name and area of map jobs older than 30 days
GET /api/v1/statistik (api/main.py) adds the days up for web/statistik.html.

IP addresses are never stored here. A user is IP address + browser within one day. For "users of
the last 30 days", which cannot be added up from days, a day keeps a 2 KB bitmap: every user sets
one of 16384 bits (keyed hash). Very many different users share a bit, so it does not identify
anybody, but the number of set bits of 30 combined bitmaps gives a good estimate. Bitmaps are
deleted after 30 days.
"""

from __future__ import annotations

import gzip
import hashlib
import hmac
import json
import logging
import math
import os
import re
import secrets
import sys
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Protocol
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

log = logging.getLogger(__name__)

WIEN = ZoneInfo("Europe/Vienna")
BEGINN = date(2026, 11, 15)             # first stored map job
AUFBEWAHRUNG_TAGE = 30                  # name and area of a job, bitmaps
PROTOKOLL_TAGE = 3                      # retention of the request log (deploy/statistik.ps1)
NACHZAEHLEN_TAGE = 3                    # jobs are counted again: a map can be downloaded a day later
SESSION_PAUSE = timedelta(minutes=30)
BITS = 1 << 14
HOST = "ol-karten-prep.web.app"
EIGENE = (HOST, "ol-karten-prep.firebaseapp.com")
SEITEN = {"/": "Startseite", "/index.html": "Startseite", "/index": "Startseite",
          "/projektuebersicht.html": "Projektübersicht", "/projektuebersicht": "Projektübersicht",
          "/verfuegbarkeit.html": "Verfügbarkeit der Server", "/verfuegbarkeit": "Verfügbarkeit der Server",
          "/statistik.html": "Statistik", "/statistik": "Statistik",
          "/api/docs": "API-Dokumentation"}
AUFTRAEGE = "/api/v1/auftraege"
ABGELEHNT = {422: "Eingabe ungültig", 429: "zu viele gleichzeitig", 503: "Datenserver ausgefallen"}
ART = {"ISSprOM 2019": "Sprint", "ISOM 2017-2": "Wald", "ISMTBOM": "Mountainbike", "ISSkiOM 2019": "Ski"}
FORMAT = {"omap": "OpenOrienteering Mapper", "ocd": "OCAD"}
PAPIER = (("bis A5", (210, 148)), ("bis A4", (297, 210)), ("bis A3", (420, 297)))
QUELLEN = {"osm": "OpenStreetMap", "orthofoto": "Orthofoto", "gelaende": "Geländemodell", "kataster": "Kataster"}
BOT = re.compile(r"bot|crawl|spider|slurp|preview|scan|monitor|curl|wget|python|httpclient|okhttp|go-http|java/|"
                 r"headless|lighthouse|facebookexternalhit|whatsapp|OL-Karten-prep|Google-|^$", re.I)


# --- visits ------------------------------------------------------------------------

def geraet(ua: str) -> tuple[str, str, str]:
    """Rough device, browser and system from the browser's identification."""
    if re.search(r"iPad|Tablet|Android(?!.*Mobile)", ua):
        art = "Tablet"
    else:
        art = "Handy" if re.search(r"Mobi|iPhone|Android", ua) else "Computer"
    browser = next((n for m, n in ((r"Edg", "Edge"), (r"OPR|Opera", "Opera"), (r"SamsungBrowser", "Samsung"),
                                   (r"Firefox|FxiOS", "Firefox"), (r"Chrome|CriOS", "Chrome"),
                                   (r"Safari", "Safari")) if re.search(m, ua)), "andere")
    system = next((n for m, n in ((r"Windows", "Windows"), (r"iPhone|iPad", "iOS"), (r"Android", "Android"),
                                  (r"Mac OS", "macOS"), (r"Linux|X11", "Linux")) if re.search(m, ua)), "andere")
    return art, browser, system


def herkunft(referer: str | None) -> str | None:
    """Domain of a foreign referring page; None for our own pages or without one."""
    try:
        name = (urlsplit(referer or "").hostname or "").removeprefix("www.")
    except ValueError:
        return None
    return name if re.fullmatch(r"[a-z0-9.-]{3,60}", name) and name not in EIGENE else None


def besuche_zaehlen(eintraege: Iterable[dict], schluessel: bytes) -> dict:
    """Sums of one day from log entries {zeit, ip, ua, url, methode, status, referer, land}."""
    aufrufe, stunden, fehler, abgelehnt = Counter(), [0] * 24, Counter(), Counter()
    bots, besteller = 0, set()
    besuche: dict[tuple, list[tuple[datetime, dict]]] = {}
    for e in eintraege:
        if BOT.search(e["ua"] or ""):
            bots += 1
            continue
        wer = (e["ip"], e["ua"])
        pfad = urlsplit(e["url"]).path
        if e["status"] >= 400:
            if pfad == AUFTRAEGE and e["status"] in ABGELEHNT:
                abgelehnt[ABGELEHNT[e["status"]]] += 1
            else:
                fehler[str(e["status"])] += 1
        elif e["methode"] == "POST" and pfad == AUFTRAEGE:
            besteller.add(wer)
        elif e["methode"] == "GET" and pfad in SEITEN:
            aufrufe[SEITEN[pfad]] += 1
            stunden[e["zeit"].astimezone(WIEN).hour] += 1
            besuche.setdefault(wer, []).append((e["zeit"], e))
    sessions = 0
    woher, laender, geraete, browser, systeme = Counter(), Counter(), Counter(), Counter(), Counter()
    karte = bytearray(BITS // 8)
    for (ip, ua), liste in besuche.items():
        liste.sort(key=lambda z: z[0])
        vorher = None
        for zeit, e in liste:
            if vorher is None or zeit - vorher > SESSION_PAUSE:
                sessions += 1
                woher[herkunft(e["referer"]) or "direkt oder unbekannt"] += 1
            vorher = zeit
        for zaehler, wert in zip((geraete, browser, systeme), geraet(ua)):
            zaehler[wert] += 1
        laender[liste[0][1]["land"] or "unbekannt"] += 1
        bit = int.from_bytes(hmac.new(schluessel, f"{ip}|{ua}".encode(), hashlib.sha256).digest()[:4]) % BITS
        karte[bit // 8] |= 1 << bit % 8
    return {"nutzer": len(besuche), "sessions": sessions, "aufrufe": dict(aufrufe), "stunden": stunden,
            "herkunft": dict(woher.most_common(30)), "land": dict(laender), "geraet": dict(geraete),
            "browser": dict(browser), "system": dict(systeme), "fehler": dict(fehler),
            "abgelehnt": dict(abgelehnt), "besteller": len(besteller), "bots": bots, "karte": bytes(karte)}


def nutzer_schaetzen(karten: Iterable[bytes]) -> int:
    """Number of different users over several days from the combined bitmaps (linear counting)."""
    alle = 0
    for k in karten:
        alle |= int.from_bytes(k, "big")
    leer = BITS - alle.bit_count()
    return round(-BITS * math.log(max(leer, 1) / BITS))


# --- map jobs ----------------------------------------------------------------------

@lru_cache(maxsize=1)
def _laender():
    import shapely
    d = json.loads(gzip.decompress(Path(__file__).with_name("bundeslaender.json.gz").read_bytes()))
    return d["epsg"], [(n, shapely.from_wkt(w)) for n, w in d["laender"].items()]


def bundesland(bbox) -> str:
    import pyproj
    import shapely
    epsg, laender = _laender()
    p = shapely.Point(pyproj.Transformer.from_crs(4326, epsg, always_xy=True).transform(
        (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2))
    return next((n for n, g in laender if g.contains(p)), "Grenzgebiet")


def _groesse(a: dict) -> tuple[float, str]:
    """Area in km² and paper size."""
    from olprep.auftrag import _size_m
    b, h = _size_m(*a["bbox"])
    lang, kurz = max(b, h) / a["massstab"] * 1000, min(b, h) / a["massstab"] * 1000
    return b * h / 1e6, next((n for n, (x, y) in PAPIER if lang <= x + .5 and kurz <= y + .5), "bis A3")


def auftraege_zaehlen(docs: list[dict]) -> dict:
    """Sums of the map jobs of one day. Jobs without area (deleted after 30 days) must not get here."""
    z = {k: Counter() for k in ("status", "fehlerart", "art", "massstab", "papier", "format", "aequidistanz",
                                "zaehlkurve", "ohne", "bundesland", "weg")}
    km2 = sekunden = 0.0
    fertig = heruntergeladen = 0
    for d in docs:
        a = d["auftrag"]
        z["status"]["fertig" if d["status"] == "fertig" else "fehlgeschlagen"] += 1
        if d["status"] != "fertig":
            z["fehlerart"][d.get("fehlercode") or ("anderer Fehler" if d["status"] == "fehler" else "abgebrochen")] += 1
        z["art"][ART.get(a["symbolsatz"], a["symbolsatz"])] += 1
        z["massstab"][f"1:{a['massstab']}"] += 1
        flaeche, papier = _groesse(a)
        km2 += flaeche
        z["papier"][papier] += 1
        z["format"][FORMAT.get(a.get("dateiformat", "omap"), "andere")] += 1
        z["aequidistanz"][f"{a['aequidistanz']:g} m".replace(".", ",")] += 1
        z["zaehlkurve"][f"{a['zaehlkurve']:g} m".replace(".", ",")] += 1
        for k, n in QUELLEN.items():
            if a.get(k, True) is False:
                z["ohne"][n] += 1
        z["bundesland"][bundesland(a["bbox"])] += 1
        if d.get("weg"):
            z["weg"][d["weg"]] += 1
        if d["status"] == "fertig" and d.get("fertig_um"):
            fertig += 1
            sekunden += (d["fertig_um"] - d["erstellt"]).total_seconds()
        heruntergeladen += bool(d.get("heruntergeladen"))
    return {"anzahl": len(docs), "km2": round(km2, 3), "dauer_s": round(sekunden), "dauer_n": fertig,
            "heruntergeladen": heruntergeladen, **{k: dict(v) for k, v in z.items()}}


# --- storage -------------------------------------------------------------------------

class Speicher(Protocol):
    def tage(self) -> dict[date, dict]: ...
    def tag_schreiben(self, tag: date, werte: dict) -> None: ...        # merges top-level fields
    def schluessel(self) -> bytes: ...
    def auftraege(self, seit: date) -> dict[str, dict]: ...
    def auftrag_kuerzen(self, auftrag_id: str) -> None: ...


class FirestoreSpeicher:
    def __init__(self):
        from google.cloud import firestore
        self._fs = firestore
        self._db = firestore.Client()

    def tage(self):
        return {date.fromisoformat(d.id): d.to_dict() for d in self._db.collection("statistik").stream()}

    def tag_schreiben(self, tag, werte):
        # merge with a field list replaces these fields completely (no leftovers inside them)
        self._db.collection("statistik").document(tag.isoformat()).set(werte, merge=list(werte))

    def schluessel(self):
        doc = self._db.collection("intern").document("statistik")
        d = doc.get()
        if not d.exists:
            doc.set({"schluessel": secrets.token_bytes(32)})
            d = doc.get()
        return d.to_dict()["schluessel"]

    def auftraege(self, seit):
        frage = self._db.collection("auftraege").where("erstellt", ">=", _grenzen(seit)[0])
        return {d.id: d.to_dict() for d in frage.stream()}

    def auftrag_kuerzen(self, auftrag_id):
        # the ZIP name contains the map name
        self._db.collection("auftraege").document(auftrag_id).update(
            {"auftrag.name": self._fs.DELETE_FIELD, "auftrag.bbox": self._fs.DELETE_FIELD, "zip": None})


class CloudProtokoll:
    """Firebase Hosting requests of a period from their own log bucket (deploy/statistik.ps1)."""

    def __init__(self, projekt: str, region: str, bucket: str = "nutzung"):
        import google.auth
        from google.auth.transport.requests import AuthorizedSession
        cred, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        self._s = AuthorizedSession(cred)
        self._projekt = projekt
        self._ansicht = f"projects/{projekt}/locations/{region}/buckets/{bucket}/views/_AllLogs"

    def lesen(self, von: datetime, bis: datetime) -> Iterable[dict]:
        anfrage = {"resourceNames": [self._ansicht], "pageSize": 1000, "orderBy": "timestamp asc",
                   "filter": f'resource.type="firebase_domain" AND timestamp>="{von.isoformat()}" '
                             f'AND timestamp<"{bis.isoformat()}"'}
        while True:
            r = self._s.post("https://logging.googleapis.com/v2/entries:list", json=anfrage, timeout=60)
            r.raise_for_status()
            d = r.json()
            for e in d.get("entries", []):
                h = e.get("httpRequest", {})
                yield {"zeit": datetime.fromisoformat(e["timestamp"]), "ip": h.get("remoteIp", ""),
                       "ua": h.get("userAgent", ""), "url": h.get("requestUrl", ""),
                       "methode": h.get("requestMethod", ""), "status": int(h.get("status", 0)),
                       "referer": h.get("referer"), "land": e.get("jsonPayload", {}).get("remoteIpCountry")}
            if not d.get("nextPageToken"):
                return
            anfrage["pageToken"] = d["nextPageToken"]

    def bytes_gesendet(self, von: datetime, bis: datetime) -> int:
        """Data sent by Firebase Hosting and by the bucket with the finished maps."""
        summe = 0
        for metrik in ('metric.type="firebasehosting.googleapis.com/network/sent_bytes_count"',
                       'metric.type="storage.googleapis.com/network/sent_bytes_count" AND '
                       f'resource.labels.bucket_name="{self._projekt}-ergebnisse"'):
            r = self._s.get(f"https://monitoring.googleapis.com/v3/projects/{self._projekt}/timeSeries", timeout=60,
                            params={"filter": metrik, "interval.startTime": von.astimezone(timezone.utc).isoformat(),
                                    "interval.endTime": bis.astimezone(timezone.utc).isoformat(),
                                    "aggregation.alignmentPeriod": f"{int((bis - von).total_seconds())}s",
                                    "aggregation.perSeriesAligner": "ALIGN_SUM"})
            r.raise_for_status()
            summe += sum(int(float(p["value"].get("int64Value", p["value"].get("doubleValue", 0))))
                         for s in r.json().get("timeSeries", []) for p in s["points"])
        return summe


# --- the nightly run -------------------------------------------------------------------

def _grenzen(tag: date) -> tuple[datetime, datetime]:
    return (datetime.combine(tag, time(), WIEN), datetime.combine(tag + timedelta(days=1), time(), WIEN))


def auswerten(speicher: Speicher, protokoll, heute: date, protokoll_seit: date | None) -> None:
    """Count all finished days that are missing. protokoll_seit: first complete day of the request log."""
    tage = speicher.tage()
    gestern = heute - timedelta(days=1)

    # jobs: missing days and the last days again (later downloads); needs the area, so only days
    # whose jobs have not been shortened yet
    # not all jobs ever: those older than 30 days at the last run are already counted and shortened
    letzter = max((t for t, d in tage.items() if "auftraege" in d), default=None)
    docs = speicher.auftraege(letzter - timedelta(days=AUFBEWAHRUNG_TAGE + 5) if letzter else BEGINN)
    je_tag: dict[date, list[dict]] = {}
    for d in docs.values():
        if "bbox" in d["auftrag"]:
            je_tag.setdefault(d["erstellt"].astimezone(WIEN).date(), []).append(d)
    tag = BEGINN
    while tag <= gestern:
        if "auftraege" not in tage.get(tag, {}) or tag > gestern - timedelta(days=NACHZAEHLEN_TAGE):
            speicher.tag_schreiben(tag, {"auftraege": auftraege_zaehlen(je_tag.get(tag, []))})
        tag += timedelta(days=1)
    log.info("Aufträge gezählt: %d gespeichert", len(docs))

    # only after the sums are stored
    for auftrag_id, d in docs.items():
        if "bbox" in d["auftrag"] and d["erstellt"].astimezone(WIEN).date() < heute - timedelta(days=AUFBEWAHRUNG_TAGE):
            speicher.auftrag_kuerzen(auftrag_id)
            log.info("Name und Bereich von Auftrag %s gelöscht", auftrag_id)
    for tag, d in tage.items():
        if tag < heute - timedelta(days=AUFBEWAHRUNG_TAGE) and d.get("besuche", {}).get("karte"):
            speicher.tag_schreiben(tag, {"besuche": {**d["besuche"], "karte": None}})

    if protokoll_seit is None:
        return
    schluessel = speicher.schluessel()
    # today - PROTOKOLL_TAGE is already partly deleted
    tag = max(protokoll_seit, heute - timedelta(days=PROTOKOLL_TAGE - 1))
    while tag <= gestern:
        if "besuche" not in tage.get(tag, {}):
            von, bis = _grenzen(tag)
            z = besuche_zaehlen(protokoll.lesen(von, bis), schluessel)
            speicher.tag_schreiben(tag, {"besuche": {**z, "bytes": protokoll.bytes_gesendet(von, bis)}})
            log.info("Besuche %s: %d Nutzer*innen, %d Sessions", tag, z["nutzer"], z["sessions"])
        tag += timedelta(days=1)


# --- answer for the page ------------------------------------------------------------------

def _summe(teile: list[dict], felder: Iterable[str]) -> dict:
    out = {}
    for f in felder:
        werte = [t[f] for t in teile if f in t]
        if any(isinstance(w, dict) for w in werte):
            c = Counter()
            for w in werte:
                c.update(w)
            out[f] = dict(c.most_common())
        elif any(isinstance(w, list) for w in werte):
            out[f] = [sum(x) for x in zip(*werte)]
        else:
            out[f] = sum(werte)
    return out


BESUCH = ("sessions", "aufrufe", "stunden", "herkunft", "land", "geraet", "browser", "system", "fehler",
          "abgelehnt", "besteller", "bots", "bytes")
AUFTRAG = ("anzahl", "km2", "dauer_s", "dauer_n", "heruntergeladen", "status", "fehlerart", "art", "massstab",
           "papier", "format", "aequidistanz", "zaehlkurve", "ohne", "bundesland", "weg")


def _zeitraum(tage: dict[date, dict], mit_nutzern: bool) -> dict:
    besuche = [d["besuche"] for d in tage.values() if "besuche" in d]
    auftraege = [d["auftraege"] for d in tage.values() if "auftraege" in d]
    b = None
    if besuche:
        wochentage = [0] * 7
        for tag, d in tage.items():
            wochentage[tag.weekday()] += sum(d.get("besuche", {}).get("aufrufe", {}).values())
        b = {**_summe(besuche, BESUCH), "tage": len(besuche), "wochentage": wochentage,
             "nutzer_pro_tag": round(sum(x["nutzer"] for x in besuche) / len(besuche), 1),
             # users of several days cannot be added up; only within the lifetime of the bitmaps
             "nutzer": nutzer_schaetzen(x["karte"] for x in besuche if x.get("karte")) if mit_nutzern else None}
        # jobs per user who ordered on that day, only for the days with a request log
        bestellt = sum(d["auftraege"]["weg"].get("Website", 0) for d in tage.values()
                       if "besuche" in d and "auftraege" in d)
        b["auftraege_je_besteller"] = round(bestellt / b["besteller"], 1) if b["besteller"] and bestellt else None
    return {"besuche": b, "auftraege": _summe(auftraege, AUFTRAG)}


def zusammenfassung(speicher: Speicher) -> dict:
    tage = dict(sorted(speicher.tage().items()))
    letzter = max(tage, default=None)
    monat = {t: d for t, d in tage.items() if t > letzter - timedelta(days=AUFBEWAHRUNG_TAGE)} if letzter else {}
    mit_besuch = [t for t, d in tage.items() if "besuche" in d]
    return {"stand": letzter.isoformat() if letzter else None, "auftraege_seit": BEGINN.isoformat(),
            "besuche_seit": min(mit_besuch).isoformat() if mit_besuch else None,
            "monat": _zeitraum(monat, True), "gesamt": _zeitraum(tage, False),
            "tage": [{"tag": t.isoformat(), "auftraege": d.get("auftraege", {}).get("anzahl"),
                      **({"nutzer": d["besuche"]["nutzer"], "sessions": d["besuche"]["sessions"],
                          "aufrufe": sum(d["besuche"]["aufrufe"].values())} if "besuche" in d else {})}
                     for t, d in tage.items()]}


def main() -> int:
    logging.basicConfig(level=logging.INFO)
    seit = os.environ.get("OLPREP_PROTOKOLL_SEIT")          # set by deploy/hochladen.ps1
    auswerten(FirestoreSpeicher(), CloudProtokoll(os.environ["OLPREP_PROJEKT"], os.environ["OLPREP_REGION"]),
              datetime.now(WIEN).date(), date.fromisoformat(seit) if seit else None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
