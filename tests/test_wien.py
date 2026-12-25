"""Vienna WFS: short server errors are asked again; city boundary from the file (no internet)."""

import pytest
import requests

from olprep.quellen import wien

LINIE = {"features": [{"properties": {"HOEHE_WIEN": 7},
                       "geometry": {"type": "LineString", "coordinates": [[0, 0], [100, 0]]}}]}


class Antwort:
    def __init__(self, status):
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))

    def json(self):
        return LINIE


@pytest.fixture
def server(monkeypatch):
    """server([500, 200]) sets the answers; returns the list of requests made."""
    monkeypatch.setattr(wien, "PAUSE_S", 0)
    anfragen = []

    def setze(status):
        folge = iter(status)

        def get(url, **kw):
            anfragen.append(url)
            return Antwort(next(folge))
        monkeypatch.setattr(wien.requests, "get", get)
        return anfragen
    return setze


def test_short_error_is_asked_again(server):
    anfragen = server([500, 200])
    [(hoehe, _)] = wien.contour_lines((0, 0, 100, 100))
    assert hoehe == 7
    assert len(anfragen) == 2


def test_lasting_error_is_raised(server):
    anfragen = server([500, 500, 500, 200])
    with pytest.raises(requests.HTTPError):
        wien.contour_lines((0, 0, 100, 100))
    assert len(anfragen) == wien.VERSUCHE


def test_city_boundary_needs_no_server(server):
    anfragen = server([])
    assert wien.inside_vienna((0, 340000, 1000, 341000))            # EPSG:31256, near the centre
    assert not wien.inside_vienna((-60000, 340000, -59000, 341000))
    assert not wien.inside_vienna((0, 340000, 60000, 341000))       # crosses the boundary
    assert anfragen == []
