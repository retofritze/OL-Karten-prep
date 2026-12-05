"""Write sample maps with the symbols changed by scripts/symbolsaetze_rev6.py, to check them in OOM.

    .\\.venv\\Scripts\\python.exe scripts\\symbolmuster.py

Output: output/symbolmuster/<symbol set>_<scale>_muster.omap. One row per symbol: label (code and
name) on the left, the symbol on the right.
"""

from __future__ import annotations

import sys
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from olprep.ausgabe.omap import OmapDocument, _q  # noqa: E402
from olprep.ressourcen import symbol_set_file  # noqa: E402

MUSTER = {
    ("ISOM 2017-2", 15000): ["104", "105.1", "105.2", "203.1", "203.1.1", "203.2", "214", "301.4", "307.2",
                             "308.1", "415", "513.1", "513.2", "521.2", "601.3", "709", "715"],
    ("ISOM 2017-2", 10000): ["104", "105.2", "203.2", "513.2", "715"],
    ("ISSprOM 2019", 4000): ["105.1", "105.2", "113", "210", "214", "404", "415", "505.1", "509.2", "513.2",
                             "521", "533", "709", "709.1", "710.1", "715"],
}
MM = 1000          # map units are µm
ZEILE = 9 * MM     # row height
X0 = 110 * MM      # start of the symbol column (labels are large)
LINKS = -70 * MM   # the block is centred on the map origin, where OOM opens the view


def text(doc: OmapDocument, code: str, xy: tuple[int, int], inhalt: str) -> None:
    obj = etree.SubElement(doc.objects, _q("object"), type="4", symbol=doc.symbol_ids[code],
                           h_align="0", v_align="2")
    etree.SubElement(obj, _q("coords"), count="1").text = f"{xy[0]} {xy[1]};"
    etree.SubElement(obj, _q("text")).text = inhalt
    doc.objects.set("count", str(len(doc.objects)))


def muster(name: str, scale: int, codes: list[str]) -> Path:
    doc = OmapDocument(symbol_set_file(name, scale))
    for s in doc.root.iter(_q("symbol")):
        if s.get("code") in codes:
            s.attrib.pop("is_hidden", None)     # course symbols are hidden in the ISOM set
    beschriftung = "704" if "704" in doc.symbol_ids else "102.1"
    for i, code in enumerate(codes):
        y = (i - len(codes) // 2) * ZEILE
        text(doc, beschriftung, (LINKS, y), f"{code} {doc.symbol_names[code]}"[:38])
        art = doc.symbol_types[code]
        if art == 1:
            doc.add_point(code, (LINKS + X0 + 10 * MM, y))
        elif art == 2:
            x = LINKS + X0
            doc.add_line(code, [(x, y), (x + 15 * MM, y), (x + 25 * MM, y - 3 * MM)])
        else:
            x = LINKS + X0
            doc.add_area(code, [(x, y - 3 * MM), (x + 25 * MM, y - 3 * MM), (x + 25 * MM, y + 3 * MM),
                                (x, y + 3 * MM)])
    ziel = ROOT / "output" / "symbolmuster" / f"{name}_{scale}_muster.omap"
    doc.save(ziel)
    return ziel


def main() -> int:
    for (name, scale), codes in MUSTER.items():
        print(muster(name, scale, codes).relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
