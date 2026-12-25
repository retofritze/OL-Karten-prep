"""Open data of the City of Vienna (WFS): ready-made 1 m contour lines, and the city
boundary (kept as a file).

See documentation/datenquellen.md.
"""

from __future__ import annotations

import functools
import gzip
import json
import time
from pathlib import Path

import requests
from shapely.geometry import box, shape

from .netz import USER_AGENT

WFS = "https://data.wien.gv.at/daten/geo"
VERSUCHE = 3            # the server answers some requests with HTTP 500 and the next one correctly
PAUSE_S = 1.0
# LANDESGRENZEOGD in EPSG:31256, saved 2026-12-25: the server often fails, and without the boundary
# a map silently lost the FMZK. The boundary practically never changes.
GRENZE = Path(__file__).with_name("stadtgrenze_wien.json.gz")


def _wfs(type_name: str, bbox: tuple[float, float, float, float] | None = None) -> dict:
    params = {"service": "WFS", "version": "1.1.0", "request": "GetFeature",
              "typeName": type_name, "srsName": "EPSG:31256", "outputFormat": "json"}
    if bbox:
        params["bbox"] = ",".join(f"{v:.1f}" for v in bbox) + ",EPSG:31256"
    for versuch in range(1, VERSUCHE + 1):
        r = requests.get(WFS, params=params, headers={"User-Agent": USER_AGENT}, timeout=120)
        if r.status_code < 500 or versuch == VERSUCHE:
            break
        time.sleep(PAUSE_S)
    r.raise_for_status()
    data = r.json()
    total = data.get("totalFeatures")
    if isinstance(total, int) and total != len(data["features"]):
        raise RuntimeError(f"WFS lieferte nur {len(data['features'])} von {total} Objekten")
    return data


@functools.lru_cache(maxsize=1)                 # asked several times per map
def _stadtgrenze():
    return shape(json.loads(gzip.decompress(GRENZE.read_bytes())))


def inside_vienna(bounds: tuple[float, float, float, float]) -> bool:
    """True if the area (EPSG:31256) lies completely inside the city boundary."""
    return _stadtgrenze().contains(box(*bounds))


def contour_lines(bounds: tuple[float, float, float, float]) -> list[tuple[int, object]]:
    """(height above Wiener Null in whole metres, shapely line) for each contour piece in the
    area (EPSG:31256). Lines are cut at the city's 2.5 km tiles."""
    data = _wfs("ogdwien:HOEHENLINIEOGD", bounds)
    return [(f["properties"]["HOEHE_WIEN"], shape(f["geometry"])) for f in data["features"]]
