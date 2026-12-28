"""Own data copies: old versions are deleted only after the new one is complete
(aufbereitung/versionen.py)."""

import json

import pytest

from olprep.aufbereitung.versionen import neuer_ordner, umschalten
from olprep.quellen.datenablage import OrdnerAblage


def _version(a, stand, n=10, fehlt=0):
    ordner = neuer_ordner(a, "osm", stand)
    kacheln = [f"{i}_1" for i in range(n)]
    for k in kacheln[fehlt:]:
        a.schreiben(f"{ordner}/k/{k}.json.gz", stand.encode())
    return umschalten(a, "osm", {"stand": stand, "ordner": ordner, "kacheln": kacheln}, melde=lambda *x: None)


def _ordner(a):
    return {"/".join(n.split("/")[:2]) for n in a.auflisten("osm/") if n.count("/") > 1}


@pytest.fixture
def a(tmp_path):
    a = OrdnerAblage(tmp_path)
    a.schreiben("fmzk/2026-01-12/k/1_1.json.gz", b"x")          # the other kind is never touched
    _version(a, "2026-12-18")
    return a


def test_previous_version_is_kept_older_ones_deleted(a):
    _version(a, "2027-01-01")
    assert _ordner(a) == {"osm/2026-12-18", "osm/2027-01-01"}
    _version(a, "2027-02-01")
    assert _ordner(a) == {"osm/2027-01-01", "osm/2027-02-01"}
    assert json.loads(a.lesen("osm/aktuell.json"))["ordner"] == "osm/2027-02-01"
    assert a.lesen("fmzk/2026-01-12/k/1_1.json.gz") == b"x"


@pytest.mark.parametrize("neu", [{"fehlt": 1}, {"n": 5}, {"n": 0}])
def test_incomplete_new_version_changes_nothing(a, neu):
    _version(a, "2027-01-01")
    vorher = a.lesen("osm/aktuell.json")
    with pytest.raises(RuntimeError, match="bisherige Version bleibt"):
        _version(a, "2027-02-01", **neu)
    assert a.lesen("osm/aktuell.json") == vorher
    assert {"osm/2026-12-18", "osm/2027-01-01"} <= _ordner(a)


def test_same_date_does_not_overwrite_the_version_in_use(a):
    m = _version(a, "2026-12-18")
    assert m["ordner"] == "osm/2026-12-18_2" and m["vorheriger"] == "osm/2026-12-18"
    assert _version(a, "2026-12-18")["ordner"] == "osm/2026-12-18_3"


def test_failed_deletion_does_not_fail_the_update(a, monkeypatch):
    _version(a, "2027-01-01")
    monkeypatch.setattr(a, "loeschen", lambda n: (_ for _ in ()).throw(OSError("gesperrt")))
    assert _version(a, "2027-02-01")["ordner"] == "osm/2027-02-01"
