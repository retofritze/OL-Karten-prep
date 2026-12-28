"""Versions of our own data copies (osm/<date>/, fmzk/<date>/) in the data storage.

Rule (user, 2026-12-28): existing data is deleted only after the new data has arrived.
So a new version always gets its own folder; the manifest <kind>/aktuell.json switches to it
only when it is complete, and only then older versions are deleted. The version before the
new one is kept: map jobs that are running still read it, and it is a spare copy.
Any error leaves the old version in use (the job ends with an error, project.md "Fehler-E-Mail").
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

from ..quellen.datenablage import Ablage

MINDESTANTEIL = 0.8         # a new version with far fewer tiles than the old one is not used


def _manifest(ablage: Ablage, art: str) -> dict:
    roh = ablage.lesen(f"{art}/aktuell.json")
    return json.loads(roh) if roh else {}


def neuer_ordner(ablage: Ablage, art: str, stand: str) -> str:
    """Folder for a new version, never the one in use or the kept one (same date again)."""
    alt = _manifest(ablage, art)
    ordner, n = f"{art}/{stand}", 2
    while ordner in (alt.get("ordner"), alt.get("vorheriger")):
        ordner, n = f"{art}/{stand}_{n}", n + 1
    return ordner


def umschalten(ablage: Ablage, art: str, manifest: dict, melde=print) -> dict:
    """Check the uploaded version, make it the current one, then delete older versions."""
    alt = _manifest(ablage, art)
    ordner, kacheln = manifest["ordner"], manifest["kacheln"]
    vorhanden = set(ablage.auflisten(f"{ordner}/k/"))
    fehlend = [k for k in kacheln if f"{ordner}/k/{k}.json.gz" not in vorhanden]
    if not kacheln or fehlend:
        raise RuntimeError(f"{ordner} unvollständig: {len(fehlend)} von {len(kacheln)} Kacheln fehlen; "
                           "die bisherige Version bleibt")
    if len(kacheln) < MINDESTANTEIL * len(alt.get("kacheln", [])):
        raise RuntimeError(f"{ordner}: nur {len(kacheln)} Kacheln statt {len(alt['kacheln'])}; "
                           "die bisherige Version bleibt")
    manifest = {**manifest, "vorheriger": alt.get("ordner")}
    ablage.schreiben(f"{art}/aktuell.json", json.dumps(manifest, ensure_ascii=False).encode("utf-8"))
    try:
        _aufraeumen(ablage, art, {ordner, alt.get("ordner")}, melde)
    except Exception as err:            # the new version is in use; old files only cost storage
        melde(f"  Alte Versionen nicht gelöscht ({type(err).__name__}: {err})")
    return manifest


def _aufraeumen(ablage: Ablage, art: str, behalten: set[str | None], melde) -> None:
    alte = [n for n in ablage.auflisten(f"{art}/")
            if n.count("/") >= 2 and "/".join(n.split("/")[:2]) not in behalten]
    with ThreadPoolExecutor(max_workers=16) as pool:
        list(pool.map(ablage.loeschen, alte))
    if alte:
        melde(f"  {len(alte)} Dateien älterer Versionen gelöscht")
