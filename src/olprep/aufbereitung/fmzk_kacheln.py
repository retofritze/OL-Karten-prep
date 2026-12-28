"""Build the FMZK tiles (quellen/wien_fmzk.py) from the city's GeoPackage download.

Only when the file on the server changed (Last-Modified and size compared with the manifest):
download the ZIP (about 640 MB), unpack the GeoPackage (1.6 GB), read it in 1 km tiles
(curves already linearised) and upload one file per tile; the manifest last.
A new yearly file (new URL) has to be entered in quellen/wien_fmzk.URL by hand.
"""

from __future__ import annotations

import base64
import gzip
import json
import re
import shutil
import sqlite3
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import requests
import shapely

from ..quellen import wien_fmzk
from ..quellen.datenablage import Ablage
from ..quellen.netz import USER_AGENT
from .osm_kacheln import herunterladen
from .versionen import neuer_ordner, umschalten


def aktuell_auf_server() -> dict:
    kopf = requests.head(wien_fmzk.URL, headers={"User-Agent": USER_AGENT}, timeout=60, allow_redirects=True)
    kopf.raise_for_status()
    return {"url": wien_fmzk.URL, "last_modified": kopf.headers.get("last-modified"),
            "groesse": int(kopf.headers.get("content-length", 0))}


def aktualisieren(ablage: Ablage, arbeit: Path, melde=print, erzwingen: bool = False) -> dict | None:
    """Returns the new manifest, or None if the tiles are up to date."""
    quelle = aktuell_auf_server()
    alt = ablage.lesen("fmzk/aktuell.json")
    if alt and not erzwingen and json.loads(alt).get("quelle") == quelle:
        melde("  Flächen-Mehrzweckkarte unverändert, Kacheln bleiben")
        return None
    if arbeit.exists():
        shutil.rmtree(arbeit)
    t = time.time()
    zip_datei = herunterladen(wien_fmzk.URL, arbeit / "fmzk.zip")
    with zipfile.ZipFile(zip_datei) as z:
        (gpkg_name,) = [n for n in z.namelist() if n.endswith(".gpkg")]
        z.extract(gpkg_name, arbeit)
    zip_datei.unlink()
    melde(f"  Flächen-Mehrzweckkarte geladen und entpackt ({time.time() - t:.0f} s)")
    m = re.search(r"_(\d{8})_", wien_fmzk.URL)
    stand = f"{m.group(1)[:4]}-{m.group(1)[4:6]}-{m.group(1)[6:]}" if m else date.today().isoformat()
    manifest = bauen(arbeit / gpkg_name, ablage, stand, quelle, melde)
    shutil.rmtree(arbeit)
    return manifest


def bauen(gpkg: Path, ablage: Ablage, stand: str, quelle: dict, melde=print) -> dict:
    con = sqlite3.connect(f"file:{gpkg.as_posix()}?mode=ro", uri=True)
    xmin, ymin, xmax, ymax = con.execute(
        "select min_x, min_y, max_x, max_y from gpkg_contents where data_type = 'features'").fetchone()
    con.close()
    ordner = neuer_ordner(ablage, "fmzk", stand)
    t = time.time()

    def kachel(k):
        ix, iy = k
        b = (ix * wien_fmzk.KACHEL_M, iy * wien_fmzk.KACHEL_M,
             (ix + 1) * wien_fmzk.KACHEL_M, (iy + 1) * wien_fmzk.KACHEL_M)
        fl = wien_fmzk.flaechen(b, gpkg)
        if not fl:
            return None
        daten = [[f.id, f.klasse, f.sub, base64.b64encode(shapely.to_wkb(f.geom)).decode("ascii")] for f in fl]
        ablage.schreiben(f"{ordner}/k/{ix}_{iy}.json.gz",
                         gzip.compress(json.dumps(daten, separators=(",", ":")).encode("ascii"), compresslevel=6))
        return f"{ix}_{iy}", len(fl)

    alle = wien_fmzk.kacheln((xmin, ymin, xmax, ymax))
    with ThreadPoolExecutor(max_workers=4) as pool:
        ergebnisse = [e for e in pool.map(kachel, alle) if e]
    manifest = {"stand": stand, "ordner": ordner, "kacheln": sorted(n for n, _ in ergebnisse),
                "kachel_m": wien_fmzk.KACHEL_M, "quelle": quelle, "flaechen_in_kacheln": sum(n for _, n in ergebnisse),
                "erstellt": date.today().isoformat()}
    manifest = umschalten(ablage, "fmzk", manifest, melde)
    melde(f"  Flächen-Mehrzweckkarte: {len(ergebnisse)} Kacheln nach {ordner} ({time.time() - t:.0f} s)")
    return manifest
