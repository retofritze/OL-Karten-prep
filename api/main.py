"""HTTP API for map jobs (FastAPI).

Start locally (from the project folder):
    .\\.venv\\Scripts\\python.exe -m uvicorn api.main:app --reload
Then: http://127.0.0.1:8000/api/docs (interactive documentation, generated from this file).

A map takes 30 s to minutes, so the API works with jobs:
    POST /api/v1/auftraege  ->  GET /api/v1/auftraege/{id}  ...until "fertig"  ->  GET .../ergebnis

OLPREP_BETRIEB=cloud (set in the Cloud Run service) switches from local threads and files
to Firestore, Cloud Run Jobs and Cloud Storage (api/cloud.py).

Server monitoring, can be paused (api/monitoring.py): POST /api/v1/intern/pruefen (only for
Cloud Scheduler) and GET /api/v1/verfuegbarkeit (summary for web/verfuegbarkeit.html).
"""

from __future__ import annotations

import os
import sys
import time
from urllib.parse import urlsplit
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from olprep.auftrag import Auftrag, Eingabefehler  # noqa: E402
from olprep.ressourcen import SYMBOL_SETS  # noqa: E402

from . import monitoring, statistik  # noqa: E402
from .auftraege import FERTIG, Abgelaufen, Ausgelastet, Auftragsverwaltung, Eintrag  # noqa: E402

PREFIX = "/api/v1"
ARBEITSORDNER = Path(os.environ.get("OLPREP_API_ORDNER", ROOT / "output" / "api"))
ART = {"ISSprOM 2019": "Sprint", "ISOM 2017-2": "Wald", "ISMTBOM": "Mountainbike", "ISSkiOM 2019": "Ski"}


# --- data models (also the OpenAPI documentation) ------------------------------

class AuftragEingabe(BaseModel):
    name: str = Field(description="Kartenname, wird Datei- und Ordnername (Buchstaben, Ziffern, _ und -)",
                      examples=["stadion"])
    bbox: list[float] = Field(min_length=4, max_length=4,
                              description="Kartenbereich: West, Süd, Ost, Nord in Grad (WGS84)",
                              examples=[[16.415, 48.203, 16.427, 48.211]])
    massstab: int = Field(description="Maßstabszahl, z. B. 4000 für 1:4000; muss zum Symbolsatz passen",
                          examples=[4000])
    symbolsatz: str | None = Field(None, description="Standard: ISSprOM 2019 bei 1:4000, sonst ISOM 2017-2")
    aequidistanz: float | None = Field(None, description="Abstand der Höhenlinien in m; Standard 2,5 (Sprint) bzw. 5")
    zaehlkurve: float | None = Field(None, description="Abstand der Zählkurven in m, Vielfaches der Äquidistanz; "
                                                       "Standard 5 × Äquidistanz")
    osm: bool = Field(True, description="OpenStreetMap-Objekte (Gebäude, Wege, Zäune …) übernehmen")
    orthofoto: bool = Field(True, description="Orthofoto als Vorlage laden (false, wenn sein Server ausfällt)")
    gelaende: bool = Field(True, description="Geländemodell des BEV verwenden: Schummerung und berechnete "
                                             "Höhenlinien (false, wenn sein Server ausfällt; in Wien gibt es "
                                             "dann trotzdem die fertigen Höhenlinien der Stadt)")
    kataster: bool = Field(True, description="Flächen aus dem Kataster des BEV übernehmen (außerhalb "
                                             "Wiens; false, wenn sein Server ausfällt: dann kommen "
                                             "die Flächen aus OpenStreetMap)")
    dateiformat: str = Field("omap", description="Format der Kartendatei: „omap“ (OpenOrienteering Mapper) "
                                                 "oder „ocd“ (OCAD ab Version 12)", examples=["omap"])


class AuftragStatus(BaseModel):
    id: str
    name: str
    status: Literal["wartend", "laeuft", "fertig", "fehler"]
    fortschritt: int = Field(description="0 bis 100 (Prozent)")
    schritt: str = Field(description="Was gerade läuft, z. B. „Höhenlinien berechnen“")
    fehler: str | None = Field(None, description="Nur bei status „fehler“: was schiefgegangen ist")
    fehlercode: str | None = Field(
        None, description="Nur bei status „fehler“: Art des Fehlers für Programme, z. B. "
                          "„osm_nicht_erreichbar“, „gelaende_nicht_erreichbar“, „orthofoto_nicht_erreichbar“, "
                          "„kataster_nicht_erreichbar“ (dann lässt sich der Auftrag mit osm, gelaende, "
                          "orthofoto bzw. kataster = false neu anlegen)")
    einstellungen: AuftragEingabe = Field(description="Die geprüften Einstellungen des Auftrags "
                                                      "(mit eingesetzten Standardwerten)")
    abrufbar_bis: datetime | None = Field(
        None, description="Nur bei status „fertig“: bis wann das ZIP mindestens abrufbar ist (danach wird "
                          "es gelöscht); fehlt, wenn es keine Frist gibt (lokaler Betrieb)")


class Symbolsatz(BaseModel):
    name: str
    art: str
    massstaebe: list[int]


class Fehler(BaseModel):
    fehler: str


class QuellenFehler(BaseModel):
    fehler: str
    fehlercode: Literal["quellen_nicht_erreichbar"] = "quellen_nicht_erreichbar"
    nicht_erreichbar: dict[str, str] = Field(
        description="Ausgefallene Datenquellen (orthofoto, gelaende, kataster, osm) mit kurzem Grund; der Auftrag lässt "
                    "sich ohne sie anlegen, indem man die gleichnamigen Felder auf false setzt")


class UTF8JSONResponse(JSONResponse):
    """JSON with explicit charset: Windows PowerShell 5.1 otherwise decodes umlauts as Latin-1."""
    media_type = "application/json; charset=utf-8"


def _status(e: Eintrag, aufbewahrung: timedelta | None) -> AuftragStatus:
    bis = e.fertig_um + aufbewahrung if e.fertig_um and aufbewahrung else None
    a = e.auftrag
    einstellungen = AuftragEingabe(name=a.name, bbox=list(a.bbox), massstab=a.massstab, symbolsatz=a.symbolsatz,
                                   aequidistanz=a.aequidistanz, zaehlkurve=a.zaehlkurve, osm=a.osm,
                                   orthofoto=a.orthofoto, gelaende=a.gelaende, kataster=a.kataster,
                                   dateiformat=a.dateiformat)
    return AuftragStatus(id=e.id, name=a.name, status=e.status, fortschritt=e.fortschritt, schritt=e.schritt,
                         fehler=e.fehler, fehlercode=e.fehlercode, einstellungen=einstellungen, abrufbar_bis=bis)


def _fehler(code: int, text: str) -> JSONResponse:
    return UTF8JSONResponse(status_code=code, content={"fehler": text})


# --- app -----------------------------------------------------------------------

def _verwaltung_aus_umgebung():
    if os.environ.get("OLPREP_BETRIEB") == "cloud":
        from .cloud import CloudAuftragsverwaltung
        return CloudAuftragsverwaltung.aus_umgebung()
    return Auftragsverwaltung(ARBEITSORDNER)


class _KeineStatistik:
    """Locally nothing is counted."""

    def tage(self):
        return {}


def _statistikspeicher_aus_umgebung():
    return statistik.FirestoreSpeicher() if os.environ.get("OLPREP_BETRIEB") == "cloud" else _KeineStatistik()


def _messspeicher_aus_umgebung():
    if os.environ.get("OLPREP_BETRIEB") == "cloud":
        return monitoring.FirestoreMessSpeicher()
    return monitoring.DateiSpeicher(ARBEITSORDNER / "monitoring")


def _scheduler_erlaubt(request: Request) -> bool:
    """In the cloud only Cloud Scheduler may start the checks: it sends an OIDC token of the
    service account OLPREP_PRUEF_KONTO with audience monitoring.AUDIENZ. Locally always allowed."""
    if os.environ.get("OLPREP_BETRIEB") != "cloud":
        return True
    auth = request.headers.get("authorization", "")
    konto = os.environ.get("OLPREP_PRUEF_KONTO")
    if not auth.startswith("Bearer ") or not konto:
        return False
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token
    try:
        info = id_token.verify_oauth2_token(auth[7:], google_requests.Request(), audience=monitoring.AUDIENZ)
    except ValueError:
        return False
    return info.get("email") == konto and bool(info.get("email_verified"))


def create_app(verwaltung=None, messspeicher=None, pruefung_erlaubt=None, vorabpruefung=None,
               statistikspeicher=None) -> FastAPI:
    """verwaltung: Auftragsverwaltung (local) or CloudAuftragsverwaltung; default from environment.
    messspeicher, pruefung_erlaubt: storage and access check of the server monitoring.
    statistikspeicher: sums of the usage statistics (api/statistik.py).
    vorabpruefung(auftrag) -> {source: reason}: are the servers of a new job up (olprep.erreichbarkeit)."""
    verwaltung = verwaltung or _verwaltung_aus_umgebung()
    if vorabpruefung is None:
        from olprep import erreichbarkeit

        def vorabpruefung(a):               # looked up at call time (tests replace it)
            return erreichbarkeit.pruefen(a)
    pruefung_erlaubt = pruefung_erlaubt or _scheduler_erlaubt
    speicher_holen = (lambda: messspeicher) if messspeicher else _einmal(_messspeicher_aus_umgebung)
    app = FastAPI(
        title="OL-Karten-prep",
        default_response_class=UTF8JSONResponse,
        # under /api, so that Firebase Hosting forwards them to Cloud Run as well
        docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json",
        version="0.1.0",
        description="Bereitet Orientierungslauf-Karten für OpenOrienteering Mapper und OCAD vor: "
                    "Orthofoto, Höhenlinien, Schummerung und OpenStreetMap-Objekte, georeferenziert "
                    "und nach magnetisch Nord gedreht. Ein Auftrag liefert den Kartenordner als ZIP.",
    )
    app.state.verwaltung = verwaltung

    @app.middleware("http")
    async def no_cache(request: Request, call_next):
        # status changes every few seconds: the Firebase Hosting CDN must not cache it
        response = await call_next(request)
        response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first.get("loc", ()) if p != "body")
        return _fehler(422, f"{where}: {first.get('msg', 'ungültig')}" if where else first.get("msg", "ungültig"))

    @app.get(f"{PREFIX}/symbolsaetze", response_model=list[Symbolsatz], tags=["Einstellungen"],
             summary="Symbolsätze und erlaubte Maßstäbe")
    def symbolsaetze() -> list[Symbolsatz]:
        return [Symbolsatz(name=n, art=ART[n], massstaebe=list(s)) for n, s in SYMBOL_SETS.items()]

    @app.post(f"{PREFIX}/auftraege", status_code=202, response_model=AuftragStatus, tags=["Aufträge"],
              summary="Neuen Kartenauftrag anlegen",
              responses={422: {"model": Fehler, "description": "Eingabe ungültig"},
                         429: {"model": Fehler, "description": "Zu viele Aufträge gleichzeitig"},
                         503: {"model": QuellenFehler, "description": "Ein benötigter Datendienst antwortet "
                               "gerade nicht (vor dem Start geprüft); ohne ihn neu anlegen oder später"}})
    def auftrag_anlegen(eingabe: AuftragEingabe, request: Request):
        auftrag = Auftrag(eingabe.name, tuple(eingabe.bbox), eingabe.massstab, eingabe.symbolsatz,
                          eingabe.aequidistanz, eingabe.zaehlkurve, eingabe.osm, eingabe.orthofoto,
                          eingabe.gelaende, eingabe.kataster, eingabe.dateiformat)
        try:
            # check the servers before a job is started: the user learns at once, and no job
            # runs for minutes only to fail and be started a second time
            ausgefallen = vorabpruefung(auftrag.geprueft())
            if ausgefallen:
                from olprep.erreichbarkeit import meldung
                return UTF8JSONResponse(status_code=503, content=QuellenFehler(
                    fehler=meldung(ausgefallen), nicht_erreichbar=ausgefallen).model_dump())
            eintrag = verwaltung.anlegen(auftrag, weg=_weg(request))
        except Eingabefehler as e:
            return _fehler(422, str(e))
        except Ausgelastet as e:
            return _fehler(429, str(e))
        return _status(eintrag, verwaltung.aufbewahrung)

    @app.get(f"{PREFIX}/auftraege/{{auftrag_id}}", response_model=AuftragStatus, tags=["Aufträge"],
             summary="Status und Fortschritt abfragen",
             responses={404: {"model": Fehler, "description": "Auftrag nicht gefunden"}})
    def auftrag_status(auftrag_id: str):
        eintrag = verwaltung.holen(auftrag_id)
        if eintrag is None:
            return _fehler(404, f"Auftrag {auftrag_id} nicht gefunden")
        return _status(eintrag, verwaltung.aufbewahrung)

    @app.get(f"{PREFIX}/auftraege/{{auftrag_id}}/ergebnis", tags=["Aufträge"],
             summary="Fertigen Kartenordner als ZIP herunterladen",
             response_class=FileResponse,
             responses={200: {"content": {"application/zip": {}}, "description": "Kartenordner als ZIP"},
                        307: {"description": "Weiterleitung zum Download aus Cloud Storage (1 Stunde gültig)"},
                        404: {"model": Fehler, "description": "Auftrag nicht gefunden"},
                        409: {"model": Fehler, "description": "Auftrag noch nicht fertig"},
                        410: {"model": Fehler, "description": "Karte nach einem Tag gelöscht"}})
    def auftrag_ergebnis(auftrag_id: str):
        eintrag = verwaltung.holen(auftrag_id)
        if eintrag is None:
            return _fehler(404, f"Auftrag {auftrag_id} nicht gefunden")
        if eintrag.status != FERTIG or eintrag.zip is None:
            text = (f"Auftrag fehlgeschlagen: {eintrag.fehler}" if eintrag.fehler
                    else f"Auftrag läuft noch ({eintrag.fortschritt} %)")
            return _fehler(409, text)
        try:
            ziel = verwaltung.download(eintrag)
        except Abgelaufen as e:
            return _fehler(410, str(e))
        if isinstance(ziel, str):                       # cloud: signed URL of Cloud Storage
            return RedirectResponse(ziel, status_code=307)
        return FileResponse(ziel, media_type="application/zip", filename=f"{eintrag.auftrag.name}.zip")

    @app.post(f"{PREFIX}/intern/pruefen", include_in_schema=False)
    def monitoring_pruefen(request: Request):
        if not pruefung_erlaubt(request):
            return _fehler(403, "Nur für den Cloud Scheduler")
        return monitoring.messen(speicher_holen())

    zwischenspeicher: dict = {}

    @app.get(f"{PREFIX}/verfuegbarkeit", tags=["Monitoring"],
             summary="Verfügbarkeit der verwendeten Server")
    def verfuegbarkeit():
        # the page may be opened often: summarise at most every 5 minutes (Firestore reads),
        # and let the Firebase CDN keep the answer for 5 minutes as well
        if not zwischenspeicher or time.monotonic() - zwischenspeicher["t"] > 300:
            zwischenspeicher.update(t=time.monotonic(), daten=monitoring.zusammenfassung(speicher_holen()))
        return UTF8JSONResponse(zwischenspeicher["daten"], headers={"Cache-Control": "public, max-age=300"})

    statistik_holen = (lambda: statistikspeicher) if statistikspeicher else _einmal(_statistikspeicher_aus_umgebung)
    statistik_zwischen: dict = {}

    @app.get(f"{PREFIX}/statistik", tags=["Statistik"],
             summary="Nutzungsstatistik (nur Summen, einmal pro Nacht gezählt)")
    def nutzungsstatistik():
        # changes once a night: read the sums at most once an hour
        if not statistik_zwischen or time.monotonic() - statistik_zwischen["t"] > 3600:
            statistik_zwischen.update(t=time.monotonic(), daten=statistik.zusammenfassung(statistik_holen()))
        return UTF8JSONResponse(statistik_zwischen["daten"], headers={"Cache-Control": "public, max-age=3600"})

    # Locally the API also serves the website (web/), so both share one address as on Firebase,
    # where Hosting serves web/. Mounted last: the API routes above take precedence.
    web = ROOT / "web"
    if os.environ.get("OLPREP_BETRIEB") != "cloud" and web.is_dir():
        from fastapi.staticfiles import StaticFiles
        app.mount("/", StaticFiles(directory=web, html=True), name="web")

    return app


def _weg(request: Request) -> str:
    """Was the job ordered on our website or by another program? (usage statistics)"""
    von = request.headers.get("origin") or request.headers.get("referer") or ""
    return "Website" if urlsplit(von).hostname in statistik.EIGENE else "API"


def _einmal(erzeugen):
    """Create the object on first use (Firestore client only when the monitoring is used)."""
    ablage = []

    def holen():
        if not ablage:
            ablage.append(erzeugen())
        return ablage[0]
    return holen


app = create_app()
