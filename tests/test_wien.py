"""Vienna WFS: short server errors are asked again, the city boundary is kept (no internet)."""

import pytest
import requests

from olprep.quellen import wien

GRENZE = {"features": [{"geometry": {"type": "Polygon",
                                     "coordinates": [[[0, 0], [100, 0], [100, 100], [0, 100], [0, 0]]]}}]}


class Antwort:
    def __init__(self, status):
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))

    def json(self):
        return GRENZE


@pytest.fixture
def server(monkeypatch):
    """server([500, 200]) sets the answers; returns the list of requests made."""
    wien._stadtgrenze.cache_clear()
    monkeypatch.setattr(wien, "PAUSE_S", 0)
    anfragen = []

    def setze(status):
        folge = iter(status)

        def get(url, **kw):
            anfragen.append(url)
            return Antwort(next(folge))
        monkeypatch.setattr(wien.requests, "get", get)
        return anfragen
    yield setze
    wien._stadtgrenze.cache_clear()


def test_short_error_is_asked_again_and_boundary_kept(server):
    anfragen = server([500, 200])
    assert wien.inside_vienna((10, 10, 20, 20))
    assert not wien.inside_vienna((90, 90, 120, 120))
    assert len(anfragen) == 2


def test_lasting_error_is_raised_and_not_kept(server):
    anfragen = server([500, 500, 500, 200])
    with pytest.raises(requests.HTTPError):
        wien.inside_vienna((10, 10, 20, 20))
    assert len(anfragen) == wien.VERSUCHE
    assert wien.inside_vienna((10, 10, 20, 20))
