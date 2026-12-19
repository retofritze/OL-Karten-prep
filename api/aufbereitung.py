"""Monthly data preparation (Cloud Run job olprep-aufbereitung, started by Cloud Scheduler on the
1st of each month, deploy/daten.ps1):

1. OSM tiles from the Geofabrik extract of Austria (olprep.aufbereitung.osm_kacheln)
2. FMZK tiles, only if the city's file changed (olprep.aufbereitung.fmzk_kacheln)

Storage: OLPREP_DATEN_BUCKET (cloud) or OLPREP_DATEN_ORDNER (locally, e.g. for a test run):
    .\\.venv\\Scripts\\python.exe -m api.aufbereitung
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from olprep.aufbereitung import fmzk_kacheln, osm_kacheln  # noqa: E402
from olprep.quellen.datenablage import OrdnerAblage, ablage  # noqa: E402


def main() -> int:
    a = ablage()
    if a is None:                      # local run without folder: create the default one
        a = OrdnerAblage(Path(os.environ.get("OLPREP_DATEN_ORDNER", ROOT / "cache" / "daten")))
    arbeit = Path(tempfile.gettempdir()) / "olprep_aufbereitung"
    fehler = 0
    for name, schritt in (("OpenStreetMap", lambda: osm_kacheln.aktualisieren(a, arbeit / "osm")),
                          ("Flächen-Mehrzweckkarte", lambda: fmzk_kacheln.aktualisieren(a, arbeit / "fmzk"))):
        t = time.time()
        print(f"== {name}", flush=True)
        try:
            schritt()
            print(f"   fertig in {time.time() - t:.0f} s", flush=True)
        except Exception:                  # one source failing must not stop the other
            traceback.print_exc()
            fehler += 1
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
