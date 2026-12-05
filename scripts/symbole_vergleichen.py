"""Compare an OOM symbol set (.omap) with OCAD symbol definitions (xlsx export of OCAD) and
list only *visible* differences: colour (CMYK), line width, dashes, double lines, area fill,
hatching/structure and point size.

    .\\.venv\\Scripts\\python.exe scripts\\symbole_vergleichen.py <oom.omap> <ocad.xlsx> <ocad-vergleich.txt>

The OCAD xlsx has no colour table; colours are referenced by number and name. Their CMYK values
are rebuilt from the "Farben vergleichen" section of an OCAD symbol comparison (txt), which
compares colours by *position*: the reference value is the bracketed one, components that are
not listed equal those of the compared map at the same position (an OCD export of the OOM set:
position 0 = "Registration black", then the OOM colours in order).
Background: project.md, feedback from the OL community 2026-12-04.
"""

from __future__ import annotations

import re
import sys
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree

OMAP = "{http://openorienteering.org/apps/mapper/xml/v2}"
XL = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
MM_TOL = 0.02          # differences below this (mm) are not visible in print
CMYK_TOL = 3           # percent points


@dataclass
class Farbe:
    name: str
    cmyk: tuple[float, float, float, float] | None     # percent, None = unknown

    def text(self) -> str:
        if self.cmyk is None:
            return f"{self.name} (CMYK ?)"
        return f"{self.name} ({'/'.join(f'{v:g}' for v in self.cmyk)})"


@dataclass
class Symbol:
    code: str
    name: str
    art: str                                    # Punkt, Linie, Fläche, Kombiniert, Text
    werte: dict[str, object] = field(default_factory=dict)


# --- OOM ---------------------------------------------------------------------------

def oom_lesen(path: Path) -> tuple[list[Farbe], dict[str, Symbol]]:
    root = etree.parse(str(path)).getroot()
    farben = [Farbe(c.get("name"), tuple(round(float(c.get(k)) * 100, 1) for k in "cmyk"))
              for c in root.find(f".//{OMAP}colors")]
    syms = {s.get("id"): s for s in root.find(f".//{OMAP}symbols") if s.tag == f"{OMAP}symbol"}

    def farbe(i):
        i = int(i)
        return farben[i] if 0 <= i < len(farben) else None

    def mm(v):
        return round(int(v) / 1000, 3)

    def kreis(box, cx, cy, r):
        box += [(cx - r, cy - r), (cx + r, cy + r)]

    def punkt(el, cx=0.0, cy=0.0, box=None) -> dict:
        """Drawn width x height (mm) of the visible parts of a point symbol."""
        top = box is None
        box = [] if top else box
        p = el.find(f"{OMAP}point_symbol")
        if p is None:
            return {}
        inner = int(p.get("inner_radius", 0)) / 1000
        outer = int(p.get("outer_width", 0)) / 1000
        if farbe(p.get("outer_color", -1)) and outer > 0:
            kreis(box, cx, cy, inner + outer)
        elif farbe(p.get("inner_color", -1)) and inner > 0:
            kreis(box, cx, cy, inner)
        for element in p.findall(f"{OMAP}element"):
            sub = element.find(f"{OMAP}symbol")
            obj = element.find(f"{OMAP}object")
            coords = [(int(a) / 1000, int(b) / 1000) for a, b, *_ in
                      (c.split() for c in (obj.findtext(f"{OMAP}coords") or "").split(";") if c.strip())]
            ls = sub.find(f"{OMAP}line_symbol")
            ar = sub.find(f"{OMAP}area_symbol")
            if ls is not None and farbe(ls.get("color", -1)):
                hw = int(ls.get("line_width", 0)) / 2000
                for x, y in coords:
                    kreis(box, cx + x, cy + y, hw)
            elif ar is not None and farbe(ar.get("inner_color", -1)):
                for x, y in coords:
                    kreis(box, cx + x, cy + y, 0)
            elif sub.find(f"{OMAP}point_symbol") is not None and coords:
                punkt(sub, cx + coords[0][0], cy + coords[0][1], box)
        if not top or not box:
            return {}
        xs, ys = [b[0] for b in box], [b[1] for b in box]
        return {"Größe (mm)": f"{max(xs) - min(xs):.2f} × {max(ys) - min(ys):.2f}"}

    out = {}
    for s in syms.values():
        code = s.get("code")
        if not code:
            continue
        typ = s.get("type")
        sym = Symbol(code, s.get("name"), {"1": "Punkt", "2": "Linie", "4": "Fläche", "8": "Text",
                                           "16": "Kombiniert"}.get(typ, typ))
        w = sym.werte
        if typ == "2":
            ls = s.find(f"{OMAP}line_symbol")
            if farbe(ls.get("color", -1)) and int(ls.get("line_width", 0)) > 0:
                w["Farbe"] = farbe(ls.get("color"))
                w["Breite (mm)"] = mm(ls.get("line_width"))
            if ls.get("dashed") == "true":
                w["Strich (mm)"] = mm(ls.get("dash_length"))
                w["Lücke (mm)"] = mm(ls.get("break_length"))
            b = ls.find(f"{OMAP}borders")
            if b is not None:
                for i, border in enumerate(b.findall(f"{OMAP}border")):
                    if farbe(border.get("color", -1)) and int(border.get("width", 0)) > 0:
                        w[f"Randlinie {i + 1} (mm)"] = mm(border.get("width"))
                        w[f"Randlinie {i + 1} Farbe"] = farbe(border.get("color"))
        elif typ == "4":
            a = s.find(f"{OMAP}area_symbol")
            if farbe(a.get("inner_color", -1)):
                w["Füllfarbe"] = farbe(a.get("inner_color"))
            for pat in a.findall(f"{OMAP}pattern"):
                if pat.get("type") == "1":
                    w["Schraffur Farbe"] = farbe(pat.get("color", -1))
                    w["Schraffur Breite (mm)"] = mm(pat.get("line_width", 0))
                    w["Schraffur Abstand (mm)"] = mm(pat.get("line_spacing", 0))
                elif pat.get("type") == "2":
                    w["Muster Abstand (mm)"] = mm(pat.get("point_distance", 0))
                    w["Muster Zeilen (mm)"] = mm(pat.get("line_spacing", 0))
                    w.update({f"Muster {k}": v for k, v in punkt(pat.find(f"{OMAP}symbol")).items()})
                    pc = pat.find(f"{OMAP}symbol/{OMAP}point_symbol")
                    if pc is not None and farbe(pc.get("inner_color", -1)):
                        w["Muster Farbe"] = farbe(pc.get("inner_color"))
        elif typ == "1":
            w.update(punkt(s))
        elif typ == "16":
            teile = [syms[p.get("symbol")] for p in s.iter(f"{OMAP}part") if p.get("symbol") in syms]
            w["Teile"] = ", ".join(t.get("name") for t in teile)
        out[code] = sym
    return farben, out


# --- OCAD --------------------------------------------------------------------------

def xlsx_lesen(path: Path) -> dict[str, list[dict[str, str]]]:
    z = zipfile.ZipFile(path)
    shared = ["".join(si.itertext()) for si in
              etree.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", XL)]
    wb = etree.fromstring(z.read("xl/workbook.xml"))
    rels = {r.get("Id"): r.get("Target") for r in etree.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    blaetter = {}
    for sh in wb.find("m:sheets", XL):
        xml = etree.fromstring(z.read("xl/" + rels[sh.get(f"{{{XL['r']}}}id")].removeprefix("/xl/")))
        zeilen = []
        for row in xml.iter(f"{{{XL['m']}}}row"):
            werte = {}
            for c in row.findall("m:c", XL):
                col = 0
                for ch in re.match(r"[A-Z]+", c.get("r")).group(0):
                    col = col * 26 + ord(ch) - 64
                v = c.find("m:v", XL)
                if v is not None:
                    werte[col - 1] = shared[int(v.text)] if c.get("t") == "s" else v.text
            zeilen.append(werte)
        kopf = zeilen[0] if zeilen else {}
        blaetter[sh.get("name")] = [{kopf[i]: z.get(i, "") for i in kopf} for z in zeilen[1:]]
    return blaetter


def ocad_farben(txt: Path, oom_farben: list[Farbe]) -> dict[str, Farbe]:
    """Rebuild the reference colours (by name) from the colour section of an OCAD comparison."""
    text = txt.read_text(encoding="utf-8-sig")
    teil = text.split("Symbole vergleichen:")[0]
    vorher = [Farbe("Registration black (all printed colors)", (100, 100, 100, 100))] + oom_farben
    ref: dict[str, Farbe] = {}
    for block in re.split(r"\n(?=\d+ )", teil)[1:]:
        kopf = re.match(r"(\d+) (.+?) <(\w+)>", block)
        if not kopf:
            continue
        i, status = int(kopf.group(1)), kopf.group(3)
        name = re.search(r"Name: .*?\[(.+?)\]", block)
        if status != "Bearbeitet" or i >= len(vorher):
            continue
        basis = list(vorher[i].cmyk)
        for k, feld in enumerate(("Cyan", "Magenta", "Gelb", "Schwarz")):
            m = re.search(rf"{feld}: [\d,]+\s+\[([\d,]+)\]", block)
            if m:
                basis[k] = float(m.group(1).replace(",", "."))
        refname = name.group(1) if name else vorher[i].name
        ref[refname] = Farbe(refname, tuple(basis))
    return ref


def ocad_symbole(xlsx: Path, farben: dict[str, Farbe]) -> dict[str, Symbol]:
    def f(text):
        m = re.match(r"\d+\((.*)\)", text or "")
        return (farben.get(m.group(1)) or Farbe(m.group(1), None)) if m else None

    def zahl(text):
        try:
            return float(str(text).replace(",", "."))
        except ValueError:
            return 0.0

    def code(text):
        nummer, _, nach = f"{float(text):.3f}".partition(".")
        return nummer if int(nach) == 0 else f"{nummer}.{int(nach)}"

    def elemente(text):
        """Drawn width x height (mm) of OCAD symbol elements (Line, Area, Circle, Dot)."""
        box = []
        num = r"(-?\d+(?:,\d+)?)"
        for teil in re.split(r"(?=\b(?:Line|Area|Circle|Dot),)", text or ""):
            if not teil.strip():
                continue
            breite = zahl((re.search(rf"LineWidth:{num}", teil) or [0, "0"])[1])
            durch = zahl((re.search(rf"Diameter:{num}", teil) or [0, "0"])[1])
            punkte = [(zahl(x), zahl(y)) for x, y in re.findall(rf"X\d+:{num}\(\d\),Y\d+:{num}", teil)]
            for x, y in punkte:
                r = (durch + breite) / 2 if teil.startswith(("Circle", "Dot")) else breite / 2
                box += [(x - r, y - r), (x + r, y + r)]
        if not box:
            return {}
        xs, ys = [b[0] for b in box], [b[1] for b in box]
        return {"Größe (mm)": f"{max(xs) - min(xs):.2f} × {max(ys) - min(ys):.2f}"}

    b = xlsx_lesen(xlsx)
    out = {}
    for z in b.get("Line Symbols", []):
        s = Symbol(code(z["SymNum"]), z["Description"], "Linie")
        w = s.werte
        if zahl(z["LineWidth"]) > 0:
            w["Farbe"] = f(z["LineColor"])
            w["Breite (mm)"] = zahl(z["LineWidth"])
        if zahl(z["MainLength"]) > 0 and zahl(z["MainGap"]) > 0:
            w["Strich (mm)"] = zahl(z["MainLength"])
            w["Lücke (mm)"] = zahl(z["MainGap"])
        if z.get("DblMode", "0") != "0":
            for i, seite in enumerate(("Left", "Right")):
                if zahl(z[f"Dbl{seite}Width"]) > 0:
                    w[f"Randlinie {i + 1} (mm)"] = zahl(z[f"Dbl{seite}Width"])
                    w[f"Randlinie {i + 1} Farbe"] = f(z[f"Dbl{seite}Color"])
            if z.get("DblFlags", "0") != "0" or zahl(z["DblWidth"]) > 0:
                w["Doppellinie Füllung"] = f(z["DblFillColor"])
        out[s.code] = s
    for z in b.get("Area Symbols", []):
        s = Symbol(code(z["SymNum"]), z["Description"], "Fläche")
        w = s.werte
        if z["FillOn"] == "1":
            w["Füllfarbe"] = f(z["FillColor"])
        if z["HatchMode"] not in ("", "0"):
            w["Schraffur Farbe"] = f(z["HatchColor"])
            w["Schraffur Breite (mm)"] = zahl(z["HatchLineWidth"])
            w["Schraffur Abstand (mm)"] = round(zahl(z["HatchDist"]) + zahl(z["HatchLineWidth"]), 3)
        if z["StructMode"] not in ("", "0"):
            w["Muster Abstand (mm)"] = zahl(z["StructWidth"])
            w["Muster Zeilen (mm)"] = zahl(z["StructHeight"])
            w.update({f"Muster {k}": v for k, v in elemente(z["StructureSymbolElement"]).items()})
            fc = re.search(r"Color:(\d+\([^)]*\))", z["StructureSymbolElement"] or "")
            if fc:
                w["Muster Farbe"] = f(fc.group(1))
        out[s.code] = s
    for z in b.get("Point Symbols", []):
        s = Symbol(code(z["SymNum"]), z["Description"], "Punkt")
        s.werte.update(elemente(z["SymbolElement"]))
        out[s.code] = s
    for z in b.get("Text Symbols", []):
        out[code(z["SymNum"])] = Symbol(code(z["SymNum"]), z["Description"], "Text")
    return out


# --- comparison --------------------------------------------------------------------

def unterschied(a, b) -> bool:
    if isinstance(a, Farbe) and isinstance(b, Farbe):
        if a.cmyk is None or b.cmyk is None:
            return False                     # reference CMYK unknown: cannot judge
        return max(abs(x - y) for x, y in zip(a.cmyk, b.cmyk)) > CMYK_TOL
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) > MM_TOL
    if isinstance(a, str) and isinstance(b, str) and "×" in a and "×" in b:
        return any(abs(float(x) - float(y)) > MM_TOL for x, y in zip(a.split(" × "), b.split(" × ")))
    return (a is None) != (b is None) or (a is not None and not isinstance(a, (Farbe, float, list)) and a != b)


def text(v) -> str:
    if v is None:
        return "–"
    if isinstance(v, Farbe):
        return v.text()
    if isinstance(v, float):
        return f"{v:.2f}".replace(".", ",")
    return str(v)


def farbpaare(oom: dict[str, Symbol], ocad: dict[str, Symbol]) -> list[str]:
    """Which OCAD colour is used where OOM uses which colour (same symbol, same property)."""
    paare: dict[tuple[str, str], list[str]] = {}
    for code in set(oom) & set(ocad):
        for k, a in oom[code].werte.items():
            b = ocad[code].werte.get(k)
            if isinstance(a, Farbe) and isinstance(b, Farbe):
                paare.setdefault((a.text(), b.text()), []).append(code)
    zeilen = ["| OOM-Farbe | OCAD-Farbe | sichtbar anders | Symbole |", "|---|---|---|---|"]
    for (a, b), codes in sorted(paare.items()):
        fa = next(oom[c].werte[k] for c in codes for k in oom[c].werte if isinstance(oom[c].werte[k], Farbe) and oom[c].werte[k].text() == a)
        fb = next(ocad[c].werte[k] for c in codes for k in ocad[c].werte if isinstance(ocad[c].werte[k], Farbe) and ocad[c].werte[k].text() == b)
        anders = "ja" if unterschied(fa, fb) else ("?" if fb.cmyk is None else "nein")
        zeilen.append(f"| {a} | {b} | {anders} | {len(codes)}: {', '.join(sorted(codes, key=lambda c: tuple(int(x) for x in c.split('.')))[:8])}{' …' if len(codes) > 8 else ''} |")
    return zeilen


def vergleichen(oom: dict[str, Symbol], ocad: dict[str, Symbol]) -> list[str]:
    zeilen = ["| Code | OOM | OCAD | Eigenschaft | OOM | OCAD |", "|---|---|---|---|---|---|"]
    def sortkey(c):
        return tuple(int(x) for x in c.split("."))
    for code in sorted(set(oom) | set(ocad), key=sortkey):
        o, c = oom.get(code), ocad.get(code)
        if o is None or c is None:
            zeilen.append(f"| {code} | {o.name if o else '–'} | {c.name if c else '–'} | "
                          f"{'nur in OCAD' if o is None else 'nur in OOM'} | | |")
            continue
        if o.art == "Kombiniert" or o.art != c.art:
            zeilen.append(f"| {code} | {o.name} | {c.name} | Art: {o.art} / {c.art} "
                          f"({o.werte.get('Teile', '')}) – von Hand prüfen | | |")
            continue
        for k in sorted(set(o.werte) | set(c.werte)):
            a, b = o.werte.get(k), c.werte.get(k)
            if isinstance(a, Farbe) and isinstance(b, Farbe):
                continue                     # colours: see the colour table
            if unterschied(a, b):
                zeilen.append(f"| {code} | {o.name} | {c.name} | {k} | {text(a)} | {text(b)} |")
    return zeilen


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    omap, xlsx, txt = (Path(a) for a in sys.argv[1:4])
    oom_farben, oom = oom_lesen(omap)
    ref_farben = ocad_farben(txt, oom_farben)
    ocad = ocad_symbole(xlsx, ref_farben)
    # OCAD writes the IOF sub-numbers with three digits: 105.100 = IOF 105.1, 203.101 = a variant
    # of 203.1 (OOM: 203.1.1). Use the OOM code where OOM has the symbol and OCAD has not.
    for c in list(ocad):
        haupt, _, sub = c.partition(".")
        if len(sub) == 3 and sub[0] != "0" and sub[1] == "0":
            neu = f"{haupt}.{sub[0]}" + (f".{sub[2]}" if sub[2] != "0" else "")
            if neu in oom and neu not in ocad:
                ocad[neu] = ocad.pop(c)
    print(f"# Symbolvergleich {omap.name} ↔ {xlsx.name}\n")
    print(f"{len(oom)} Symbole in OOM, {len(ocad)} in OCAD; {len(ref_farben)} OCAD-Farben mit CMYK rekonstruiert.\n")
    print("## Farben (OCAD, rekonstruiert)\n")
    for fb in sorted(ref_farben.values(), key=lambda x: x.name):
        print(f"- {fb.text()}")
    print("\n## Farben: welche Farbe wofür\n")
    print("\n".join(farbpaare(oom, ocad)))
    print("\n## Sichtbare Unterschiede außer Farben\n")
    print("\n".join(vergleichen(oom, ocad)))


if __name__ == "__main__":
    main()
