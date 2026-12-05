"""Bring the shipped OOM 0.9.6 symbol sets ISOM 2017-2 and ISSprOM 2019 up to the IOF state of
Revision 6 (January 2024).

    .\\.venv\\Scripts\\python.exe scripts\\symbolsaetze_rev6.py

OOM 0.9.6 predates the IOF revisions of 2020-2024; OpenOrienteering has not published updated
sets (checked 2026-12-05). Sources: the IOF specifications (ISSprOM 2019-2 Rev. 6 PDF), the
change notes and symbol drawings on https://omapwiki.orienteering.sport/ (checked 2026-12-05),
cross-checked against OCAD symbol tables (not shipped). The list of changes is in
src/olprep/oom_symbolsaetze/LIESMICH.md.

The script sets absolute target values and checks the old value first, so it can be run again
safely; it stops if a file looks different than expected. ISOM sizes are given for 1:15 000; the
1:10 000 set stores them enlarged to 150 % (factor f).
Not done here (see LIESMICH.md): ISSprOM 410/411 split, 512 graphics, 416 dark green.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
SETS = ROOT / "src" / "olprep" / "oom_symbolsaetze"
NS = "{http://openorienteering.org/apps/mapper/xml/v2}"
NSURI = NS[1:-1]


def um(mm: float) -> str:
    return str(round(mm * 1000))


def symbol(root, code):
    hits = [s for s in root.find(f".//{NS}symbols") if s.get("code") == code]
    assert len(hits) == 1, f"symbol {code}: {len(hits)} found"
    return hits[0]


def hat_symbol(root, code) -> bool:
    return any(s.get("code") == code for s in root.find(f".//{NS}symbols"))


def setze(el, attr, alt: str | tuple[str, ...], neu: str, wo: str, log: list[str]) -> None:
    """Set el[attr] to `neu` if it still has the old value (or one of several old values)."""
    wert = el.get(attr)
    if wert == neu:
        return
    alte = alt if isinstance(alt, tuple) else (alt,)
    assert wert in alte, f"{wo}: {attr}={wert}, expected {alt} (or {neu})"
    el.set(attr, neu)
    log.append(f"{wo}: {attr} {wert} -> {neu}")


def umnummern(root, alt: str, neu: str, name_alt: str, name_neu: str, log: list[str]) -> None:
    """Renumber/rename a symbol (idempotent)."""
    s = symbol(root, neu) if hat_symbol(root, neu) and not hat_symbol(root, alt) else symbol(root, alt)
    if s.get("code") == neu and s.get("name") == name_neu:
        return
    setze(s, "code", alt, neu, f"{alt}", log)
    setze(s, "name", name_alt, name_neu, f"{neu} name", log)


def farbe(root, name_alt: str, name_neu: str, anteil_alt: float, anteil_neu: float, log: list[str]) -> None:
    """Change the screen of a black spot colour (e.g. 'Black 25%' -> 'Black 35%').

    In these sets the CMYK and RGB values are derived from the spot colour component
    (cmyk method="spotcolor"), so the component factor is what counts in OOM.
    """
    hits = [c for c in root.find(f".//{NS}colors") if c.get("name") in (name_alt, name_neu)]
    assert len(hits) == 1, f"colour {name_alt}: {len(hits)} found"
    c = hits[0]
    comps = c.findall(f"{NS}spotcolors/{NS}component")
    assert len(comps) == 1 and c.find(f"{NS}cmyk").get("method") == "spotcolor", name_alt
    wo = f"colour {name_neu}"
    setze(comps[0], "factor", f"{anteil_alt:g}", f"{anteil_neu:g}", wo, log)
    setze(c, "k", f"{anteil_alt:g}", f"{anteil_neu:g}", wo, log)
    rgb = c.find(f"{NS}rgb")
    for k in "rgb":
        setze(rgb, k, f"{1 - anteil_alt:g}", f"{1 - anteil_neu:g}", wo, log)
    setze(c, "name", name_alt, name_neu, wo, log)


def xml_symbol(xml: str):
    """Parse a symbol definition written without namespace into the OOM namespace."""
    return etree.fromstring(f'<symbol xmlns="{NSURI}" {xml.strip()[len("<symbol "):]}')


def einfuegen(root, nach: str, xml: str, log: list[str]) -> None:
    """Insert a new top-level symbol after symbol `nach` (skipped if the code exists)."""
    neu = xml_symbol(xml)
    code = neu.get("code")
    if hat_symbol(root, code):
        return
    symbols = root.find(f".//{NS}symbols")
    neu.set("id", f"neu{len(symbols)}")      # final ids: neu_nummerieren()
    symbol(root, nach).addnext(neu)
    symbols.set("count", str(len(symbols)))
    log.append(f"{code}: new symbol '{neu.get('name')}'")


def halbpunkt_linie(code, name, beschreibung, farbe_nr, breite, r, versatz, abstand, minimum) -> str:
    """Line with half dots on one side (105.2, 513.2). Values in mm.

    The half dot is a half disc of radius r whose flat side lies `versatz` away from the line
    centre (IOF Revision 6), joined to the centre line by a rectangle.
    """
    k = r * 0.5523   # Bezier approximation of a quarter circle
    d = versatz
    pts = [(-r, 0, 0), (-r, d, 1), (-r, d + k, 0), (-k, d + r, 0), (0, d + r, 1), (k, d + r, 0),
           (r, d + k, 0), (r, d, 0), (r, 0, 0), (-r, 0, 18)]
    coords = ";".join(f"{um(x)} {um(y)}" + (f" {fl}" if fl else "") for x, y, fl in pts) + ";"
    return f"""<symbol type="2" code="{code}" name="{name}"><description>{beschreibung}</description>
<line_symbol color="{farbe_nr}" line_width="{um(breite)}" minimum_length="{um(minimum)}" join_style="1" cap_style="0"
 start_offset="0" end_offset="0" segment_length="{um(abstand)}" end_length="{um(abstand * 0.45)}"
 show_at_least_one_symbol="true" minimum_mid_symbol_count="0" minimum_mid_symbol_count_when_closed="0"
 dash_length="4000" break_length="1000" dashes_in_group="1" in_group_break_length="500" mid_symbols_per_spot="1"
 mid_symbol_distance="0" mid_symbol_placement="2"><mid_symbol><symbol type="1" code="" name="Mid symbol">
<point_symbol rotatable="true" inner_radius="{um(r + d)}" inner_color="-1" outer_width="0" outer_color="-1" elements="1">
<element><symbol type="4" code=""><area_symbol inner_color="{farbe_nr}" min_area="0" patterns="0"/></symbol>
<object type="1"><coords count="{len(pts)}">{coords}</coords><pattern rotation="0"><coord x="0" y="0"/></pattern></object>
</element></point_symbol></symbol></mid_symbol></line_symbol></symbol>"""


def kartenwechsel(farbe_nr, kreis, seite, breite, versteckt: bool) -> str:
    """715 Continuing point after map exchange: circle (centre-line diameter `kreis`) with an
    equilateral triangle (side `seite`, centroid in the middle) pointing to the next control."""
    h = seite * math.sqrt(3) / 2
    oben, unten = um(-2 * h / 3), um(h / 3)
    coords = f"0 {oben};{um(seite / 2)} {unten};{um(-seite / 2)} {unten};0 {oben} 18;"
    return f"""<symbol type="1" code="715" name="Continuing point after map exchange"{' is_hidden="true"' if versteckt else ''}>
<description>Symbol marking the continuation of the course after the map flip or the map exchange. The triangle points in the direction of the following control.</description>
<point_symbol rotatable="true" inner_radius="{um(kreis / 2 - breite / 2)}" inner_color="-1" outer_width="{um(breite)}" outer_color="{farbe_nr}" elements="1">
<element><symbol type="2" code=""><line_symbol color="{farbe_nr}" line_width="{um(breite)}" minimum_length="0" join_style="2" cap_style="0"
 start_offset="0" end_offset="0" segment_length="4000" end_length="0" show_at_least_one_symbol="true" minimum_mid_symbol_count="0"
 minimum_mid_symbol_count_when_closed="0" dash_length="4000" break_length="1000" dashes_in_group="1" in_group_break_length="500"
 mid_symbols_per_spot="1" mid_symbol_distance="0"/></symbol>
<object type="1"><coords count="4">{coords}</coords><pattern rotation="0"><coord x="0" y="0"/></pattern></object>
</element></point_symbol></symbol>"""


def hatch_709(root, f: float, log: list[str]) -> None:
    """709 Out-of-bounds area: cross hatch 0.20 mm with a gap of 1.2 mm between the lines
    (OOM line_spacing is centre to centre: 1.4 mm). 1.2 was an intermediate value of this script."""
    for i, p in enumerate(symbol(root, "709").iter(f"{NS}pattern")):
        setze(p, "line_width", um(0.25 * f), um(0.20 * f), f"709 hatch {i + 1}", log)
        setze(p, "line_spacing", (um(0.8 * f), um(1.2 * f)), um(1.4 * f), f"709 hatch {i + 1}", log)


def neu_nummerieren(root, log: list[str]) -> None:
    """OOM reads symbol ids as positions in the symbol list (0, 1, 2 ... in file order).
    After inserting symbols, renumber them and update all references (combined symbol parts,
    example objects); otherwise a combined symbol may point to itself and OOM crashes with a
    stack overflow."""
    symbols = root.find(f".//{NS}symbols")
    neu = {s.get("id"): str(i) for i, s in enumerate(symbols)}
    if all(k == v for k, v in neu.items()):
        return
    for s in symbols:
        s.set("id", neu[s.get("id")])
    for el in root.iter(f"{NS}part", f"{NS}object"):
        if el.get("symbol") is not None:
            el.set("symbol", neu[el.get("symbol")])
    log.append("symbol ids renumbered in file order")


def isom(path: Path, log: list[str]) -> etree._ElementTree:
    tree = etree.parse(str(path))
    root = tree.getroot()
    f = 15000 / int(root.find(f"{NS}georeferencing").get("scale"))

    # --- Revision 6 (2024): dimensions and colour
    alt_top, neu_top = um(0.18 * f), um(0.25 * f)
    # 104 Earth bank: top line 0.18 -> 0.25 mm (main symbol, minimum size, separate top line)
    setze(symbol(root, "104").find(f"{NS}line_symbol"), "line_width", alt_top, neu_top, "104", log)
    setze(symbol(root, "104.2").find(f"{NS}line_symbol"), "line_width", alt_top, neu_top, "104.2", log)
    erstes = symbol(root, "104.1").find(f".//{NS}element/{NS}symbol/{NS}line_symbol")
    setze(erstes, "line_width", alt_top, neu_top, "104.1 top line", log)
    # 301 / 307: bank line and marsh outline 0.18 -> 0.12 mm; 308 minimum size lines 0.10 -> 0.12 mm
    for code in ("301.4", "307.2"):
        setze(symbol(root, code).find(f"{NS}line_symbol"), "line_width", um(0.18 * f), um(0.12 * f), code, log)
    for i, ls in enumerate(symbol(root, "308.1").iter(f"{NS}line_symbol")):
        setze(ls, "line_width", um(0.10 * f), um(0.12 * f), f"308.1 line {i + 1}", log)
    # 214 Bare rock: black 35 % (OOM 0.9.6: 25 %; the colour is only used by 214 and the OOM logo)
    farbe(root, "Black 25% (Grey)", "Black 35% (Grey)", 0.25, 0.35, log)

    # --- Revision 6: renumbered and new symbols
    umnummern(root, "105", "105.1", "Earth wall", "Earth wall", log)
    einfuegen(root, "105.1", halbpunkt_linie(
        "105.2", "Retaining earth wall",
        "A retaining earth wall is an abrupt change in ground level which can be clearly distinguished from its "
        "surroundings used for minor peat edges and cultivation terraces. If such a feature is higher than 1 m, it "
        "should be drawn with the symbol Earth bank (104). Half dots point to the lower level.\n"
        "Minimum height: 0.5 m.\nMinimum length (isolated): 1.4 mm (footprint 21 m).",
        6, 0.18 * f, 0.225 * f, 0.07 * f, 1.0 * f, 1.4 * f), log)
    # 203: both OOM variants of the rocky pit are now 203.1; 203.2 is the new dangerous pit
    umnummern(root, "203.1", "203.1", "Rocky pit or cave (without a distinct entrance)",
              "Rocky pit or cave", log)
    if not hat_symbol(root, "203.1.1"):
        umnummern(root, "203.2", "203.1.1", "Cave or rocky pit (with a distinct entrance)",
                  "Rocky pit or cave, with a distinct entrance (points into the cave)", log)
    einfuegen(root, "203.1.1", f"""<symbol type="1" code="203.2" name="Dangerous pit">
<description>A highly dangerous pit, vertical shaft or abyss where a fall into the pit could cause severe injury or death. It is strongly recommended not to use such a feature as a control point.
Footprint: 13.5 m diameter.</description>
<point_symbol inner_radius="{um(0.10 * f)}" inner_color="4" outer_width="{um(0.35 * f)}" outer_color="2" elements="0"/></symbol>""",
              log)
    # 513 Wall -> 513.1 and new 513.2 Retaining wall (2022, half dots shifted 0.05 mm in Revision 6)
    umnummern(root, "513", "513.1", "Wall", "Wall", log)
    einfuegen(root, "513.1", halbpunkt_linie(
        "513.2", "Retaining wall",
        "A significant wall of stone, concrete, wood or other materials which is seen only from one side. "
        "Half dot must point to the lower level.\nMinimum height: 0.5 m.\nMinimum length (isolated): 1.4 mm "
        "(footprint 21 m).", 2, 0.14 * f, 0.20 * f, 0.05 * f, 1.0 * f, 1.4 * f), log)
    # 715 Continuing point after map exchange (course symbol, hidden like the other 7xx in this set)
    einfuegen(root, "713", kartenwechsel(7, 5.0 * f, 4.0 * f, 0.35 * f, True), log)

    # --- Earlier IOF corrections (2020-2022) missing in OOM 0.9.6
    # 415 Distinct cultivation boundary 0.14 -> 0.10 mm (2020)
    setze(symbol(root, "415").find(f"{NS}line_symbol"), "line_width", um(0.14 * f), um(0.10 * f), "415", log)
    # 521 large buildings black 60 % (OOM: 65 %) -> 50 % (2022); colour used only by 521.3
    farbe(root, "Black 65%", "Black 50%", 0.65, 0.5, log)
    # 601 blue magnetic north lines 0.18 -> 0.12 mm (2022)
    setze(symbol(root, "601.3").find(f"{NS}line_symbol"), "line_width", um(0.18 * f), um(0.12 * f), "601.3", log)
    for p in symbol(root, "601.4").iter(f"{NS}pattern"):
        setze(p, "line_width", um(0.18 * f), um(0.12 * f), "601.4", log)
    # 709 Out-of-bounds area: cross hatch 0.25 -> 0.20 mm, gap 0.8 -> 1.2 mm (2022)
    hatch_709(root, f, log)
    return tree


def issprom(path: Path, log: list[str]) -> etree._ElementTree:
    tree = etree.parse(str(path))
    root = tree.getroot()
    # --- Revision 6 (2024): dimensions and colours
    # 113 Broken ground: dots 0.2 -> 0.3 mm; 210 Stony ground: dots 0.2 -> 0.25 mm
    for code, neu in (("113", 0.15), ("113.1", 0.15), ("113.2", 0.15), ("210", 0.125), ("210.1", 0.125)):
        s = symbol(root, code)
        dots = [p for p in s.iter(f"{NS}point_symbol") if p.get("inner_color") not in (None, "-1")]
        assert dots, code
        for i, p in enumerate(dots):
            setze(p, "inner_radius", um(0.10), um(neu), f"{code} dot {i + 1}", log)
    # 214 Bare rock: black 30 % -> 35 %
    farbe(root, "Black 30% for bare rock", "Black 35% for bare rock", 0.3, 0.35, log)
    # 404 Rough open land with scattered trees: dots 0.8 -> 0.7 mm
    for code in ("404", "404.1"):
        for p in symbol(root, code).iter(f"{NS}point_symbol"):
            setze(p, "inner_radius", um(0.40), um(0.35), code, log)
    # 415 Distinct cultivation boundary 0.10 -> 0.15 mm
    setze(symbol(root, "415").find(f"{NS}line_symbol"), "line_width", um(0.10), um(0.15), "415", log)
    # 509.2 Tramway: two lines 0.1 mm black 50 % -> 0.08 mm black 100 %
    border = symbol(root, "509.2").find(f".//{NS}border")
    setze(border, "width", um(0.10), um(0.08), "509.2", log)
    setze(border, "color", "10", "2", "509.2", log)
    # 513.2 Passable retained wall: minimum length 2.4 -> 1.4 mm, half dots shifted 0.05 mm
    ls = symbol(root, "513.2").find(f"{NS}line_symbol")
    setze(ls, "minimum_length", um(2.4), um(1.4), "513.2", log)
    pts = ls.find(f".//{NS}coords")
    if pts.text.startswith("-300 0 1;"):
        neu = xml_symbol(halbpunkt_linie("x", "x", "", 2, 0.21, 0.30, 0.05, 1.9, 1.4))
        neu_pts = neu.find(f".//{NS}coords")
        pts.text, pts.attrib["count"] = neu_pts.text, neu_pts.get("count")
        ls.find(f".//{NS}point_symbol").set("inner_radius", um(0.35))
        log.append("513.2: half dot 0.05 mm off the centre line")
    # 709 Out-of-bounds area: cross hatch 0.25 -> 0.20 mm, gap 0.8 -> 1.2 mm (2022);
    # border lines 0.25 -> 0.40 mm (Revision 6)
    hatch_709(root, 1, log)
    for code in ("709.1", "709.2"):
        setze(symbol(root, code).find(f"{NS}line_symbol"), "line_width", um(0.25), um(0.40), code, log)
    # 710.1 Crossing point: line 0.35 -> 0.5 mm, width 3.0 -> 4.5 mm, 1.0 mm apart in the middle
    for i, el in enumerate(symbol(root, "710.1").iter(f"{NS}element")):
        setze(el.find(f".//{NS}line_symbol"), "line_width", um(0.35), um(0.50), f"710.1 line {i + 1}", log)
        c = el.find(f".//{NS}coords")
        s = 1 if i == 0 else -1
        neu = f"-2250 {s * 1000} 1;-750 {s * 667};750 {s * 667};2250 {s * 1000} 16;"
        if c.text != neu:
            assert c.text == f"-1500 {s * 950} 1;-500 {s * 675};500 {s * 675};1500 {s * 950} 16;", c.text
            c.text = neu
            log.append(f"710.1 line {i + 1}: 4.5 mm wide")

    # --- Revision 6: renumbered and new symbols
    # 105 Small earth wall -> 105.1, line 0.18 (OOM: 0.21) -> 0.27 mm, dots 0.6 -> 0.7 mm
    umnummern(root, "105", "105.1", "Small earth wall", "Small earth wall", log)
    ls = symbol(root, "105.1").find(f"{NS}line_symbol")
    setze(ls, "line_width", um(0.21), um(0.27), "105.1", log)
    setze(ls.find(f".//{NS}point_symbol"), "inner_radius", um(0.30), um(0.35), "105.1 dot", log)
    einfuegen(root, "105.1", halbpunkt_linie(
        "105.2", "Retaining earth wall seen only from one side",
        "A retaining earth wall is an abrupt change in ground level which can be clearly distinguished from its "
        "surroundings used for minor peat edges and cultivation terraces. If such a feature is higher than 1 m, it "
        "should be drawn with the symbol Earth bank (104). Half dots point to the lower level.\n"
        "Minimum height: 0.5 m.\nMinimum length (isolated): 1.4 mm (footprint 5.6 m).",
        8, 0.27, 0.35, 0.11, 1.9, 1.4), log)
    # 533 Area with obstacles: dots 0.55 mm black 50 %, 0.75 mm apart, grid at 45 degrees
    einfuegen(root, "532.9", """<symbol type="4" code="533" name="Area with obstacles">
<description>An area with several man-made features that are too small or close to be mapped individually and that constitute obstacles to the runners. The area cannot be crossed at full speed.
Minimum area: 65 m².</description>
<area_symbol inner_color="-1" min_area="4060" patterns="1"><pattern type="2" angle="0.785398" line_spacing="750" line_offset="0" offset_along_line="0" point_distance="750"><symbol type="1" code="" name="Fill pattern 1"><point_symbol rotatable="true" inner_radius="275" inner_color="10" outer_width="0" outer_color="-1" elements="0"/></symbol></pattern></area_symbol></symbol>""",
              log)
    # 715 Continuing point after map exchange (sprint: circle 6.0 mm like the omapwiki drawing)
    einfuegen(root, "714.1", kartenwechsel(5, 6.0, 4.84, 0.35, False), log)

    # --- Earlier IOF corrections (2022) missing in OOM 0.9.6
    # 521 Building: black 60 % -> 50 % (colour used only by 521.1 and 521.3)
    farbe(root, "Black 60%", "Black 50% for buildings", 0.6, 0.5, log)
    # 505 Unpaved footpath: dashed side lines 0.10 -> 0.12 mm
    for code in ("505.1", "505.2"):
        b = symbol(root, code).find(f".//{NS}border")
        setze(b, "width", um(0.10), um(0.12), code, log)
        setze(b, "shift", um(0.05), um(0.06), code, log)
    return tree


def main() -> int:
    jobs = [(SETS / "10000" / "ISOM 2017-2_10000.omap", isom),
            (SETS / "15000" / "ISOM 2017-2_15000.omap", isom),
            (SETS / "4000" / "ISSprOM 2019_4000.omap", issprom)]
    for path, fn in jobs:
        log: list[str] = []
        tree = fn(path, log)
        neu_nummerieren(tree.getroot(), log)
        if log:
            tree.write(str(path), xml_declaration=True, encoding="UTF-8")
        print(f"{path.relative_to(ROOT)}: {len(log)} Änderungen")
        for line in log:
            print("   ", line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
