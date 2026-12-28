"""BEV orthophoto (DOP, 20 cm, CC BY 4.0): replacement when the tile server for the Vienna and
basemap.at orthophotos is down (quellen/orthofoto.py; decision of the user, 2026-12-28).

Austria is covered by 32 cloud-optimised GeoTIFFs ("Operate", one flight each), read by range
requests like the terrain model. orthofoto_bev.json.gz holds their outlines and addresses
(scripts/make_orthofoto_index.py). See documentation/datenquellen.md.
"""

from __future__ import annotations

import gzip
import json
import math
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
import pyproj
import rasterio
import rasterio.errors
import shapely
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject, transform_bounds
from rasterio.windows import Window

from .netz import USER_AGENT, QuelleNichtErreichbar

KEY = "bev_orthofoto"
INDEX = Path(__file__).with_name("orthofoto_bev.json.gz")
AUFLOESUNG_M = 0.2
BLOCK_PX = 2048             # the image is built in blocks: little memory also for A3 at 1:20 000
WORKERS = 4
RAND_PX = 4                 # source pixels around a block, room for the resampling


@lru_cache(maxsize=1)
def _index() -> tuple[int, list[dict]]:
    d = json.loads(gzip.decompress(INDEX.read_bytes()))
    for o in d["operate"]:
        o["umriss"] = shapely.from_wkt(o["umriss"])
    return d["epsg"], sorted(d["operate"], key=lambda o: o["operat"], reverse=True)


def operate(epsg: int, bounds: tuple[float, float, float, float]) -> list[dict]:
    """Flights that touch bounds (map CRS), newest first."""
    index_epsg, alle = _index()
    b = pyproj.Transformer.from_crs(epsg, index_epsg, always_xy=True).transform_bounds(*bounds, densify_pts=21)
    return [o for o in alle if o["umriss"].intersects(shapely.box(*b))]


def _block(epsg: int, bounds: tuple[float, float, float, float], breite: int, hoehe: int,
           res: float) -> tuple[np.ndarray, np.ndarray]:
    """RGB and coverage (bool) of one block; older flights fill what newer ones leave open."""
    bild = np.full((3, hoehe, breite), 255, np.uint8)
    belegt = np.zeros((hoehe, breite), bool)
    ziel_transform = from_origin(bounds[0], bounds[3], res, res)
    # coarsest overview that is still (nearly) as fine as wanted, then averaging
    faktor = 2 ** max(0, math.floor(math.log2(res * 1.1 / AUFLOESUNG_M)))
    methode = Resampling.average if res > AUFLOESUNG_M * faktor * 1.1 else Resampling.bilinear
    for o in operate(epsg, bounds):
        with rasterio.open("/vsicurl/" + o["url"]) as ds:
            x0, y0, x1, y1 = transform_bounds(f"EPSG:{epsg}", ds.crs, *bounds, densify_pts=21)
            t = ds.transform                        # north up
            links, rechts = (x0 - t.c) / t.a, (x1 - t.c) / t.a
            oben, unten = (y1 - t.f) / t.e, (y0 - t.f) / t.e
            # window on the pixel grid of the overview, clipped to the file
            s0 = max(0, math.floor(links / faktor) - RAND_PX)
            z0 = max(0, math.floor(oben / faktor) - RAND_PX)
            s1 = min(ds.width // faktor, math.ceil(rechts / faktor) + RAND_PX)
            z1 = min(ds.height // faktor, math.ceil(unten / faktor) + RAND_PX)
            if s1 <= s0 or z1 <= z0:
                continue
            fenster = Window(s0 * faktor, z0 * faktor, (s1 - s0) * faktor, (z1 - z0) * faktor)
            form = (z1 - z0, s1 - s0)
            maske = ds.read_masks(1, window=fenster, out_shape=form)
            if not maske.any():
                continue
            rgb = ds.read((1, 2, 3), window=fenster, out_shape=(3, *form))
            quelle = {"src_transform": from_origin(t.c + s0 * faktor * t.a, t.f + z0 * faktor * t.e,
                                                   faktor * t.a, -faktor * t.e), "src_crs": ds.crs,
                      "dst_transform": ziel_transform, "dst_crs": f"EPSG:{epsg}"}
        neu, gedeckt = np.zeros_like(bild), np.zeros_like(belegt, np.uint8)
        reproject(rgb, neu, resampling=methode, **quelle)
        reproject((maske > 0).astype(np.uint8), gedeckt, resampling=Resampling.nearest, **quelle)
        dazu = (gedeckt > 0) & ~belegt
        bild[:, dazu] = neu[:, dazu]
        belegt |= dazu
        if belegt.all():
            break
    return bild, belegt


def bev_orthofoto(epsg: int, bounds: tuple[float, float, float, float], resolution: float | None
                  ) -> tuple[np.ndarray, rasterio.Affine, float] | None:
    """RGB image (3, H, W), geotransform and m per pixel, never finer than the data (20 cm).
    None if no flight covers any of the area; parts outside Austria stay white."""
    res = max(resolution or AUFLOESUNG_M, AUFLOESUNG_M)
    gefunden = operate(epsg, bounds)
    if not gefunden:
        return None
    print(f"  Orthofoto BEV: {', '.join(o['name'] + ' ' + str(o['jahr']) for o in gefunden)}")
    xmin, ymin, xmax, ymax = bounds
    breite, hoehe = math.ceil((xmax - xmin) / res), math.ceil((ymax - ymin) / res)
    bild = np.full((3, hoehe, breite), 255, np.uint8)

    def fuellen(ecke: tuple[int, int]) -> bool:
        z, s = ecke
        h, b = min(BLOCK_PX, hoehe - z), min(BLOCK_PX, breite - s)
        x, y = xmin + s * res, ymax - z * res
        # rasterio.Env is per thread
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
                          GDAL_HTTP_USERAGENT=USER_AGENT, GDAL_HTTP_CONNECTTIMEOUT="10",
                          GDAL_HTTP_TIMEOUT="60", GDAL_HTTP_MAX_RETRY="3", GDAL_HTTP_RETRY_DELAY="2"):
            teil, belegt = _block(epsg, (x, y - h * res, x + b * res, y), b, h, res)
        bild[:, z:z + h, s:s + b] = teil
        return bool(belegt.any())

    ecken = [(z, s) for z in range(0, hoehe, BLOCK_PX) for s in range(0, breite, BLOCK_PX)]
    try:
        with ThreadPoolExecutor(WORKERS) as pool:
            belegt = list(pool.map(fuellen, ecken))
    except rasterio.errors.RasterioError as err:            # server down (CURL error)
        raise QuelleNichtErreichbar("orthofoto") from err
    return (bild, from_origin(xmin, ymax, res, res), res) if any(belegt) else None
