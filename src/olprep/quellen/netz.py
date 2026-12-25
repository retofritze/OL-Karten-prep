"""Common settings for all downloads."""

import os
from pathlib import Path

# Overpass, OSM and the other services ask for an identifying User-Agent with a contact
USER_AGENT = "OL-Karten-prep/0.1 (+https://github.com/retofritze/OL-Karten-prep)"

# Downloaded tiles; in the cloud a folder under /tmp (OLPREP_CACHE), locally project folder / cache
CACHE_DIR = Path(os.environ.get("OLPREP_CACHE", Path(__file__).resolve().parents[3] / "cache"))


# Data sources the user can leave out when their server is down (Auftrag fields of the same name)
QUELLEN_NAMEN = {"orthofoto": "Orthofoto", "gelaende": "Geländemodell (BEV)",
                 "kataster": "Kataster (BEV)", "osm": "OpenStreetMap"}


class QuelleNichtErreichbar(RuntimeError):
    """A data source the map needs is down. quelle: key of QUELLEN_NAMEN; the message is for
    users and offers to build the map without it (the website shows a button for that)."""

    def __init__(self, quelle: str, text: str | None = None):
        name = QUELLEN_NAMEN[quelle]
        super().__init__(text or f"{name} ist gerade nicht erreichbar. Du kannst die Karte ohne "
                                 f"{name} erstellen oder es später noch einmal versuchen.")
        self.quelle = quelle
