"""BEV orthophoto as replacement (quellen/orthofoto_bev.py) with small local GeoTIFFs."""

import numpy as np
import pytest
import rasterio
import requests
import shapely
from rasterio.transform import from_origin

from olprep.quellen import orthofoto, orthofoto_bev
from olprep.quellen.netz import QuelleNichtErreichbar

B = (0, 340000, 100, 340100)         # 100 m square in EPSG:31256


def _datei(pfad, x0, breite_m, wert):
    n = breite_m * 5
    with rasterio.open(pfad, "w", driver="GTiff", width=n, height=1000, count=3, dtype="uint8", crs="EPSG:31256",
                       transform=from_origin(x0, 340150, .2, .2), tiled=True, blockxsize=256, blockysize=256) as d:
        d.write(np.full((3, 1000, n), wert, np.uint8))
        d.build_overviews([2, 4])
    return pfad


@pytest.fixture
def zwei_fluege(tmp_path, monkeypatch):
    """Older flight (100) everywhere, newer one (200) only east of x = 50."""
    alt, neu = _datei(tmp_path / "a.tif", -50, 200, 100), _datei(tmp_path / "n.tif", 50, 100, 200)
    monkeypatch.setattr(orthofoto_bev, "_index", lambda: (31256, [
        {"operat": "2025001", "name": "Neu", "jahr": 2025, "url": str(neu), "umriss": shapely.box(50, 339950, 150, 340150)},
        {"operat": "2023001", "name": "Alt", "jahr": 2023, "url": str(alt), "umriss": shapely.box(-50, 339950, 150, 340150)}]))
    echt = rasterio.open
    monkeypatch.setattr(orthofoto_bev.rasterio, "open", lambda p, *a, **k: echt(p.removeprefix("/vsicurl/"), *a, **k))
    monkeypatch.setattr(orthofoto_bev, "BLOCK_PX", 64)


@pytest.mark.parametrize("res, erwartet", [(None, .2), (.1, .2), (.25, .25), (.5, .5)])
def test_newest_flight_first_older_one_fills_the_rest(zwei_fluege, res, erwartet):
    bild, transform, r = orthofoto_bev.bev_orthofoto(31256, B, res)
    n = round(100 / erwartet)
    assert r == erwartet and bild.shape == (3, n, n) and transform.c == 0 and transform.f == 340100
    assert (bild[:, :, :n // 2 - 2] == 100).all() and (bild[:, :, n // 2 + 2:] == 200).all()


def test_index_finds_the_newest_flight():
    from olprep.verarbeitung.georef import gk_epsg
    import pyproj
    for lon, lat, jahr in [(16.421, 48.207, 2024), (9.74, 47.49, 2023), (14.75, 47.19, 2022), (11.40, 47.265, 2025), (15.335, 48.227, 2023)]:
        epsg = gk_epsg(lon)
        x, y = pyproj.Transformer.from_crs(4326, epsg, always_xy=True).transform(lon, lat)
        gefunden = orthofoto_bev.operate(epsg, (x, y, x + 100, y + 100))
        assert gefunden and gefunden[0]["jahr"] == jahr and gefunden[0]["url"].startswith("https://data.bev.gv.at/")


def test_tile_server_down_uses_the_bev(zwei_fluege, monkeypatch):
    gefragt = []

    def weg(src, *a, **k):
        gefragt.append(src.key)
        raise requests.ConnectionError()
    monkeypatch.setattr(orthofoto, "fetch_tile", weg)
    foto = orthofoto.orthofoto(31256, B, .25)
    assert foto.source == orthofoto_bev.KEY and foto.image.shape == (3, 400, 400)
    assert gefragt == ["wien_lb"]                       # basemap.at is on the same server


def test_both_down(monkeypatch):
    monkeypatch.setattr(orthofoto, "fetch_tile", lambda *a, **k: (_ for _ in ()).throw(requests.ConnectionError()))

    def kaputt(*a, **k):
        raise rasterio.errors.RasterioIOError("CURL error")
    monkeypatch.setattr(orthofoto_bev.rasterio, "open", kaputt)
    with pytest.raises(QuelleNichtErreichbar):
        orthofoto.orthofoto(31256, B, .25)
