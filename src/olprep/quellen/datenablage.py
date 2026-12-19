"""Our own prepared data (OSM tiles, FMZK tiles): a folder locally, Cloud Storage in the cloud.

Monthly, the job api/aufbereitung.py builds the tiles (olprep.aufbereitung) and stores them
here; map jobs read only the tiles of their area. See documentation/datenquellen.md.

    OLPREP_DATEN_BUCKET   Cloud Storage bucket (cloud, set by deploy/hochladen.ps1)
    OLPREP_DATEN_ORDNER   local folder (default: <cache>/daten, used if it exists)
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Protocol

from .netz import CACHE_DIR


class Ablage(Protocol):
    def lesen(self, name: str) -> bytes | None: ...        # None if the file does not exist
    def schreiben(self, name: str, daten: bytes) -> None: ...


class OrdnerAblage:
    def __init__(self, ordner: Path):
        self.ordner = Path(ordner)

    def lesen(self, name):
        datei = self.ordner / name
        return datei.read_bytes() if datei.is_file() else None

    def schreiben(self, name, daten):
        datei = self.ordner / name
        datei.parent.mkdir(parents=True, exist_ok=True)
        datei.write_bytes(daten)


class BucketAblage:
    def __init__(self, bucket: str):
        from google.cloud import storage
        self._bucket = storage.Client().bucket(bucket)

    def lesen(self, name):
        from google.api_core.exceptions import NotFound
        try:
            return self._bucket.blob(name).download_as_bytes()
        except NotFound:
            return None

    def schreiben(self, name, daten):
        content_type = "application/json" if name.endswith(".json") else "application/gzip"
        self._bucket.blob(name).upload_from_string(daten, content_type=content_type)


_ablage: list = []


def ablage() -> Ablage | None:
    """The configured storage, or None (then the program uses the online services)."""
    if not _ablage:
        if os.environ.get("OLPREP_DATEN_BUCKET"):
            _ablage.append(BucketAblage(os.environ["OLPREP_DATEN_BUCKET"]))
        else:
            ordner = Path(os.environ.get("OLPREP_DATEN_ORDNER", CACHE_DIR / "daten"))
            _ablage.append(OrdnerAblage(ordner) if ordner.is_dir() else None)
    return _ablage[0]
