"""Shared fixtures. Tests that need the OOM symbol sets are skipped if OOM is not installed."""

from pathlib import Path

import pytest

from olprep.ressourcen import OOM_SYMBOL_SETS

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

needs_oom = pytest.mark.skipif(not OOM_SYMBOL_SETS.exists(),
                               reason=f"OOM-Symbolsätze nicht gefunden: {OOM_SYMBOL_SETS}")


@pytest.fixture(autouse=True)
def keine_eigenen_datenkopien(monkeypatch):
    """Tests must not depend on tiles that happen to lie in cache/daten on this computer:
    no data storage unless a test sets its own (tests/test_kacheln.py)."""
    from olprep.quellen import datenablage
    monkeypatch.setattr(datenablage, "_ablage", [None])


@pytest.fixture(autouse=True)
def server_erreichbar(monkeypatch):
    """The API checks the servers before each job (olprep.erreichbarkeit); in tests they all
    count as up, unless a test replaces this (tests/test_erreichbarkeit.py)."""
    from olprep import erreichbarkeit
    monkeypatch.setattr(erreichbarkeit, "pruefen", lambda auftrag, session=None: {})


@pytest.fixture(autouse=True)
def kein_kataster_download(monkeypatch):
    """No cadastre tiles from the internet in tests: the server counts as down, unless a test
    sets its own data (tests/test_kataster.py)."""
    import requests
    from olprep.quellen import kataster

    def aus(session, x, y):
        raise requests.ConnectionError("im Test abgeschaltet")
    monkeypatch.setattr(kataster, "_laden", aus)
