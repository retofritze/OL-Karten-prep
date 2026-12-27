"""Write OCAD 12 (.ocd) files from a finished OmapDocument.

The .omap document stays the single model of a map: this module translates its colours,
symbols (with their real graphics), objects, georeferencing, templates and notes.

File format: https://www.ocad.com/wiki/ocad/en/index.php?title=OCAD_12_File_Format, checked
against the exporter of OpenOrienteering Mapper (GPL-3, src/fileformats/ocd_file_export.cpp),
whose translation of line, area and combined symbols is followed here.

OCAD units: 1/100 mm (OOM: 1/1000 mm), y up (OOM: down), angles in 1/10 degree counter-clockwise.
"""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import rasterio

from .omap import CURVE_START, DASH_POINT, HOLE_POINT, NS, OmapDocument

# Coordinate system code of OCAD (string 1039, field i): grid 3 "Austria" * 1000 + zone
OCAD_GRID = {31254: 3035, 31255: 3036, 31256: 3038}

POINT, LINE, AREA, TEXT = 1, 2, 3, 4            # OCAD symbol and object types
OOM_POINT, OOM_LINE, OOM_AREA, OOM_TEXT, OOM_COMBINED = "1", "2", "4", "8", "16"
FLAT, ROUND, SQUARE, POINTED = "0", "1", "2", "3"        # OOM cap styles
MITER = "1"                                              # OOM join style
ROTATABLE = 1
HIDDEN = 2
ICON = 22                                       # icon width and height in pixels


def _q(tag: str) -> str:
    return f"{{{NS}}}{tag}"


def _size(value: float) -> int:
    """1/1000 mm -> 1/100 mm, halves away from zero."""
    return int(math.copysign(math.floor(abs(value) / 10 + 0.5), value))


def _coord(value: float) -> int:
    """1/1000 mm -> 1/100 mm, halves up (equal intervals for all coordinates)."""
    return math.floor(value / 10 + 0.5)


def _angle(radians: float) -> int:
    return round(10 * math.degrees(radians))


def _ascii(text: str) -> str:
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("Ä", "Ae"), ("Ö", "Oe"), ("Ü", "Ue"), ("ß", "ss")):
        text = text.replace(a, b)
    return text.encode("ascii", "replace").decode().replace("\t", " ").strip()


# --- coordinates ---------------------------------------------------------------------------

Punkt = tuple[int, int, int]                    # x, y, flags as in the .omap file


def _parse(text: str) -> list[Punkt]:
    out = []
    for p in text.strip().rstrip(";").split(";"):
        v = p.split()
        out.append((int(v[0]), int(v[1]), int(v[2]) if len(v) > 2 else 0))
    return out


def _poly(coords: list[Punkt], dash_flag: int = 1, k: float = 1.0) -> tuple[bytes, list[tuple[int, int]]]:
    """Coordinates as TDPoly (24 bit value, 8 bit flags) and the plain points in OCAD units."""
    out, points = [], []
    before = before2 = 0
    for i, (x, y, flags) in enumerate(coords):
        px, py = _coord(x * k), _coord(-y * k)
        fx = 1 if before & CURVE_START else 2 if before2 & CURVE_START else 0   # Bézier control points
        fy = 2 if i and before & HOLE_POINT else 0                              # first point of a hole
        if flags & DASH_POINT:
            fy |= dash_flag
        out += [px * 256 + fx, py * 256 + fy]
        points.append((px, py))
        before2, before = before, flags
    return struct.pack(f"<{len(out)}i", *out), points


def _parts(coords: list[Punkt]) -> list[list[Punkt]]:
    parts, start = [], 0
    for i, c in enumerate(coords):
        if c[2] & HOLE_POINT or i == len(coords) - 1:
            parts.append(coords[start:i + 1])
            start = i + 1
    return parts


def _flatten(coords: list[Punkt]) -> list[tuple[float, float]]:
    """Straight pieces instead of Bézier curves (for icons)."""
    out, i = [], 0
    while i < len(coords):
        if coords[i][2] & CURVE_START and i + 3 < len(coords):
            p = [c[:2] for c in coords[i:i + 4]]
            for t in (0, 0.25, 0.5, 0.75):
                w = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
                out.append(tuple(sum(a * b[j] for a, b in zip(w, p)) for j in (0, 1)))
            i += 3
        else:
            out.append(coords[i][:2])
            i += 1
    return out


# --- point symbol graphics (also used inside line and area symbols) ----------------------------

@dataclass
class Element:
    art: int                # 1 line, 2 area, 3 circle, 4 dot
    farbe: int
    coords: list[Punkt]
    breite: int = 0         # line width in 1/1000 mm
    durchmesser: int = 0
    flags: int = 0

    def bytes(self) -> bytes:
        poly, points = _poly(self.coords)
        return struct.pack("<hHhhhhhh", self.art, self.flags, self.farbe, _size(self.breite),
                           _size(self.durchmesser), len(points), 0, 0) + poly

    def reichweite(self) -> int:
        """Largest distance of the drawing from the origin in 1/100 mm, rounded like OCAD does."""
        width, diameter = _size(self.breite), _size(self.durchmesser)
        rand = {1: width // 2, 2: 0, 3: (diameter + width) // 2, 4: diameter // 2}
        return max(math.floor(math.hypot(_coord(x), _coord(-y)) + 0.5) for x, y, _ in self.coords) + rand[self.art]

    def verschoben(self, dx: int, dy: int) -> Element:
        return Element(self.art, self.farbe, [(x + dx, y + dy, f) for x, y, f in self.coords],
                       self.breite, self.durchmesser, self.flags)


def _color(value: str | None) -> int | None:
    return None if value is None or int(value) < 0 else int(value)


def _elements(point_symbol) -> list[Element]:
    """Elements of an OOM <point_symbol>: its dot and circle, then the element list."""
    if point_symbol is None:
        return []
    out = []

    def dot_and_circle(p, coords):
        radius, width = int(p.get("inner_radius")), int(p.get("outer_width"))
        inner, outer = _color(p.get("inner_color")), _color(p.get("outer_color"))
        if radius > 0 and inner is not None:
            out.append(Element(4, inner, coords, durchmesser=2 * radius))
        if width > 0 and outer is not None:
            out.append(Element(3, outer, coords, breite=width, durchmesser=2 * radius + width))

    dot_and_circle(point_symbol, [(0, 0, 0)])
    for e in point_symbol.findall(_q("element")):
        symbol = e.find(_q("symbol"))
        coords = _parse(e.find(f"{_q('object')}/{_q('coords')}").text)
        if symbol.get("type") == OOM_POINT:
            dot_and_circle(symbol.find(_q("point_symbol")), coords)
        elif symbol.get("type") == OOM_LINE:
            s = symbol.find(_q("line_symbol"))
            color, width = _color(s.get("color")), int(s.get("line_width"))
            if color is not None and width > 0:
                flags = 1 if s.get("cap_style") == ROUND else 4 if s.get("join_style") == MITER else 0
                out.append(Element(1, color, coords, breite=width, flags=flags))
        elif symbol.get("type") == OOM_AREA:
            color = _color(symbol.find(_q("area_symbol")).get("inner_color"))
            if color is not None:
                out.append(Element(2, color, coords))
    return out


# --- symbols -----------------------------------------------------------------------------------

@dataclass
class Symbol:
    """One OCAD symbol, ready to be written."""
    nummer: int
    name: str
    art: int
    daten: bytes                        # type-specific part (after the 796 byte head)
    # extent and colours as OCAD calculates them itself (compared with maps saved by OCAD 2020)
    extent: int = 0                     # reach of the drawing beyond the coordinates, 1/100 mm
    farben: list[int] = field(default_factory=list)     # in the order of drawing: fill, pattern, border
    flags: int = 0
    status: int = 0
    icon: bytes = b"\x7c" * (ICON * ICON)
    dash_flag: int = 1                  # meaning of OOM dash points: 1 corner, 8 dash point

    def bytes(self, position: int = 0) -> bytes:
        """position: of the record in the file, stored in the record itself"""
        colors = list(dict.fromkeys(self.farben))
        n = len(colors) if len(colors) <= 14 else -1
        colors = (colors + [0] * 14)[:14]
        name = " ".join(self.name.split())[:63].encode("utf-16-le")[:126]
        head = struct.pack("<iiBBBBBBBBiIBBh14h", 796 + len(self.daten), self.nummer, self.art, self.flags,
                           0, self.status, 0, 0, 0, 0, self.extent, position, 0, 0, n, *colors)
        return head + name.ljust(128, b"\0") + self.icon + bytes(128) + self.daten


def _symbol_numbers(codes: list[str]) -> dict[str, int]:
    """OCAD numbers (3 decimals, stored × 1000) of OOM symbol codes, all different.

    OCAD reads the part after the dot as a decimal: IOF symbol 501.1 is 501.100 in OCAD's own
    symbol sets. Two-digit numbers are extra symbols of OOM and become 501.010, 501.011 ...
    (as a decimal 501.10 would be the same as 501.1); a third part counts up: 203.1.1 -> 203.101.
    """
    numbers, used = {}, set()
    for code in codes:
        parts = [int(p) for p in code.split(".")] + [0, 0]
        n = parts[0] * 1000 + (parts[1] * 100 if parts[1] < 10 else parts[1]) + parts[2]
        while n in used or n <= 0:
            n += 1
        used.add(n)
        numbers[code] = n
    return numbers


class _SymbolSet:
    """Translates the symbols of an OOM symbol set. A combined symbol without counterpart in OCAD
    becomes several symbols, and each of its objects several objects (see `teile`)."""

    def __init__(self, doc: OmapDocument):
        self.elements = doc.root.find(f".//{_q('symbols')}").findall(_q("symbol"))
        self.by_id = {s.get("id"): s for s in self.elements}
        numbers = _symbol_numbers([s.get("code") for s in self.elements])
        self.number = {s.get("id"): numbers[s.get("code")] for s in self.elements}
        self.used = set(numbers.values())
        self.rgb = {int(c.get("priority")): tuple(float(c.find(_q("rgb")).get(k)) for k in "rgb")
                    for c in doc.root.find(_q("colors")).findall(_q("color"))}
        self.symbols: list[Symbol] = []
        self.teile: dict[str, list[Symbol | str]] = {}      # symbol id -> symbols (or ids) to draw it with
        for s in self.elements:
            self.teile[s.get("id")] = self._translate(s)

    def symbole(self, symbol_id: str) -> list[Symbol]:
        out = []
        for t in self.teile[symbol_id]:
            out += [t] if isinstance(t, Symbol) else self.symbole(t)
        return out

    def _free_number(self, after: int) -> int:
        while after in self.used:
            after += 1
        self.used.add(after)
        return after

    def _add(self, symbol: Symbol, source) -> Symbol:
        if source.get("is_hidden") == "true":
            symbol.status = HIDDEN
        self.symbols.append(symbol)
        return symbol

    def _translate(self, s) -> list[Symbol | str]:
        number, name, art = self.number[s.get("id")], s.get("name"), s.get("type")
        if art == OOM_COMBINED:
            return self._combined(s, number, name)
        make = {OOM_POINT: self._point, OOM_LINE: self._line, OOM_AREA: self._area, OOM_TEXT: self._text}[art]
        return [self._add(make(number, name, s), s)]

    # --- the four plain types

    def _point(self, number: int, name: str, s) -> Symbol:
        p = s.find(_q("point_symbol"))
        elements = _elements(p)
        data = b"".join(e.bytes() for e in elements)
        reach = max((e.reichweite() for e in elements), default=0)
        return Symbol(number, name, POINT, struct.pack("<Hh", len(data) // 8, 0) + data,
                      extent=reach, farben=[e.farbe for e in elements],
                      flags=ROTATABLE if p.get("rotatable") == "true" else 0,
                      icon=self._icon([(e, 0, 0) for e in elements], 23 * max(reach, 30)))

    def _text(self, number: int, name: str, s) -> Symbol:
        t = s.find(_q("text_symbol"))
        font, text = t.find(_q("font")), t.find(_q("text"))
        family = _ascii(font.get("family"))
        if family.lower() in ("sans serif", "sans-serif", ""):      # Qt's placeholder, no real font
            family = "Arial"
        color = _color(text.get("color")) or 0
        framing = t.find(_q("framing"))
        fr_color = _color(framing.get("color")) if framing is not None else None
        fr = (2, 4, fr_color, _size(int(framing.get("line_half_width")))) \
            if fr_color is not None and framing.get("mode") == "1" else (0, 0, 0, 0)
        data = (struct.pack("<B31s", len(family[:31]), family[:31].encode("ascii"))
                + struct.pack("<hhhBBhhhhhhhh", color, round(int(font.get("size")) / 25.4 * 72 / 100),
                              700 if font.get("bold") == "true" else 400, font.get("italic") == "true",
                              0, 0, 100, 1, 120, 0, 0, 0, 0)        # word spacing 100 %, centred
                + bytes(128) + struct.pack("<Hhhhh", 0, 0, 0, 0, 0)
                + struct.pack("<BBBi19s4h", fr[0], fr[1], 0, 0, b"", 0, 0, 0, 0)
                + struct.pack("<hhhHhh", fr[2], fr[3], 0, 0, 0, 0))
        letter = [Element(1, color, [(-700, 900, 0), (0, -900, 0), (700, 900, 0)], breite=260),
                  Element(1, color, [(-430, 250, 0), (430, 250, 0)], breite=220)]
        extent = math.floor(int(font.get("size")) / 80 + 0.5) + 2 * fr[3]
        return Symbol(number, name, TEXT, data, extent=extent, farben=[color] + ([fr_color] if fr[0] else []),
                      flags=ROTATABLE if t.get("rotatable") == "true" else 0,
                      icon=self._icon([(e, 0, 0) for e in letter], 2600))

    def _area(self, number: int, name: str, s, border: tuple[Symbol, object] | None = None, muster=None) -> Symbol:
        """border: line symbol drawn around the area, and its OOM element. muster: a second OOM
        area symbol without a fill of its own, whose pattern is laid over this one."""
        a = s.find(_q("area_symbol"))
        fill = _color(a.get("inner_color"))
        patterns = a.findall(_q("pattern"))
        rotatable = a.get("rotatable") == "true"
        if muster is not None:
            m = muster.find(_q("area_symbol"))
            patterns, rotatable = m.findall(_q("pattern")), m.get("rotatable") == "true"

        hatch = [p for p in patterns if p.get("type") == "1" and _color(p.get("color")) is not None]
        h_mode = h_color = h_width = h_dist = h_angle1 = h_angle2 = 0
        if hatch:       # OCAD: one or two directions with the same colour, width and distance
            if len(hatch) > 2 or len({(p.get("color"), p.get("line_width"), p.get("line_spacing")) for p in hatch}) > 1:
                raise ValueError(f"Schraffur von Symbol {number} gibt es in OCAD nicht")
            h_mode, h_color = len(hatch), int(hatch[0].get("color"))
            h_width, h_dist = _size(int(hatch[0].get("line_width"))), _size(int(hatch[0].get("line_spacing")))
            angles = [_angle(float(p.get("angle"))) % 1800 for p in hatch] + [0]
            h_angle1, h_angle2 = angles[:2]

        dots = [p for p in patterns if p.get("type") == "2"]
        elements, st_mode, width, height, angle, clip = _structure(dots, number)
        data = b"".join(e.bytes() for e in elements)

        colors = ([] if fill is None else [fill]) + ([h_color] if h_mode else []) + [e.farbe for e in elements]
        drawing = [(e, 0, 0) for e in self._area_icon(fill, hatch, h_dist * 10)]
        w, h = width * 10, height * 10
        window = max(3500, 1.6 * w, 1.6 * h * st_mode)
        for i in range(-3, 4) if w and h else ():
            for j in range(-3, 4):
                shift = w // 2 if st_mode == 2 and i % 2 else 0
                drawing += [(e, j * w + shift, i * h) for e in elements]
        extent = max((e.reichweite() for e in elements), default=0)
        if border is not None:
            symbol, line = border
            colors += symbol.farben
            extent = max(extent, symbol.extent)
            r = window / 2
            drawing.append((Element(1, symbol.farben[0], [(-r, -r, 0), (r, -r, 0), (r, r, 0), (-r, r, 0), (-r, -r, 0)],
                                    breite=max(2 * int(line.get("line_width")), window // 8)), 0, 0))
        head = struct.pack("<i7h4B3hBBhhH", border[0].nummer if border else 0, fill or 0, h_mode, h_color, h_width,
                           h_dist, h_angle1, h_angle2, fill is not None, border is not None, st_mode, clip,
                           width, height, angle, 0, 0, 0, 0, len(data) // 8)
        return Symbol(number, name, AREA, head + data, extent=extent, farben=colors,
                      flags=ROTATABLE if rotatable else 0, icon=self._icon(drawing, window))

    @staticmethod
    def _area_icon(fill: int | None, hatch: list, distance: int) -> list[Element]:
        big = 20000
        out = [] if fill is None else [Element(2, fill, [(-big, -big, 0), (big, -big, 0), (big, big, 0), (-big, big, 0)])]
        for p in hatch:
            a = float(p.get("angle"))
            dx, dy = math.cos(a), -math.sin(a)
            for i in range(-6, 7):
                x, y = -dy * i * distance, dx * i * distance
                out.append(Element(1, int(p.get("color")), [(x - big * dx, y - big * dy, 0), (x + big * dx, y + big * dy, 0)],
                                   breite=int(p.get("line_width"))))
        return out

    def _line(self, number: int, name: str, s, framing=None, double=None) -> Symbol:
        """framing, double: OOM line symbols of a combined symbol that OCAD draws in one line symbol
        (a wider line below; a filled double line)."""
        m = s.find(_q("line_symbol"))

        def value(key):
            return int(m.get(key, 0))

        color, width = _color(m.get("color")), value("line_width")
        if color is None or width <= 0:
            color, width = None, 0
        cap, join = m.get("cap_style"), m.get("join_style")
        style = 3 if cap == POINTED else 1 if cap == ROUND else 4 if join == MITER else 0

        point = {k: _elements(m.find(f"{_q(k)}/{_q('symbol')}/{_q('point_symbol')}"))
                 for k in ("mid_symbol", "dash_symbol", "start_symbol", "end_symbol")}
        mid = point["mid_symbol"]
        main = end = gap = gap2 = end_gap = 0
        dashed = m.get("dashed") == "true"
        dash, brk = value("dash_length"), value("break_length")
        if dashed and mid:                              # symbols in the middle of the dashes
            main, gap2 = _size(dash + brk), _size(brk)
            end = main // 2
        elif dashed and value("dashes_in_group") > 1:   # OCAD knows groups of two
            main = end = _size(2 * dash + value("in_group_break_length"))
            gap, gap2 = _size(brk), _size(value("in_group_break_length"))
            end_gap = gap2
        elif dashed:
            main, gap = _size(dash), _size(brk)
            end = main // 2 if m.get("half_outer_dashes") == "true" else main
        elif mid:
            main, end = _size(value("segment_length")), _size(value("end_length"))

        reach = [_size(width) // 2] + [e.reichweite() for es in point.values() for e in es]
        colors = [] if color is None else [color]
        colors += [e.farbe for es in point.values() for e in es]

        db = [0] * 10       # mode, flags, fill, left colour, right colour, width, left/right width, length, gap
        d = m if double is None else double.find(_q("line_symbol"))
        borders = d.findall(f"{_q('borders')}/{_q('border')}")
        double_width, fill = int(d.get("line_width")), None if double is None else _color(d.get("color"))
        if d.get("dashed") == "true" and borders:       # OOM: the dashes also cut the borders
            db[8:] = [_size(int(d.get("dash_length"))), _size(int(d.get("break_length")))]
        borders = [b for b in borders if _color(b.get("color")) is not None and int(b.get("width")) > 0]
        if borders:
            left, right = borders[0], borders[-1]
            lw, rw = int(left.get("width")), int(right.get("width"))
            middle = double_width - (lw + rw) / 2 + int(left.get("shift")) + int(right.get("shift"))
            db[0] = 1
            if left.get("dashed") == "true":
                db[0], db[8], db[9] = 3, _size(int(left.get("dash_length"))), _size(int(left.get("break_length")))
            if db[8]:
                db[0] = 4 if fill is not None and left.get("dashed") != "true" else 3
            db[3:8] = [int(left.get("color")), int(right.get("color")), _size(middle), _size(lw), _size(rw)]
            colors += [int(left.get("color")), int(right.get("color"))]
            reach.append(db[5] // 2 + max(db[6], db[7]))
            if fill is not None:
                db[1:3] = [1, fill]
                colors.append(fill)
        elif double is not None:
            raise ValueError(f"Doppellinie von Symbol {number} hat keinen Rand")

        fr = [0, 0, 0]
        if framing is not None:
            f = framing.find(_q("line_symbol"))
            fr = [int(f.get("color")), _size(int(f.get("line_width"))),
                  1 if f.get("cap_style") == ROUND else 4 if f.get("join_style") == MITER else 0]
            colors.append(fr[0])
            reach.append(fr[1] // 2)

        blocks = [b"".join(e.bytes() for e in point[k]) for k in ("mid_symbol", "dash_symbol", "start_symbol", "end_symbol")]
        sizes = [len(b) // 8 for b in blocks]
        head = struct.pack("<13hHH8h3hHhBB3h5HBB",
                           color or 0, _size(width), style, _size(value("start_offset")), _size(value("end_offset")),
                           main, end, gap, gap2, end_gap,
                           0 if m.get("show_at_least_one_symbol") == "true" else -1,
                           max(1, value("mid_symbols_per_spot")) if mid else 0,
                           _size(value("mid_symbol_distance")) if mid else 0,
                           *db, 0, 0, 0,                                # background colour, reserved
                           0, 0, 0, 0,                                  # tapering lines
                           *fr, sizes[0], 0, *sizes[1:],
                           (4 if sizes[1] else 0) | (2 if sizes[2] else 0) | (1 if sizes[3] else 0), 0)
        return Symbol(number, name, LINE, head + b"".join(blocks), extent=max(reach), farben=colors,
                      dash_flag=8 if dashed and not point["dash_symbol"] else 1,
                      icon=self._icon(self._line_icon(color, width, dash if dashed else 0, brk, point, db, fr),
                                      max(3000, 24 * max(reach), 1.4 * (dash + brk) if dashed else 0)))

    @staticmethod
    def _line_icon(color, width, dash, brk, point, db, fr) -> list[tuple[Element, int, int]]:
        r = 20000
        out = []

        def line(c, w, y=0, x1=-r, x2=r):
            out.append((Element(1, c, [(x1, y, 0), (x2, y, 0)], breite=w), 0, 0))

        if fr[1]:
            line(fr[0], fr[1] * 10)
        if db[1]:
            line(db[2], db[5] * 10)
        if db[0]:
            for c, w, side in ((db[3], db[6], -1), (db[4], db[7], 1)):
                line(c, w * 10, side * (db[5] + w) * 5)
        if color is not None:
            if dash:
                for i in (-2, -1, 0, 1, 2):
                    x = i * (dash + brk)
                    line(color, width, 0, x - dash / 2, x + dash / 2)
            else:
                line(color, width)
        for k in ("mid_symbol", "dash_symbol", "start_symbol", "end_symbol"):
            if point[k]:                                # one kind is enough to recognise the symbol
                out += [(e, 0, 0) for e in point[k]]
                break
        return out

    # --- combined symbols

    def _combined(self, s, number: int, name: str) -> list[Symbol | str]:
        parts = []              # (OOM symbol, private)
        for p in s.iter(_q("part")):
            private = p.get("private") == "true"
            parts.append((p.find(_q("symbol")) if private else self.by_id[p.get("symbol")], private))
        areas = [p for p in parts if p[0].get("type") == OOM_AREA]
        lines = [p for p in parts if p[0].get("type") == OOM_LINE]
        if len(areas) + len(lines) != len(parts):
            raise ValueError(f"Kombiniertes Symbol {s.get('code')} enthält ein kombiniertes Symbol")

        if len(areas) == 1 and len(lines) == 1:         # area with border line
            line, private = lines[0]
            border = self._line(self._free_number(number) if private else self.number[line.get("id")],
                                f"{name}, Rand" if private else line.get("name"), line)
            if private:
                self._add(border, s)
            area = self._area(number, name, areas[0][0], border=(border, line.find(_q("line_symbol"))))
            return [self._add(area, s)]

        if len(areas) == 2 and not lines:               # fill of one area, pattern of the other
            fill, pattern = sorted((p[0] for p in areas), key=lambda a: len(a.findall(f".//{_q('pattern')}[@type]")))
            if (not fill.findall(f".//{_q('pattern')}[@type]")
                    and _color(pattern.find(_q("area_symbol")).get("inner_color")) is None):
                return [self._add(self._area(number, name, fill, muster=pattern), s)]

        if len(lines) == 2 and not areas:               # line on a wider line or on a filled double line
            a, b = lines[0][0], lines[1][0]
            for main, other in ((a, b), (b, a)):
                if _has_border(main) or not _is_plain(other):
                    continue
                if _has_border(other):
                    return [self._add(self._line(number, name, main, double=other), s)]
                o = other.find(_q("line_symbol"))
                if o.get("dashed") != "true" and int(o.get("line_width")) > int(main.find(_q("line_symbol")).get("line_width")):
                    return [self._add(self._line(number, name, main, framing=other), s)]

        out: list[Symbol | str] = []                    # otherwise: one OCAD symbol for each part
        for part, private in parts:
            if not private:
                out.append(part.get("id"))
                continue
            make = self._area if part.get("type") == OOM_AREA else self._line
            taken = any(isinstance(t, Symbol) for t in out)
            out.append(self._add(make(self._free_number(number) if taken else number,
                                      f"{name}, Teil {len(out) + 1}" if taken else name, part), s))
        return out

    # --- icons

    def _icon(self, drawing: list[tuple[Element, float, float]], window: float) -> bytes:
        """22 × 22 pixels showing window × window (1/1000 mm) around the origin; one byte per pixel in
        a 5 × 5 × 5 colour cube, lowest row first."""
        n = ICON * 3
        axis = (np.arange(n) + 0.5) / n * window - window / 2
        x, y = np.meshgrid(axis, axis)
        image = np.ones((n, n, 3))
        for e, dx, dy in sorted(drawing, key=lambda d: -d[0].farbe):        # colour 0 is on top
            points = [(px + dx, py + dy) for px, py in _flatten(e.coords)]
            image[_mask(e, points, x, y, window / ICON)] = self.rgb[e.farbe]
        image = image.reshape(ICON, 3, ICON, 3, 3).mean(axis=(1, 3))
        level = np.minimum((image * 255 + 32) // 64, 4).astype(np.uint8)
        return (level[..., 0] * 25 + level[..., 1] * 5 + level[..., 2])[::-1].tobytes()


def _mask(e: Element, points, x, y, pixel) -> np.ndarray:
    if e.art == 2:                                      # even-odd rule
        inside = np.zeros(x.shape, bool)
        for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
            if y1 != y2:
                inside ^= ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1)
        return inside
    if e.art == 1:                                      # at least one pixel wide, flat ends
        half, mask = max(e.breite, pixel) / 2, np.zeros(x.shape, bool)
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            length = math.hypot(x2 - x1, y2 - y1) or 1
            ux, uy = (x2 - x1) / length, (y2 - y1) / length
            along, across = (x - x1) * ux + (y - y1) * uy, (x - x1) * uy - (y - y1) * ux
            mask |= (along >= 0) & (along <= length) & (np.abs(across) <= half)
        return mask
    distance = np.hypot(x - points[0][0], y - points[0][1])
    if e.art == 4:
        return distance <= max(e.durchmesser, pixel) / 2
    return np.abs(distance - e.durchmesser / 2) <= max(e.breite, pixel) / 2


def _has_border(symbol) -> bool:
    return symbol.find(f"{_q('line_symbol')}/{_q('borders')}") is not None


def _is_plain(symbol) -> bool:
    """No pointed ends and no point symbols: can be the framing or double line of an OCAD line."""
    line = symbol.find(_q("line_symbol"))
    return line.get("cap_style") != POINTED and all(
        not _elements(line.find(f"{_q(k)}/{_q('symbol')}/{_q('point_symbol')}"))
        for k in ("mid_symbol", "dash_symbol", "start_symbol", "end_symbol"))


def _structure(patterns: list, number: int) -> tuple[list[Element], int, int, int, int, int]:
    """Point patterns of an OOM area -> (elements, mode, width, height, angle, clipping) in OCAD.
    Mode 1: rows below each other; 2: every second row shifted by half the distance."""
    if not patterns:
        return [], 0, 0, 0, 0, 0
    first = patterns[0]
    if any(p.get(k) != first.get(k) for p in patterns for k in ("angle", "line_spacing", "point_distance", "rotatable")):
        raise ValueError(f"Punktmuster von Symbol {number} gibt es in OCAD nicht")
    dist, spacing = int(first.get("point_distance")), int(first.get("line_spacing"))
    mode, height = 1, _size(spacing)

    def elements(p):
        return _elements(p.find(f"{_q('symbol')}/{_q('point_symbol')}"))

    def offset(p):              # along the row, across the rows
        return int(p.get("offset_along_line")), int(p.get("line_offset"))

    used = patterns
    if len(patterns) == 2:
        (a1, l1), (a2, l2) = offset(first), offset(patterns[1])
        if (abs((a2 - a1) % dist - dist / 2) <= 1 and abs((l2 - l1) % spacing - spacing / 2) <= 1
                and [e.bytes() for e in elements(first)] == [e.bytes() for e in elements(patterns[1])]):
            mode, height, used = 2, _size(spacing / 2), patterns[:1]
    # The angle turns the grid of the pattern, but not its elements: turn the offsets as well
    out, a = [], float(first.get("angle"))
    for p in used:
        along, across = offset(p)
        dx, dy = (round(along * math.cos(a) + across * math.sin(a)), round(across * math.cos(a) - along * math.sin(a)))
        out += [e.verschoben(dx, dy) for e in elements(p)]
    return out, mode, _size(dist), height, _angle(a), int(first.get("no_clipping", 0))


# --- file ----------------------------------------------------------------------------------------

class _File:
    """Header, then all entities, then the three chains of index blocks (256 entries each)."""

    def __init__(self):
        self.data = bytearray(60)
        self.strings: list[bytes] = []
        self.symbols: list[bytes] = []
        self.objects: list[bytes] = []

    def _append(self, blob: bytes) -> int:
        self.data += bytes(-len(self.data) % 8)
        position = len(self.data)
        self.data += blob
        return position

    def add_string(self, art: int, text: str) -> None:
        blob = text.encode("utf-8") + b"\0"
        self.strings.append(struct.pack("<4i", self._append(blob), len(blob), art, 0))

    def add_symbol(self, s: Symbol) -> None:
        position = self._append(b"")
        self.data += s.bytes(position)
        self.symbols.append(struct.pack("<i", position))

    def add_object(self, s: Symbol, coords: list[Punkt], angle: int, k: float) -> None:
        poly, points = _poly(coords, s.dash_flag, k)
        blob = (struct.pack("<iBBhihhiidIdIHHHBB", s.nummer, s.art, 0, angle, 0, 0, 0, 0, 0, 0.0, 0, 0.0,
                            len(points), 0, 0, 0, 0, 0) + poly)
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        # Box and colour as OCAD sets them when it repairs a map: areas with a border line count
        # without the border, every other symbol of several colours has colour -1
        rand = s.art == AREA and struct.unpack_from("<i", s.daten)[0] != 0
        extent = 0 if rand else s.extent
        box = (min(xs) - extent, min(ys) - extent, max(xs) + extent, max(ys) + extent)
        color = 0 if not s.farben else s.farben[0] if rand or len(set(s.farben)) == 1 else -1
        self.objects.append(struct.pack("<7i4B3hBB", *(v * 256 for v in box), self._append(blob), len(blob),
                                        s.nummer, s.art, 0, 1, 0, color, 0, 0, 0, 0))

    def _chain(self, entries: list[bytes], size: int) -> int:
        blocks = [entries[i:i + 256] for i in range(0, len(entries), 256)] or [[]]
        self.data += bytes(-len(self.data) % 8)
        first, length = len(self.data), 4 + 256 * size
        for i, block in enumerate(blocks):
            after = first + (i + 1) * length if i + 1 < len(blocks) else 0
            self.data += struct.pack("<i", after) + b"".join(block).ljust(256 * size, b"\0")
        return first

    def bytes(self) -> bytes:
        symbols, objects, strings = (self._chain(self.symbols, 4), self._chain(self.objects, 40),
                                     self._chain(self.strings, 16))
        self.data[:60] = struct.pack("<HBBHBB13i", 0x0CAD, 0, 0, 12, 0, 1, symbols, objects, 0, 0, 0, 0,
                                     strings, 0, 0, 0, 0, 0, 0)
        return bytes(self.data)


def _color_string(c) -> str:
    cmyk = "".join(f"\t{k}{100 * float(c.get(k)):.1f}" for k in "cmyk")
    return f"{_ascii(c.get('name'))}\tn{c.get('priority')}{cmyk}\to0\tt{100 * float(c.get('opacity', 1)):.0f}"


def _georef_string(g) -> str:
    """Coordinates of paper point (0, 0), angle of grid north, coordinate system."""
    return (f"\tm{g.scale}\tg{500_000 / g.scale:.4f}\tr1\tx{g.ref_easting:.2f}\ty{g.ref_northing:.2f}"
            f"\ta{g.grivation:.8f}\td500.000000\ti{OCAD_GRID[g.epsg]}\tb0.00\tc0.00")


def _template_string(path: Path, folder: Path, visible: bool, g) -> str:
    """Background map with explicit position: OCAD does not have to read the world file.
    OCAD finds an image below the folder of the map only by field c (tested in OCAD 2020):
    relative folder with a backslash at the end; a folder in the name itself is not found."""
    subfolder = "".join(f"{part}\\" for part in path.parent.relative_to(folder).parts)
    where = f"\tc{subfolder}" if subfolder else ""
    a, d, b, e, c, f = (float(v) for v in path.with_suffix(".jgw").read_text().split())
    with rasterio.open(path) as image:
        width, height = image.width, image.height
    if b or d:
        raise ValueError(f"{path.name}: gedrehte Bilder werden nicht unterstützt")
    east, north = c + a * (width - 1) / 2 - g.ref_easting, f + e * (height - 1) / 2 - g.ref_northing
    w, mm = math.radians(g.grivation), 1000 / g.scale
    x = (east * math.cos(w) - north * math.sin(w)) * mm
    y = (east * math.sin(w) + north * math.cos(w)) * mm
    return (f"{path.name}\ts{visible:d}\tr1{where}\tu{a * mm:.10f}\tv{-e * mm:.10f}\tx{x:.6f}\ty{y:.6f}"
            f"\ta{g.grivation:.8f}\tb{g.grivation:.8f}\td0")


def save_ocd(doc: OmapDocument, path: Path) -> None:
    """Write the map as OCAD 12 file. The images must lie in the folder of the map or below it."""
    g = doc.georef
    # OCAD's scale refers to the grid, OOM's to the ground: tiny correction of all positions,
    # so that the coordinates are exact
    k = g.grid_scale_factor
    file = _File()
    file.add_string(1039, _georef_string(g))
    file.add_string(1030, "\tx0.000000\ty0.000000\tz1.000000\tv0\tm100\tt100\tb50\tc50\th0\td0")
    notes = doc.root.findtext(_q("notes"))
    if notes:
        file.add_string(1061, notes.replace("\r", "").replace("\t", " ").replace("\n", "\r\n"))
    for c in sorted(doc.root.find(_q("colors")).findall(_q("color")), key=lambda c: int(c.get("priority"))):
        file.add_string(9, _color_string(c))
    images = doc.templates.findall(_q("template"))
    for t, visible in reversed(list(zip(images, doc.template_visible))):        # topmost first
        file.add_string(8, _template_string(Path(t.get("path")), path.parent.resolve(), visible, g))

    symbol_set = _SymbolSet(doc)
    for s in sorted(symbol_set.symbols, key=lambda s: s.nummer):
        file.add_symbol(s)

    for obj in doc.objects:
        coords = _parse(obj.find(_q("coords")).text)
        pattern = obj.find(_q("pattern"))
        angle = _angle(float(obj.get("rotation") or (pattern.get("rotation") if pattern is not None else 0)))
        for s in symbol_set.symbole(obj.get("symbol")):
            for part in _parts(coords) if s.art == LINE else [coords]:
                file.add_object(s, part, angle if s.flags & ROTATABLE else 0, k)

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(file.bytes())
