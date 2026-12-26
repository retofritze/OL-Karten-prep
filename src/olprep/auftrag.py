"""A map job: the user's settings, their check, and the run that builds the map folder.

Used by the command line (scripts/make_map.py) and later by the API. Field names are the
ones of the API (api/main.py).

    auftrag = Auftrag("stadion", (16.415, 48.203, 16.427, 48.211), 4000).geprueft()
    ergebnis = ausfuehren(auftrag, Path("output"), melde=lambda schritt, prozent: ...)
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Callable

import pyproj
import requests

from .ausgabe.bilder import save_jpg
from .ausgabe.kartenordner import DATA_DIR, sources_text, write_zip
from .ausgabe.ocd import save_ocd
from .ausgabe.omap import OmapDocument
from .quellen import osm as osm_quelle
from .quellen import kataster as kataster_quelle
from .quellen import wien, wien_fmzk
from .quellen.netz import QuelleNichtErreichbar
from .quellen.orthofoto import WIEN, orthofoto
from .ressourcen import CRT_FILES, SYMBOL_SETS, SYMBOLSATZ_TITEL, default_symbol_set, symbol_set_file
from .verarbeitung import fmzk
from .verarbeitung import kataster as kataster_zuordnung
from .verarbeitung import osm as osm_zuordnung
from .verarbeitung.georef import Georeferencing, gk_epsg, gk_name
from .verarbeitung.hoehenlinien import contours
from .verarbeitung.schummerung import hillshade

MARGIN_M = 50                   # extra orthophoto and contours around the requested area

# Area the data sources cover (Austria, generous), WGS84: west, south, east, north
GEBIET = (9.4, 46.3, 17.2, 49.1)
# Largest map: the area must fit on A3 at the chosen scale, portrait or landscape
# (decision 2026-11-15: maps are printed on A3 at most). At 1:20 000 that is 8.4 × 5.94 km.
PAPIER_MM = (420, 297)
# Orthophoto resolution: 1 pixel = 0.025 mm on paper (10 cm at 1:4000, 25 cm at 1:10 000,
# 50 cm at 1:20 000), so a full A3 sheet has 16 800 × 11 880 pixels at every scale.
PIXEL_MM = 0.025
NAME_PATTERN = re.compile(r"[\w-]{1,60}")      # letters (incl. umlauts), digits, _ and -

DATEIFORMATE = ("omap", "ocd")                 # OpenOrienteering Mapper, OCAD 12

Melde = Callable[[str, int], None]              # (step, percent 0-100)


class Eingabefehler(ValueError):
    """Settings that cannot be used; the message says what to change."""


@dataclass(frozen=True)
class Auftrag:
    name: str                                       # map name = folder and file name
    bbox: tuple[float, float, float, float]         # west, south, east, north in degrees (WGS84)
    massstab: int                                   # scale denominator, e.g. 4000
    symbolsatz: str | None = None                   # default: ISSprOM 2019 at 1:4000, else ISOM 2017-2
    aequidistanz: float | None = None               # contour interval in m; default 2.5 (sprint) or 5
    zaehlkurve: float | None = None                 # index contour interval in m; default 5 × aequidistanz
    osm: bool = True                                # import OpenStreetMap objects
    orthofoto: bool = True                          # orthophoto template (left out when its server is down)
    gelaende: bool = True                           # BEV terrain model: hillshade, computed contours
    kataster: bool = True                           # BEV cadastre areas where the Vienna FMZK is not used
    dateiformat: str = "omap"                       # map file, one of DATEIFORMATE

    def geprueft(self) -> Auftrag:
        """Checked settings with all defaults filled in. Raises Eingabefehler."""
        if not NAME_PATTERN.fullmatch(self.name or ""):
            raise Eingabefehler("Name: 1–60 Zeichen, nur Buchstaben, Ziffern, _ und -")
        try:
            west, south, east, north = (float(v) for v in self.bbox)
        except (TypeError, ValueError):
            raise Eingabefehler("Bereich: vier Zahlen West, Süd, Ost, Nord (Grad)") from None
        if not (west < east and south < north):
            raise Eingabefehler("Bereich: West muss kleiner als Ost und Süd kleiner als Nord sein")
        gw, gs, go, gn = GEBIET
        if not (gw <= west and east <= go and gs <= south and north <= gn):
            raise Eingabefehler("Bereich liegt nicht in Österreich (nur dafür gibt es die Daten)")
        if self.symbolsatz is not None and self.symbolsatz not in SYMBOL_SETS:
            raise Eingabefehler(f"Unbekannter Symbolsatz {self.symbolsatz!r}, möglich: {', '.join(SYMBOL_SETS)}")
        try:
            symbolsatz = self.symbolsatz or default_symbol_set(self.massstab)
        except ValueError as e:
            raise Eingabefehler(str(e)) from None
        if self.massstab not in SYMBOL_SETS[symbolsatz]:
            raise Eingabefehler(f"{symbolsatz} gibt es nur für 1:"
                                + ", 1:".join(map(str, SYMBOL_SETS[symbolsatz])))

        if self.dateiformat not in DATEIFORMATE:
            raise Eingabefehler(f"Unbekanntes Dateiformat {self.dateiformat!r}, möglich: {', '.join(DATEIFORMATE)}")

        width_m, height_m = _size_m(west, south, east, north)
        long_mm, short_mm = (max(width_m, height_m) / self.massstab * 1000,
                             min(width_m, height_m) / self.massstab * 1000)
        if long_mm > PAPIER_MM[0] or short_mm > PAPIER_MM[1]:
            km = [p / 1000 * self.massstab / 1000 for p in PAPIER_MM]
            raise Eingabefehler(
                f"Bereich {width_m / 1000:.2f} × {height_m / 1000:.2f} km passt bei 1:{self.massstab} "
                f"nicht auf A3 (höchstens {km[0]:.2f} × {km[1]:.2f} km)")

        aequidistanz = (2.5 if symbolsatz.startswith("ISSprOM") else 5.0) \
            if self.aequidistanz is None else float(self.aequidistanz)
        if not aequidistanz > 0:
            raise Eingabefehler("Äquidistanz muss größer als 0 sein")
        zaehlkurve = 5 * aequidistanz if self.zaehlkurve is None else float(self.zaehlkurve)
        q = zaehlkurve / aequidistanz
        if abs(q - round(q)) > 1e-6 or q < 1:
            raise Eingabefehler(f"Zählkurvenabstand {zaehlkurve:g} m ist kein Vielfaches von {aequidistanz:g} m")

        return replace(self, bbox=(west, south, east, north), symbolsatz=symbolsatz,
                       aequidistanz=aequidistanz, zaehlkurve=zaehlkurve, osm=bool(self.osm),
                       orthofoto=bool(self.orthofoto), gelaende=bool(self.gelaende),
                       kataster=bool(self.kataster))


@dataclass
class Ergebnis:
    ordner: Path        # map folder
    karte: Path         # map file (.omap or .ocd)
    zip: Path | None
    osm_objekte: int    # imported OSM features (one can give several map objects)


def _size_m(west, south, east, north) -> tuple[float, float]:
    epsg = gk_epsg((west + east) / 2)
    xmin, ymin, xmax, ymax = pyproj.Transformer.from_crs(4326, epsg, always_xy=True).transform_bounds(
        west, south, east, north, densify_pts=21)
    return xmax - xmin, ymax - ymin


def _quiet(schritt: str, prozent: int) -> None:
    pass


def ausfuehren(auftrag: Auftrag, ziel: Path, melde: Melde = _quiet, mit_zip: bool = True) -> Ergebnis:
    """Build the map folder ziel/<name>/ (and ziel/<name>.zip) for a job.

    melde(schritt, prozent) is called at the start of each step and with 100 at the end.
    """
    a = auftrag.geprueft()
    west, south, east, north = a.bbox
    epsg = gk_epsg((west + east) / 2)
    to_proj = pyproj.Transformer.from_crs(4326, epsg, always_xy=True)
    xmin, ymin, xmax, ymax = to_proj.transform_bounds(west, south, east, north, densify_pts=21)
    area = (xmin - MARGIN_M, ymin - MARGIN_M, xmax + MARGIN_M, ymax + MARGIN_M)
    centre = (round((xmin + xmax) / 2), round((ymin + ymax) / 2))
    out_dir = ziel / a.name

    melde("Georeferenz berechnen", 0)
    g = Georeferencing.create(epsg, a.massstab, *centre)
    print(f"{a.name}: {a.symbolsatz} 1:{a.massstab}, EPSG:{epsg}, {xmax - xmin:.0f} × {ymax - ymin:.0f} m, "
          f"Deklination {g.declination}°, Grivation {g.grivation}°")

    doc = OmapDocument(symbol_set_file(a.symbolsatz, a.massstab))
    doc.set_georeferencing(g)

    data_dir = out_dir / DATA_DIR
    data_dir.mkdir(parents=True, exist_ok=True)     # also without images (sources left out)
    # OCAD finds images without path only next to the map file
    bild_dir = data_dir if a.dateiformat == "omap" else out_dir
    # data sources used (texts in ausgabe/kartenordner.py)
    quellen: set[str] = set()
    foto = None
    if a.orthofoto:
        melde("Orthofoto laden", 5)
        ortho = bild_dir / "orthofoto.jpg"
        try:
            foto = orthofoto(epsg, area, resolution=a.massstab * PIXEL_MM / 1000)
        except requests.RequestException as err:
            raise QuelleNichtErreichbar("orthofoto") from err
        save_jpg(foto.image, foto.transform, epsg, ortho)
        print(f"  Orthofoto {foto.resolution * 100:.0f} cm/Pixel -> {ortho.name}")
        doc.add_georeferenced_image(ortho, out_dir)
        quellen.add("wien_orthofoto" if foto.source.key == WIEN.key else "basemap")

    if a.gelaende:
        melde("Geländemodell laden, Schummerung berechnen", 40)
        shade = bild_dir / "schummerung.jpg"
        save_jpg(*hillshade(epsg, area), epsg, shade)
        print(f"  Schummerung 1 m/Pixel -> {shade.name}")
        doc.add_georeferenced_image(shade, out_dir, visible=foto is None)   # would hide the orthophoto
        quellen.add("bev")

    melde("Höhenlinien berechnen", 55)
    cont = contours(epsg, area, a.aequidistanz, a.zaehlkurve, a.massstab, gelaende=a.gelaende)
    for c in cont.contours:
        coords = list(c.line.coords)
        closed = c.line.is_ring
        points = [g.to_paper(x, y) for x, y in (coords[:-1] if closed else coords)]
        points = [p for i, p in enumerate(points) if i == 0 or p != points[i - 1]]
        if len(points) >= 2:
            doc.add_line("102" if c.index else "101", points, closed=closed)

    if cont.quelle == "wien":
        quellen.add("wien_hoehenlinien")

    # Vienna: buildings, traffic, green and water areas, walls from the Flächen-Mehrzweckkarte
    fmzk_note = None
    skip = None
    if epsg == 31256 and a.symbolsatz in fmzk.ZUORDNUNG and wien_fmzk.available():
        if wien.inside_vienna(area):
            melde("Flächen-Mehrzweckkarte Wien laden", 65)
            fl = wien_fmzk.flaechen(area)
            fcounts = fmzk.add_to_map(doc, g, fl, area, a.symbolsatz)
            n = sum(fcounts.values())
            print(f"  Flächen-Mehrzweckkarte: {len(fl)} Flächen gelesen, {n} Objekte übernommen")
            for symbol, k in sorted(fcounts.items(), key=lambda kv: -kv[1]):
                print(f"    {k:5d}  {symbol}")
            mauern = ", Mauern" if 71 in fmzk.ZUORDNUNG[a.symbolsatz] else ""
            fmzk_note = (f"Flächen-Mehrzweckkarte Wien: {n} Objekte (Gebäude, Verkehrs-, Grün- und "
                         f"Wasserflächen{mauern})."
                         + (" Diese Arten wurden nicht aus OpenStreetMap übernommen."
                            if a.osm and a.symbolsatz in CRT_FILES else ""))
            quellen.add("wien_fmzk")
            skip = lambda code, geom: fmzk.osm_ersetzt(a.symbolsatz, code)    # noqa: E731

    # everywhere else: land use areas of the BEV cadastre (drawn below, OSM refines them)
    kataster_note = None
    nutzung = None
    if "wien_fmzk" not in quellen and a.symbolsatz in kataster_zuordnung.ZUORDNUNG:
        if a.kataster:
            melde("Kataster laden", 67)
            try:
                nutzung = kataster_quelle.flaechen(area, epsg)
            except (requests.RequestException, ValueError) as err:
                raise QuelleNichtErreichbar("kataster") from err
        else:
            kataster_note = "Kataster: nicht verwendet (Karte ohne Kataster)."

    osm_note = "OpenStreetMap: nicht importiert."
    data = rules = None
    total = 0
    if a.osm and a.symbolsatz in CRT_FILES:
        melde("OpenStreetMap laden und zuordnen", 70)
        rules = osm_zuordnung.load_rules(a.symbolsatz)
        bbox_area = pyproj.Transformer.from_crs(epsg, 4326, always_xy=True).transform_bounds(
            *area, densify_pts=21)
        data = osm_quelle.download(bbox_area, osm_zuordnung.query_keys(rules),
                                   lambda tags: osm_zuordnung.symbol_for(tags, rules) is not None)
        (data_dir / "osm.json").write_text(json.dumps(data), encoding="utf-8")

    if nutzung:
        kat = kataster_zuordnung.Kataster(nutzung, a.symbolsatz, data, epsg, rules)
        kcounts = kat.add_to_map(doc, g)
        n = sum(kcounts.values())
        print(f"  Kataster: {n} Flächen übernommen")
        for symbol, k in sorted(kcounts.items(), key=lambda kv: -kv[1]):
            print(f"    {k:5d}  {symbol}")
        kataster_note = (f"Kataster des Bundesamts für Eich- und Vermessungswesen, Stand "
                         f"{date.today().isoformat()}: {n} Flächen (Gebäude, Straßen, Gewässer, Wald, "
                         "Gärten)" + ("; aus OpenStreetMap kommen Wege und alles, was im Kataster fehlt."
                                      if data is not None else "."))
        quellen.add("kataster")
        skip = kat.ersetzt

    if data is not None:
        counts = osm_zuordnung.add_to_map(doc, g, data, epsg, area, rules, skip=skip)
        total = sum(counts.values())
        print(f"  OpenStreetMap: {len(data['elements'])} Elemente geladen, {total} Objekte übernommen")
        for symbol, n in sorted(counts.items(), key=lambda kv: -kv[1]):
            print(f"    {n:5d}  {symbol}")
        stand = f" Datenstand {data['stand']} (Auszug von Geofabrik)." if data.get("stand") else ""
        osm_note = (f"OpenStreetMap: {total} Objekte, zugeordnet mit der Tabelle "
                    f"{CRT_FILES[a.symbolsatz]} aus OpenOrienteering Mapper.{stand} "
                    f"Rohdaten in {DATA_DIR}/osm.json.")
        quellen.add("osm")
    elif a.osm:
        print(f"  OpenStreetMap: keine Zuordnungstabelle für {a.symbolsatz}, übersprungen")

    melde("Karte speichern", 90)
    # first paragraph: facts about the map, abbreviations written out (user, 2026-11-16)
    sources = sources_text([
        f"Erstellt mit OL-Karten-prep am {date.today().isoformat()}.",
        f"Bereich (geografische Länge und Breite im World Geodetic System 1984): "
        f"West {west}, Süd {south}, Ost {east}, Nord {north}",
        f"Symbolsatz {a.symbolsatz} ({SYMBOLSATZ_TITEL[a.symbolsatz]}), Maßstab 1:{a.massstab}",
        f"Koordinatensystem {gk_name(epsg)}, Deklination {g.declination}° "
        f"(World Magnetic Model, Stichtag ist das Erstellungsdatum)",
        cont.note,
        *([f"Schummerung (Vorlage{', anfangs ausgeblendet' if a.orthofoto else ''}): aus dem "
           "Geländemodell des Bundesamts für Eich- und Vermessungswesen, Licht von Nordwesten."] if a.gelaende else
          ["Schummerung: nicht erstellt (Karte ohne Geländemodell)."]),
        *([] if a.orthofoto else ["Orthofoto: nicht geladen (Karte ohne Orthofoto)."]),
        *([fmzk_note] if fmzk_note else []),
        *([kataster_note] if kataster_note else []),
        osm_note,
    ], quellen, hoehenlinien_aus_bev=cont.quelle == "bev")
    doc.set_notes(sources)
    (out_dir / "QUELLEN.txt").write_text(sources + "\n", encoding="utf-8")

    karte = out_dir / f"{a.name}.{a.dateiformat}"
    if a.dateiformat == "ocd":
        save_ocd(doc, karte)
    else:
        doc.save(karte)
    print(f"geschrieben: {karte}")
    zip_path = write_zip(out_dir) if mit_zip else None
    melde("fertig", 100)
    return Ergebnis(out_dir, karte, zip_path, total)
