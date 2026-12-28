"""Build the OSM tiles (quellen/osm_kacheln.py) from the Geofabrik extract of Austria.

    https://download.geofabrik.de/europe/austria-latest.osm.pbf   (about 820 MB, daily)
    https://download.geofabrik.de/europe/austria.poly               (area of the extract)

Only objects with one of the keys of our .crt tables are kept (KEYS), in Overpass "out geom"
form. Two passes over the file (pyosmium): first the multipolygon relations, to know which
untagged ways are needed as their members; then nodes and ways with node locations.
Output is buffered per tile and appended to gzip files in a work folder (memory stays low),
then uploaded; the manifest osm/aktuell.json is written last, so readers switch at once
(versionen.py: older versions are deleted only after that).
"""

from __future__ import annotations

import gzip
import json
import shutil
import time
from array import array
from datetime import date
from pathlib import Path

import requests
from shapely.geometry import MultiPolygon, Polygon, mapping

from ..quellen.datenablage import Ablage
from ..quellen.netz import USER_AGENT
from ..quellen.osm_kacheln import element_bbox, kacheln, name
from .versionen import neuer_ordner, umschalten

PBF_URL = "https://download.geofabrik.de/europe/austria-latest.osm.pbf"
POLY_URL = "https://download.geofabrik.de/europe/austria.poly"
GROSS_PUNKTE = 20_000       # multipolygons with more points are stored once (r/<id>.json.gz)
PUFFER_BYTES = 200_000_000  # flush the tile buffers to disk beyond this


def keys() -> list[str]:
    """Main OSM keys of all shipped .crt tables (what Overpass would be asked for)."""
    from ..ressourcen import CRT_FILES
    from ..verarbeitung import osm
    return sorted({k for s in CRT_FILES for k in osm.query_keys(osm.load_rules(s))})


def herunterladen(url: str, ziel: Path) -> Path:
    ziel.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, headers={"User-Agent": USER_AGENT}, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(ziel, "wb") as f:
            shutil.copyfileobj(r.raw, f, length=4 << 20)
        soll = int(r.headers.get("content-length", 0))
    if soll and ziel.stat().st_size != soll:
        raise RuntimeError(f"{url}: nur {ziel.stat().st_size} von {soll} Bytes geladen")
    return ziel


def poly_lesen(text: str) -> MultiPolygon:
    """Osmosis .poly format: name, then sections (a "!" prefix marks a hole), each ended by END."""
    zeilen = [z.strip() for z in text.splitlines()]
    teile, i = [], 1
    while i < len(zeilen) and zeilen[i] != "END":
        loch = zeilen[i].startswith("!")
        i += 1
        ring = []
        while zeilen[i] != "END":
            x, y = zeilen[i].split()[:2]
            ring.append((float(x), float(y)))
            i += 1
        i += 1
        teile.append((loch, ring))
    aussen = [Polygon(r) for loch, r in teile if not loch]
    loecher = [Polygon(r) for loch, r in teile if loch]
    gebiet = MultiPolygon(aussen).buffer(0)
    for h in loecher:
        gebiet = gebiet.difference(h)
    return gebiet if isinstance(gebiet, MultiPolygon) else MultiPolygon([gebiet])


class _Kachelschreiber:
    def __init__(self, ordner: Path):
        self.ordner = ordner
        self.puffer: dict[str, list[str]] = {}
        self.groesse = 0
        ordner.mkdir(parents=True, exist_ok=True)

    def add(self, el: dict) -> None:
        bb = element_bbox(el)
        if bb is None:
            return
        text = json.dumps(el, ensure_ascii=False, separators=(",", ":"))
        for ix, iy in kacheln(bb):
            self.puffer.setdefault(name(ix, iy), []).append(text)
            self.groesse += len(text)
        if self.groesse > PUFFER_BYTES:
            self.leeren()

    def leeren(self) -> None:
        for k, teile in self.puffer.items():
            with gzip.open(self.ordner / f"{k}.part.gz", "at", encoding="utf-8", compresslevel=5) as f:
                f.write("\n".join(teile) + "\n")
        self.puffer.clear()
        self.groesse = 0


def bauen(pbf: Path, arbeit: Path, gebiet: MultiPolygon, stand: str, melde=print) -> dict:
    """Write tiles into arbeit/k/*.part.gz (one JSON element per line) and large relations
    into arbeit/r/; returns counts."""
    import osmium

    schluessel = keys()
    t0 = time.time()

    # pass 1: multipolygon relations with one of the keys, and which ways they need
    relationen: dict[int, dict] = {}
    for r in osmium.FileProcessor(str(pbf), osmium.osm.RELATION).with_filter(osmium.filter.KeyFilter(*schluessel)):
        tags = dict(r.tags)
        if tags.get("type") != "multipolygon":
            continue
        relationen[r.id] = {"tags": tags, "members": [(m.ref, m.role) for m in r.members if m.type == "w"]}
    benoetigt = {ref for rel in relationen.values() for ref, _ in rel["members"]}
    melde(f"  Durchgang 1: {len(relationen)} Multipolygone, {len(benoetigt)} Wege dafür "
          f"({time.time() - t0:.0f} s)")

    # pass 2a: nodes and ways with one of the keys, with locations. The filter runs in C++ (the
    # location handler still sees every node), so Python only gets the objects we keep:
    # passing all ~80 million nodes through Python took over 40 minutes (2026-12-19).
    schreiber = _Kachelschreiber(arbeit / "k")
    wege: dict[int, array] = {}                     # geometry of member ways (lon, lat, lon, lat, ...)
    n_punkte = n_wege = 0
    for o in (osmium.FileProcessor(str(pbf), osmium.osm.NODE | osmium.osm.WAY).with_locations()
              .with_filter(osmium.filter.KeyFilter(*schluessel))):
        if o.is_node():
            loc = o.location
            if loc.valid():
                schreiber.add({"type": "node", "id": o.id, "lat": round(loc.lat, 7), "lon": round(loc.lon, 7),
                               "tags": dict(o.tags)})
                n_punkte += 1
        else:
            koord = _koordinaten(o)
            if koord is None:
                continue
            if o.id in benoetigt:
                wege[o.id] = koord
            schreiber.add({"type": "way", "id": o.id, "tags": dict(o.tags), "geometry": _geom(koord)})
            n_wege += 1
    melde(f"  Durchgang 2a: {n_punkte} Punkte, {n_wege} Wege ({time.time() - t0:.0f} s)")

    # pass 2b: the remaining (mostly untagged) member ways of the multipolygons
    fehlend = benoetigt - wege.keys()
    if fehlend:
        for o in (osmium.FileProcessor(str(pbf), osmium.osm.NODE | osmium.osm.WAY).with_locations()
                  .with_filter(osmium.filter.EntityFilter(osmium.osm.WAY))
                  .with_filter(osmium.filter.IdFilter(fehlend))):
            koord = _koordinaten(o)
            if koord is not None:
                wege[o.id] = koord
    melde(f"  Durchgang 2b: {len(fehlend)} weitere Wege für Multipolygone ({time.time() - t0:.0f} s)")

    # relations with their member geometry; very large ones once, as a stub in the tiles
    (arbeit / "r").mkdir(parents=True, exist_ok=True)
    n_gross = 0
    for rid, rel in relationen.items():
        members = [{"type": "way", "ref": ref, "role": role, "geometry": _geom(wege[ref])}
                   for ref, role in rel["members"] if ref in wege]
        if not members:
            continue
        el = {"type": "relation", "id": rid, "tags": rel["tags"], "members": members}
        if sum(len(m["geometry"]) for m in members) > GROSS_PUNKTE:
            (arbeit / "r" / f"{rid}.json.gz").write_bytes(
                gzip.compress(json.dumps(el, ensure_ascii=False, separators=(",", ":")).encode("utf-8")))
            bb = element_bbox(el)
            # the stub carries the bounding box as a two-point geometry, so it lands in the right tiles
            el = {"type": "relation", "id": rid, "tags": rel["tags"], "ausgelagert": True,
                  "members": [{"type": "way", "ref": 0, "role": "",
                               "geometry": [{"lat": bb[1], "lon": bb[0]}, {"lat": bb[3], "lon": bb[2]}]}]}
            n_gross += 1
        schreiber.add(el)
    schreiber.leeren()
    melde(f"  Multipolygone: {len(relationen)}, davon {n_gross} einzeln abgelegt ({time.time() - t0:.0f} s)")
    return {"punkte": n_punkte, "wege": n_wege, "multipolygone": len(relationen), "gross": n_gross}


_WKB = None


def _koordinaten(way) -> array | None:
    """lon, lat, lon, lat, ... of a way, rounded to 7 decimals (1 cm). The line is built in C++
    (WKB factory) and read with numpy: about twice as fast as a Python loop over the nodes."""
    global _WKB
    import numpy as np
    import osmium
    if _WKB is None:
        _WKB = osmium.geom.WKBFactory()
    try:
        wkb = bytes.fromhex(_WKB.create_linestring(way))
    except Exception:              # fewer than 2 distinct nodes with a location
        return None
    return array("d", np.round(np.frombuffer(wkb, dtype="<f8", offset=9), 7).tolist())


def _geom(koord: array) -> list[dict]:
    return [{"lat": koord[i + 1], "lon": koord[i]} for i in range(0, len(koord), 2)]


def hochladen(arbeit: Path, ablage: Ablage, gebiet: MultiPolygon, stand: str, quelle: dict,
              melde=print) -> dict:
    """Pack the tile parts into {"elements": [...]} files, upload everything, manifest last."""
    from concurrent.futures import ThreadPoolExecutor

    ordner = neuer_ordner(ablage, "osm", stand)
    namen = []

    def kachel_hoch(datei: Path):
        with gzip.open(datei, "rt", encoding="utf-8") as f:
            zeilen = [z for z in f.read().splitlines() if z]
        inhalt = '{"elements":[' + ",".join(zeilen) + "]}"
        ablage.schreiben(f"{ordner}/k/{datei.name.removesuffix('.part.gz')}.json.gz",
                         gzip.compress(inhalt.encode("utf-8"), compresslevel=6))
        return datei.name.removesuffix(".part.gz")

    with ThreadPoolExecutor(max_workers=16) as pool:
        namen = list(pool.map(kachel_hoch, sorted((arbeit / "k").glob("*.part.gz"))))
        list(pool.map(lambda d: ablage.schreiben(f"{ordner}/r/{d.name}", d.read_bytes()),
                      sorted((arbeit / "r").glob("*.json.gz"))))
    manifest = {"stand": stand, "ordner": ordner, "kacheln": sorted(namen),
                "gebiet": mapping(gebiet.simplify(0.001)), "quelle": quelle,
                "erstellt": date.today().isoformat()}
    manifest = umschalten(ablage, "osm", manifest, melde)
    melde(f"  {len(namen)} Kacheln hochgeladen nach {ordner}")
    return manifest


def aktualisieren(ablage: Ablage, arbeit: Path, melde=print) -> dict:
    """Download the extract, build and upload the tiles. Returns the manifest."""
    if arbeit.exists():
        shutil.rmtree(arbeit)
    arbeit.mkdir(parents=True)
    t = time.time()
    kopf = requests.head(PBF_URL, headers={"User-Agent": USER_AGENT}, timeout=60, allow_redirects=True)
    pbf = herunterladen(PBF_URL, arbeit / "austria-latest.osm.pbf")
    gebiet = poly_lesen(requests.get(POLY_URL, headers={"User-Agent": USER_AGENT}, timeout=60).text)
    import osmium
    stand = osmium.io.Reader(str(pbf), osmium.osm.osm_entity_bits.NOTHING).header().get(
        "osmosis_replication_timestamp", "")[:10] or date.today().isoformat()
    melde(f"  Geofabrik-Auszug Stand {stand}: {pbf.stat().st_size / 1e6:.0f} MB in {time.time() - t:.0f} s")
    zahlen = bauen(pbf, arbeit, gebiet, stand, melde)
    pbf.unlink()
    quelle = {"url": PBF_URL, "last_modified": kopf.headers.get("last-modified"), **zahlen}
    return hochladen(arbeit, ablage, gebiet, stand, quelle, melde)
