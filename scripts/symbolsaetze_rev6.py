"""Bring the shipped OOM 0.9.6 symbol sets up to IOF Revision 6 (January 2024) where the change
is a plain dimension or colour value.

    .\\.venv\\Scripts\\python.exe scripts\\symbolsaetze_rev6.py

OOM 0.9.6 predates Revision 6; OpenOrienteering has not published updated sets (checked
2026-12-05). The changes come from the IOF Revision 6 change lists (ISOM 2017-2 and ISSprOM
2019-2). New or renumbered symbols (105.1, 105.2, 203.1/.2, 533, 715, 509.2, 710.1) are not done
here. The script sets absolute target values and checks the old value first, so it can be run
again safely; it stops if a file looks different than expected.
Background: project.md, feedback from the OL community 2026-12-04.
"""

from __future__ import annotations

import sys
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
SETS = ROOT / "src" / "olprep" / "oom_symbolsaetze"
NS = "{http://openorienteering.org/apps/mapper/xml/v2}"


def um(mm: float) -> str:
    return str(round(mm * 1000))


def symbol(root, code):
    hits = [s for s in root.iter(f"{NS}symbol") if s.get("code") == code]
    assert len(hits) == 1, f"symbol {code}: {len(hits)} found"
    return hits[0]


def setze(el, attr, alt: str, neu: str, wo: str, log: list[str]) -> None:
    wert = el.get(attr)
    if wert == neu:
        return
    assert wert == alt, f"{wo}: {attr}={wert}, expected {alt} (or {neu})"
    el.set(attr, neu)
    log.append(f"{wo}: {attr} {alt} -> {neu}")


def isom(path: Path, log: list[str]) -> etree._ElementTree:
    tree = etree.parse(str(path))
    root = tree.getroot()
    # ISOM sizes are given for 1:15 000; at 1:10 000 the symbols are enlarged to 150 %
    f = 15000 / int(root.find(f"{NS}georeferencing").get("scale"))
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
    # 214 Bare rock: black 25 % -> 35 % (the colour is only used by 214 and the OOM logo)
    farbe = [c for c in root.find(f".//{NS}colors") if c.get("name", "").startswith("Black 25% (Grey)")
             or c.get("name", "").startswith("Black 35% (Grey)")]
    assert len(farbe) == 1
    setze(farbe[0], "k", "0.25", "0.35", "colour Black 25% (Grey)", log)
    setze(farbe[0], "name", "Black 25% (Grey)", "Black 35% (Grey)", "colour name", log)
    rgb = farbe[0].find(f"{NS}rgb")
    if rgb is not None and rgb.get("method") == "cmyk":
        for k in "rgb":
            setze(rgb, k, "0.75", "0.65", f"colour rgb {k}", log)
    return tree


def issprom(path: Path, log: list[str]) -> etree._ElementTree:
    tree = etree.parse(str(path))
    root = tree.getroot()
    # 113 Broken ground: dots 0.2 -> 0.3 mm; 210 Stony ground: dots 0.2 -> 0.25 mm
    for code, neu in (("113", 0.15), ("113.1", 0.15), ("113.2", 0.15), ("210", 0.125), ("210.1", 0.125)):
        s = symbol(root, code)
        dots = [p for p in s.iter(f"{NS}point_symbol") if p.get("inner_color") not in (None, "-1")]
        assert dots, code
        for i, p in enumerate(dots):
            setze(p, "inner_radius", um(0.10), um(neu), f"{code} dot {i + 1}", log)
    # 415 Distinct cultivation boundary 0.10 -> 0.15 mm
    setze(symbol(root, "415").find(f"{NS}line_symbol"), "line_width", um(0.10), um(0.15), "415", log)
    # 709 Out-of-bounds area: border lines 0.25 -> 0.40 mm
    for code in ("709.1", "709.2"):
        setze(symbol(root, code).find(f"{NS}line_symbol"), "line_width", um(0.25), um(0.40), code, log)
    return tree


def main() -> int:
    jobs = [(SETS / "10000" / "ISOM 2017-2_10000.omap", isom),
            (SETS / "15000" / "ISOM 2017-2_15000.omap", isom),
            (SETS / "4000" / "ISSprOM 2019_4000.omap", issprom)]
    for path, fn in jobs:
        log: list[str] = []
        tree = fn(path, log)
        if log:
            tree.write(str(path), xml_declaration=True, encoding="UTF-8")
        print(f"{path.relative_to(ROOT)}: {len(log)} Änderungen")
        for line in log:
            print("   ", line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
