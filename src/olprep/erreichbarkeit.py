"""Check before a map job whether the servers it needs answer (user, 2026-12-19).

A job takes minutes and runs in a Cloud Run job; when a server is down it would fail only
then, after downloading everything else, and the user would start it again. So the API asks
every needed server once with a small request first (in parallel, at most about 15 s) and
refuses the job with the list of sources that are down; the website then offers to build the
map without them (Auftrag fields orthofoto, gelaende, kataster, osm).

Not checked: the Vienna WFS (contours fall back to the terrain model, the FMZK comes from our
own tiles) and our own data storage (failures fall back to the online services).
"""

from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

import pyproj
import requests

from .quellen import osm as osm_quelle
from .quellen import orthofoto_bev, osm_kacheln, wien, wien_fmzk
from .quellen import kataster as kataster_quelle
from .quellen.datenablage import ablage
from .quellen.gelaende import bev_urls
from .quellen.netz import QUELLEN_NAMEN, USER_AGENT
from .quellen.orthofoto import SOURCES
from .verarbeitung import fmzk
from .verarbeitung import kataster as kataster_zuordnung
from .verarbeitung.georef import gk_epsg

TIMEOUT = (5, 10)           # connect, read (s)
OVERPASS_PROBE = "[out:json][timeout:10];node(48.2060,16.4200,48.2070,16.4210);out ids 1;"


def _kachel(lon: float, lat: float, z: int = 17) -> tuple[int, int, int]:
    n = 2 ** z
    return z, int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n), int((lon + 180) / 360 * n)


def _orthofoto(a, session) -> str | None:
    """The orthophoto tile in the middle of the area, from the first source that has it
    (Vienna's own orthophoto answers 404 outside its coverage); if the tile server is down, the
    BEV files as in quellen/orthofoto.py."""
    w, s, e, n = a.bbox
    z, y, x = _kachel((w + e) / 2, (s + n) / 2)
    letzter = "keine Antwort"
    for src in SOURCES:
        try:
            r = session.get(src.url.format(z=z, y=y, x=x), headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        except requests.RequestException as err:
            letzter = type(err).__name__
            break                                   # both sources are on the same server
        if r.status_code == 404:
            continue                                # not covered by this source: try the next
        if r.status_code == 200 and r.content[:2] == b"\xff\xd8":
            return None
        letzter = f"HTTP {r.status_code}"
    epsg, bounds = _bereich(a)
    urls = [o["url"] for o in orthofoto_bev.operate(epsg, bounds)]
    return None if urls and _teil_downloads(urls, session) is None else letzter


def _bereich(a) -> tuple[int, tuple[float, float, float, float]]:
    w, s, e, n = a.bbox
    epsg = gk_epsg((w + e) / 2)
    return epsg, pyproj.Transformer.from_crs(4326, epsg, always_xy=True).transform_bounds(
        w, s, e, n, densify_pts=21)


def _gelaende(a, session) -> str | None:
    """First bytes of each BEV tile of the area."""
    return _teil_downloads([url for _, _, url in bev_urls(*_bereich(a))], session)


def _teil_downloads(urls: list[str], session) -> str | None:
    """First bytes of GeoTIFFs (the program reads them by range requests)."""
    for url in urls:
        try:
            r = session.get(url, headers={"User-Agent": USER_AGENT, "Range": "bytes=0-1023"}, timeout=TIMEOUT)
        except requests.RequestException as err:
            return type(err).__name__
        if r.status_code not in (200, 206) or r.content[:2] not in (b"II", b"MM"):
            return f"HTTP {r.status_code}"
    return None


def _kataster(a, session) -> str | None:
    """The cadastre tile in the middle of the area. If it is down but the area gets the Vienna
    FMZK instead (completely inside the city), the cadastre is not needed."""
    w, s, e, n = a.bbox
    x, y = kataster_quelle.kacheln(((w + e) / 2, (s + n) / 2) * 2)[0]
    try:
        r = session.get(kataster_quelle.URL.format(z=kataster_quelle.ZOOM, x=x, y=y),
                        headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        if r.status_code in (204, 404):                 # no data here (outside Austria)
            return None
        grund = f"HTTP {r.status_code}"
        if r.status_code == 200:
            kataster_quelle.nutzungsflaechen(r.content)
            return None
    except requests.RequestException as err:
        grund = type(err).__name__
    except ValueError:
        grund = "Antwort unlesbar"
    return None if _fmzk_statt_kataster(a) else grund


def _fmzk_statt_kataster(a) -> bool:
    """As in auftrag.ausfuehren: the FMZK is used if the area with its margin lies in Vienna."""
    from .auftrag import MARGIN_M
    w, s, e, n = a.bbox
    epsg = gk_epsg((w + e) / 2)
    if epsg != 31256 or a.symbolsatz not in fmzk.ZUORDNUNG:
        return False
    x0, y0, x1, y1 = pyproj.Transformer.from_crs(4326, epsg, always_xy=True).transform_bounds(
        w, s, e, n, densify_pts=21)
    try:
        return wien_fmzk.available() and wien.inside_vienna(
            (x0 - MARGIN_M, y0 - MARGIN_M, x1 + MARGIN_M, y1 + MARGIN_M))
    except Exception:                                   # city server or storage down: FMZK not usable
        return False


def _osm(a, session) -> str | None:
    """Our own tiles cover the area: nothing to check. Otherwise one Overpass server must give
    data (or, where allowed, the OSM API answer)."""
    speicher = ablage()
    if speicher is not None:
        try:
            if osm_kacheln.abgedeckt(a.bbox, speicher):
                return None
        except Exception:                           # storage trouble: the job would ask Overpass
            pass
    letzter = "keine Antwort"
    for url in osm_quelle.OVERPASS:
        try:
            r = session.post(url, data={"data": OVERPASS_PROBE}, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
            if r.status_code == 200 and "elements" in r.json() and "runtime error" not in str(r.json().get("remark", "")):
                return None
            letzter = f"HTTP {r.status_code}"
        except (requests.RequestException, ValueError) as err:
            letzter = type(err).__name__
    if osm_quelle.api_fallback_allowed():
        try:
            url = osm_quelle.OSM_API.rsplit("/", 1)[0] + "/capabilities"      # .../api/capabilities
            r = session.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
            if r.status_code == 200 and 'api="online"' in r.text:
                return None
        except requests.RequestException as err:
            letzter = type(err).__name__
    return letzter


PRUEFUNGEN: dict[str, Callable] = {"orthofoto": _orthofoto, "gelaende": _gelaende, "kataster": _kataster,
                                  "osm": _osm}


def pruefen(auftrag, session=requests) -> dict[str, str]:
    """{source key: short reason} for every needed source that does not answer; {} if all do.
    auftrag must be checked (Auftrag.geprueft())."""
    from .ressourcen import CRT_FILES
    # OSM is only imported where a .crt table exists (not for ISMTBOM)
    # and the cadastre where its land use is assigned to symbols (all four sets)
    nur_fuer = {"osm": CRT_FILES, "kataster": kataster_zuordnung.ZUORDNUNG}
    noetig = [k for k in PRUEFUNGEN if getattr(auftrag, k)
              and (k not in nur_fuer or auftrag.symbolsatz in nur_fuer[k])]
    with ThreadPoolExecutor(max_workers=len(noetig) or 1) as pool:
        ergebnisse = list(pool.map(lambda k: PRUEFUNGEN[k](auftrag, session), noetig))
    return {k: grund for k, grund in zip(noetig, ergebnisse) if grund}


def meldung(ausgefallen: dict[str, str]) -> str:
    namen = [QUELLEN_NAMEN[k] for k in ausgefallen]
    liste = namen[0] if len(namen) == 1 else ", ".join(namen[:-1]) + " und " + namen[-1]
    verb = "ist" if len(namen) == 1 else "sind"
    return (f"{liste} {verb} gerade nicht erreichbar. Du kannst die Karte ohne diese Daten erstellen "
            f"oder es später noch einmal versuchen.")
