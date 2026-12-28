"""Build src/olprep/quellen/orthofoto_bev.json.gz: outlines and file addresses of the BEV
orthophoto operats (replacement source, quellen/orthofoto_bev.py).

Needed only when the BEV publishes a new "Stichtag" (about once a year). Older files stay online,
so an old index keeps working; it just shows older flights. Set UMRISSE to the newest ZIP.

    .\\.venv\\Scripts\\python.exe scripts\\make_orthofoto_index.py
"""

import gzip
import io
import json
import re
import struct
import zipfile
from pathlib import Path

import requests
from shapely import to_wkt
from shapely.geometry import Polygon
from shapely.ops import unary_union

UMRISSE = ("https://data.bev.gv.at/download/DOP/20260415/"
           "Aktualitaet_Orthophoto_Operate_Farbe_und_Infrarot_2022-2025.zip")
KATALOG = "https://data.bev.gv.at/geonetwork/srv/api/search/records/_search"
ZIEL = Path(__file__).resolve().parents[1] / "src/olprep/quellen/orthofoto_bev.json.gz"
KOPF = {"User-Agent": "OL-Karten-prep/0.1 (+https://github.com/retofritze/OL-Karten-prep)",
        "Accept": "application/json"}


def polygone(shp: bytes) -> list:
    """Areas of a shapefile. Holes are not needed (operats overlap or touch each other)."""
    out, p = [], 100
    while p < len(shp):
        n = struct.unpack(">i", shp[p + 4:p + 8])[0] * 2
        r = shp[p + 8:p + 8 + n]
        p += 8 + n
        k, m = struct.unpack("<ii", r[36:44])
        teile = [*struct.unpack(f"<{k}i", r[44:44 + 4 * k]), m]
        xy = list(struct.iter_unpack("<dd", r[44 + 4 * k:44 + 4 * k + 16 * m]))
        out.append(unary_union([Polygon(xy[a:b]).buffer(0) for a, b in zip(teile, teile[1:]) if b - a > 3]))
    return out


def tabelle(dbf: bytes) -> list[dict]:
    kopf, laenge = struct.unpack("<HH", dbf[8:12])
    felder, p = [], 32
    while dbf[p] != 13:
        felder.append((dbf[p:p + 11].split(b"\0")[0].decode(), dbf[p + 16]))
        p += 32
    out = []
    for i in range(struct.unpack("<I", dbf[4:8])[0]):
        q, zeile = kopf + i * laenge + 1, {}
        for name, n in felder:
            zeile[name] = dbf[q:q + n].decode("utf-8").strip()
            q += n
        out.append(zeile)
    return out


def main() -> None:
    r = requests.get(UMRISSE, headers=KOPF, timeout=60)
    r.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        datei = {n.rsplit(".", 1)[1].lower(): n for n in z.namelist()}
        flaechen, zeilen = polygone(z.read(datei["shp"])), tabelle(z.read(datei["dbf"]))
    r = requests.post(KATALOG, headers=KOPF, timeout=60, json={
        "size": 500, "query": {"query_string": {"query": "Orthophoto AND Operat"}},
        "_source": ["link.urlObject.default"]})
    r.raise_for_status()
    urls = {}
    for u in sorted(set(re.findall(r"https://data\.bev\.gv\.at/download/DOP/\d{8}/\d{7}_Mosaik_RGB\.tif", r.text))):
        urls[u.rsplit("/", 1)[1][:7]] = u               # sorted: the newest address wins
    operate = []
    for geom, z in zip(flaechen, zeilen, strict=True):
        nr = z["ARCHIVNR"]
        kopf = requests.get(urls[nr], headers={**KOPF, "Range": "bytes=0-15"}, timeout=60)
        if kopf.status_code != 206 or kopf.content[:2] not in (b"II", b"MM"):
            raise SystemExit(f"{urls[nr]}: HTTP {kopf.status_code}")
        operate.append({"operat": nr, "name": z["Operat"].replace("_", " "), "jahr": int(z["Flugjahr"]),
                        "url": urls[nr], "umriss": to_wkt(geom.simplify(5), rounding_precision=0)})
    ZIEL.write_bytes(gzip.compress(json.dumps(
        {"epsg": 31287, "quelle": UMRISSE, "operate": operate}, ensure_ascii=False).encode("utf-8"), mtime=0))
    print(f"{len(operate)} Operate -> {ZIEL.name}, {ZIEL.stat().st_size / 1000:.0f} kB")


if __name__ == "__main__":
    main()
