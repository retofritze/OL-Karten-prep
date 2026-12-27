"""Writing OCAD 12 files: read back with a small reader and compared with the .omap document."""

import math
import struct
from datetime import date
from pathlib import Path

import numpy as np
import pytest
import rasterio

from olprep.auftrag import Auftrag, Eingabefehler
from olprep.ausgabe.bilder import save_jpg
from olprep.ausgabe.ocd import _symbol_numbers, _SymbolSet, save_ocd
from olprep.ausgabe.omap import OmapDocument
from olprep.ressourcen import SYMBOL_SETS, symbol_set_file
from olprep.verarbeitung.georef import Georeferencing

from conftest import needs_oom

HEAD = {1: 800, 2: 872, 3: 832, 4: 1036}        # record size without elements, by symbol type


def chain(data, position, fmt):
    size = struct.calcsize(fmt)
    while position:
        after = struct.unpack_from("<i", data, position)[0]
        for i in range(256):
            entry = struct.unpack_from(fmt, data, position + 4 + i * size)
            if any(entry):
                yield entry
        position = after


def read(path):
    """(strings [(type, text)], symbols {number: record}, objects [dict])"""
    data = path.read_bytes()
    mark, _, _, version = struct.unpack_from("<HBBH", data)
    assert (mark, version) == (0x0CAD, 12)
    first_symbol, first_object = struct.unpack_from("<2i", data, 8)
    first_string = struct.unpack_from("<i", data, 32)[0]
    strings = [(art, data[p:p + n].rstrip(b"\0").decode("utf-8"))
               for p, n, art, _ in chain(data, first_string, "<4i")]
    symbols = {}
    for (p,) in chain(data, first_symbol, "<i"):
        size, number = struct.unpack_from("<2i", data, p)
        assert number not in symbols
        symbols[number] = data[p:p + size]
    objects = []
    for e in chain(data, first_object, "<7i4B3hBB"):
        box, p, n, number = e[:4], e[4], e[5], e[6]
        o_number, art = struct.unpack_from("<iB", data, p)
        count = struct.unpack_from("<I", data, p + 44)[0]
        assert (o_number, art) == (number, e[7]) and n == 56 + 8 * count
        v = struct.unpack_from(f"<{2 * count}i", data, p + 56)
        coords = [(x >> 8, y >> 8, x & 255, y & 255) for x, y in zip(v[::2], v[1::2])]
        objects.append({"symbol": number, "art": art, "coords": coords, "box": tuple(b >> 8 for b in box)})
    return strings, symbols, objects


def make_doc(name="ISSprOM 2019", scale=4000):
    g = Georeferencing.create(31256, scale, 6601, 340984, on=date(2026, 11, 1))
    doc = OmapDocument(symbol_set_file(name, scale))
    doc.set_georeferencing(g)
    return doc, g


def test_symbol_numbers_follow_ocad():
    codes = ["501", "501.1", "501.2", "501.10", "501.11", "603.0", "203.1", "203.1.1"]
    assert list(_symbol_numbers(codes).values()) == [501000, 501100, 501200, 501010, 501011, 603000, 203100, 203101]


@needs_oom
@pytest.mark.parametrize("name, scale", [(n, s) for n, scales in SYMBOL_SETS.items() for s in scales])
def test_every_symbol_is_translated(name, scale):
    symbol_set = _SymbolSet(OmapDocument(symbol_set_file(name, scale)))
    numbers = [s.nummer for s in symbol_set.symbols]
    assert len(set(numbers)) == len(numbers)
    for s in symbol_set.symbols:
        record = s.bytes()
        size = struct.unpack_from("<i", record)[0]
        assert size == len(record) >= HEAD[s.art] and (size - HEAD[s.art]) % 8 == 0
        data_size = {1: (796, "<H"), 2: (860, "<5H"), 3: (830, "<H")}.get(s.art)
        if data_size:
            assert sum(struct.unpack_from(data_size[1], record, data_size[0])) * 8 == size - HEAD[s.art]
        if s.art == 3:
            border, on = struct.unpack_from("<i", record, 796)[0], record[815]
            assert (border in numbers) == bool(on)
        assert all(c in symbol_set.rgb for c in s.farben)
    # every OOM symbol can be drawn
    assert all(symbol_set.symbole(s.get("id")) for s in symbol_set.elements)


@needs_oom
def test_objects(tmp_path):
    doc, g = make_doc()
    doc.add_point("418", (1000, 2000))
    doc.add_line("101", [(0, 0), (1000, 0), (1000, 1000)])
    doc.add_rings("521", [[(0, 0), (5000, 0), (5000, 5000), (0, 5000)],
                          [(1000, 1000), (2000, 1000), (2000, 2000)]])
    doc.add_rings("101", [[(0, 0), (1000, 0)], [(3000, 0), (4000, 0)]], closed=False)
    save_ocd(doc, tmp_path / "k.ocd")
    _, symbols, objects = read(tmp_path / "k.ocd")
    assert [(o["symbol"], o["art"]) for o in objects] == [(418000, 1), (101000, 2), (521000, 3), (101000, 2), (101000, 2)]
    assert objects[0]["coords"] == [(100, -200, 0, 0)]                          # 1/100 mm, y up
    building = objects[2]["coords"]
    assert len(building) == 9                                                   # closed rings
    assert [i for i, c in enumerate(building) if c[3] & 2] == [5]               # start of the hole
    for o in objects:                                       # OCAD calls objects outside their box damaged
        extent = struct.unpack_from("<i", symbols[o["symbol"]], 16)[0]
        if o["symbol"] == 521000:                           # like OCAD: areas with a border line without extent
            extent = 0
        xs, ys = [c[0] for c in o["coords"]], [c[1] for c in o["coords"]]
        assert o["box"] == (min(xs) - extent, min(ys) - extent, max(xs) + extent, max(ys) + extent)
    border = struct.unpack_from("<i", symbols[521000], 796)[0]                  # building outline
    assert border == 521400 and border in symbols


@needs_oom
def test_more_than_one_index_block(tmp_path):
    doc, _ = make_doc()
    for i in range(600):
        doc.add_point("418", (i * 100, 0))
    save_ocd(doc, tmp_path / "k.ocd")
    assert [o["coords"][0][0] for o in read(tmp_path / "k.ocd")[2]] == [i * 10 for i in range(600)]


def fields(text):
    first, *rest = text.split("\t")
    return first, {r[0]: r[1:] for r in rest}


@needs_oom
def test_strings_and_background_map(tmp_path, monkeypatch):
    doc, g = make_doc()
    transform = rasterio.Affine(2, 0, 6601 - 300, 0, -2, 340984 + 500)          # 800 × 400 m
    for name, visible in (("orthofoto.jpg", True), ("schummerung.jpg", False)):
        (tmp_path / "daten").mkdir(exist_ok=True)
        save_jpg(np.zeros((1, 200, 400), np.uint8), transform, 31256, tmp_path / "daten" / name)
        doc.add_georeferenced_image(tmp_path / "daten" / name, tmp_path, visible=visible)
    doc.set_notes("Höhenlinien\nzweite Zeile")
    monkeypatch.chdir(tmp_path)
    save_ocd(doc, Path("k.ocd"))                                                # relative like --out output
    strings = read(tmp_path / "k.ocd")[0]

    georef = fields(next(t for a, t in strings if a == 1039))[1]
    assert (georef["m"], georef["x"], georef["y"], georef["i"]) == ("4000", "6601.00", "340984.00", "3038")
    assert float(georef["a"]) == g.grivation
    assert next(t for a, t in strings if a == 1061) == "Höhenlinien\r\nzweite Zeile"
    colors = [fields(t) for a, t in strings if a == 9]
    assert [c[1]["n"] for c in colors] == [str(i) for i in range(len(colors))]      # order = priority

    images = [fields(t) for a, t in strings if a == 8]
    assert [(n, f["s"]) for n, f in images] == [("schummerung.jpg", "0"), ("orthofoto.jpg", "1")]
    assert all(f.pop("c") == "daten\\" for _, f in images)                      # the only way OCAD finds them
    f = {k: float(v) for k, v in images[1][1].items()}
    assert f["u"] == f["v"] == 0.5                                              # 2 m at 1:4000
    # OCAD's transformation back to the grid gives the centre of the image
    a, s = math.radians(float(georef["a"])), 4
    east = 6601 + s * (f["x"] * math.cos(a) + f["y"] * math.sin(a))
    north = 340984 + s * (-f["x"] * math.sin(a) + f["y"] * math.cos(a))
    assert (east, north) == pytest.approx((6601 + 100, 340984 + 300), abs=0.01)


@needs_oom
def test_object_position_in_grid(tmp_path):
    """OCAD has no grid scale factor; the coordinates must still be right (2 cm at 1:4000)."""
    doc, g = make_doc()
    g.grid_scale_factor = 1.0002
    doc.add_point("418", g.to_paper(6601 + 700, 340984 - 400))
    save_ocd(doc, tmp_path / "k.ocd")
    x, y = (v / 100 for v in read(tmp_path / "k.ocd")[2][0]["coords"][0][:2])
    a = math.radians(g.grivation)
    assert 4 * (x * math.cos(a) + y * math.sin(a)) == pytest.approx(700, abs=0.05)
    assert 4 * (-x * math.sin(a) + y * math.cos(a)) == pytest.approx(-400, abs=0.05)


def test_format_setting():
    a = Auftrag("stadion", (16.415, 48.203, 16.427, 48.211), 4000)
    assert a.geprueft().dateiformat == "omap"
    assert Auftrag(a.name, a.bbox, 4000, dateiformat="ocd").geprueft().dateiformat == "ocd"
    with pytest.raises(Eingabefehler, match="Dateiformat"):
        Auftrag(a.name, a.bbox, 4000, dateiformat="xml").geprueft()
