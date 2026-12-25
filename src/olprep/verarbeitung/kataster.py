"""BEV cadastre (land use, outside Vienna) assigned to orienteering symbols.

Data comes from quellen.kataster: {ns: geometry}. The cadastre has no paths, walls or trees,
and not every building; OpenStreetMap stays the source for these:
- Forest and open land of the cadastre give way to more specific OSM vegetation (user,
  2026-12-25): the cadastre counts clearings as forest and does not separate fields and meadows.
- Gardens are out of bounds (520), except public parks in OSM and gardens that OSM maps without
  saying they are private: these could be public and stay empty, so that nothing wrong is
  drawn (user, 2026-12-25).
- An OSM building, water or paved area is dropped only where the cadastre shows the same.
"""

from __future__ import annotations

from shapely import make_valid, prepare, union_all
from shapely.geometry import Polygon

from ..quellen.kataster import nur_flaechen
from . import osm as osm_zuordnung
from .flaechen import zeichnen

# kind of land use (ns) -> symbol code. Missing kinds are not drawn: 55 dwarf pines, 57 scrub,
# 58 forest roads (paths come from OSM), 61 wetland, 62/84/87/88 bare ground, quarries, rock,
# glaciers, 64/65 verges, 96 leisure areas.
_GEMEINSAM = {
    41: "521",                                              # buildings
    59: "301", 60: "301",                                   # rivers, lakes
    56: "405",                                              # forest
    40: "401", 48: "401", 54: "401",                        # farmland, meadows, alpine pastures
    53: "414",                                              # vineyards
    # gardens (user, 2026-12-25), building surroundings, business areas, cemeteries, railway
    52: "520", 83: "520", 63: "520", 72: "520", 92: "520",
}
ZUORDNUNG: dict[str, dict[int, str]] = {
    "ISSprOM 2019": {**_GEMEINSAM, 95: "501", 42: "501"},   # roads with pavements, car parks
    "ISOM 2017-2": {**_GEMEINSAM, 42: "501"},               # roads stay OSM lines
    "ISSkiOM 2019": {**_GEMEINSAM, 59: "301.2", 60: "301.2", 42: "501"},
    # other numbers than ISOM: 526 building, 527 settlement (houses and gardens, not out of
    # bounds). No OSM import for this set; cemeteries, railway and roads stay empty
    "ISMTBOM": {41: "526", 59: "301.2", 60: "301.2", 56: "405", 40: "401", 48: "401", 54: "401",
                53: "413", 52: "527", 83: "527", 63: "527", 42: "529.2"},
}
VEGETATION = {"401", "405", "413", "414"}      # give way to OSM vegetation
IMMER_ERSETZT = {"405", "520"}          # OSM symbols the cadastre always replaces (not 520.2: military)
WO_VORHANDEN = {"301", "501", "521"}    # ... only where it has the same symbol
PRIVAT = {"private", "no", "customers", "permit"}       # OSM access values of closed gardens
UEBERLAPPUNG = 0.3                      # share of the OSM object that counts as "the same"


def _vielleicht_oeffentlich(tags: dict[str, str]) -> bool:
    """OSM park, or a garden not marked as private."""
    if tags.get("leisure") == "park":
        return True
    return (tags.get("leisure") == "garden" and tags.get("access") not in PRIVAT
            and tags.get("garden:type") not in ("residential", "private"))


def _haupt(code: str) -> str:
    return code.split(".")[0]


class Kataster:
    """The symbols areas of one map: symbole = {symbol code: geometry in the map CRS}."""

    def __init__(self, flaechen: dict[int, object], symbolsatz: str, osm_daten=None, epsg=None, rules=None):
        gruppen: dict[str, list] = {}
        parks, vegetation = [], []
        if osm_daten:
            for f in osm_zuordnung.features(osm_daten, epsg):
                if f.geom.geom_type not in ("Polygon", "MultiPolygon"):
                    continue
                code = osm_zuordnung.symbol_for(f.tags, rules)
                if code and code.startswith("4") and _haupt(code) != "405":
                    vegetation.append(make_valid(f.geom))
                if _vielleicht_oeffentlich(f.tags):
                    parks.append(make_valid(f.geom))
        offen, park = union_all(vegetation), union_all(parks)
        for ns, geom in flaechen.items():
            code = ZUORDNUNG[symbolsatz].get(ns)
            if code is None:
                continue
            if code in VEGETATION:
                geom = nur_flaechen(geom.difference(offen))
            elif ns == 52:                                  # public parks and gardens are "gardens", too
                geom = nur_flaechen(geom.difference(park))
            gruppen.setdefault(code, []).append(geom)
        self.symbole = {c: nur_flaechen(union_all(g)) for c, g in gruppen.items()}
        for g in self.symbole.values():
            prepare(g)

    def ersetzt(self, code: str, geom) -> bool:
        """True if an OSM object (clipped, map CRS) is to be left out."""
        haupt = _haupt(code)
        if code in IMMER_ERSETZT:
            return True
        if haupt not in WO_VORHANDEN and haupt not in IMMER_ERSETZT:
            return False
        eigene = next((g for c, g in self.symbole.items() if _haupt(c) == haupt), Polygon())
        if not eigene.intersects(geom):
            return False
        geom = make_valid(geom)
        teil = eigene.intersection(geom)
        if geom.area > 0:
            return teil.area >= UEBERLAPPUNG * geom.area
        return geom.length == 0 or teil.length >= UEBERLAPPUNG * geom.length

    def add_to_map(self, doc, g) -> dict[str, int]:
        """Write the areas into the map. Returns counts per symbol name."""
        counts: dict[str, int] = {}
        for code, geom in sorted(self.symbole.items()):
            n = zeichnen(doc, g, code, geom)
            if n:
                counts[f"{code} {doc.symbol_names.get(code, code)}"] = n
        return counts
