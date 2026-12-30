# Befehle

Alle Befehle für PowerShell, auszuführen **im Projektordner** (in VS Code: Terminal → Neues Terminal).
Befehle mit ⚠️ löschen etwas, ändern die Online-Version oder schalten etwas ab.

Für alle Befehle unter „Online“ muss man bei Google angemeldet sein (siehe „Anmelden“ ganz unten).

## Online: Website und Programm

| Befehl | Was er macht |
|---|---|
| `powershell -ExecutionPolicy Bypass -File deploy\hochladen.ps1` | ⚠️ Neue Version online stellen (Programm und Website). Vorher Tests ausführen und committen. |
| `firebase deploy --only hosting` | ⚠️ Nur die Website (`web/`) online stellen. Reicht, wenn sich nur dort etwas geändert hat. |

## Online: Monitoring der Server

| Befehl | Was er macht |
|---|---|
| `powershell -ExecutionPolicy Bypass -File deploy\monitoring.ps1 -Fortsetzen` | Monitoring einschalten (alle 15 Minuten) |
| `powershell -ExecutionPolicy Bypass -File deploy\monitoring.ps1 -Pause` | Monitoring pausieren. Die Messwerte bleiben, nach etwa 35 Minuten steht „Pausiert“ auf der Seite. |
| `powershell -ExecutionPolicy Bypass -File deploy\monitoring.ps1` | Zeitplan neu einrichten (nur nötig, wenn er gelöscht wurde) |
| `powershell -ExecutionPolicy Bypass -File deploy\monitoring.ps1 -Loeschen` | ⚠️ Zeitplan löschen. Die Messwerte bleiben. Zum Ausschalten besser `-Pause` verwenden. |

## Online: Nutzungsstatistik

| Befehl | Was er macht |
|---|---|
| `powershell -ExecutionPolicy Bypass -File deploy\statistik.ps1` | Statistik einrichten oder wieder einschalten |
| `powershell -ExecutionPolicy Bypass -File deploy\statistik.ps1 -Aus` | ⚠️ Statistik ausschalten. Die bisherigen Zahlen bleiben auf der Seite, Besuche in der Zwischenzeit fehlen. |
| `gcloud run jobs execute olprep-statistik --region europe-west1 --project ol-karten-prep` | Sofort zählen, statt auf die Nacht zu warten (gezählt wird immer bis gestern) |

## Online: Kartendaten (OpenStreetMap, Mehrzweckkarte)

| Befehl | Was er macht |
|---|---|
| `gcloud run jobs execute olprep-aufbereitung --region europe-west1 --project ol-karten-prep` | Daten sofort aktualisieren, statt auf den Monatsersten zu warten (etwa 30 Minuten). Hilft auch nach einer Fehler-E-Mail. |
| `powershell -ExecutionPolicy Bypass -File deploy\daten.ps1` | Speicher und Monats-Zeitplan einrichten (schon erledigt); startet auch gleich eine Aktualisierung |

## Online: Fehler-E-Mail

| Befehl | Was er macht |
|---|---|
| `powershell -ExecutionPolicy Bypass -File deploy\fehlermail.ps1 -Adresse name@example.org` | Empfänger*in der Fehler-E-Mail festlegen oder ändern (eigene Adresse einsetzen) |
| `powershell -ExecutionPolicy Bypass -File deploy\fehlermail.ps1 -Testen` | Fehler-E-Mail ausprobieren: lässt die Datenaufbereitung einmal absichtlich scheitern, ohne Daten zu verändern |

## Online: Nachsehen, ob alles läuft

| Befehl | Was er macht |
|---|---|
| `gcloud scheduler jobs list --location europe-west1 --project ol-karten-prep` | Zeitpläne anzeigen (`ENABLED` = an, `PAUSED` = pausiert) |
| `gcloud run jobs executions list --job olprep-auftrag --region europe-west1 --project ol-karten-prep --limit 10` | Die letzten 10 Kartenaufträge anzeigen (mit `olprep-aufbereitung` oder `olprep-statistik` statt `olprep-auftrag` die anderen Jobs) |
| `gcloud run jobs logs read olprep-auftrag --region europe-west1 --project ol-karten-prep --limit 50` | Die letzten 50 Protokollzeilen eines Jobs anzeigen (leer, wenn er am letzten Tag nicht gelaufen ist) |

## Lokal: Karten und Website

| Befehl | Was er macht |
|---|---|
| `.\.venv\Scripts\python.exe scripts\make_map.py stadion --bbox 16.415 48.203 16.427 48.211 --scale 4000` | Karte am eigenen Rechner erstellen; liegt danach in `output\stadion` |
| `.\.venv\Scripts\python.exe scripts\make_map.py --help` | Alle Möglichkeiten von `make_map.py` anzeigen |
| `.\.venv\Scripts\python.exe -m uvicorn api.main:app` | Website am eigenen Rechner starten, dann <http://127.0.0.1:8000/> öffnen. Beenden mit Strg+C. |
| `.\.venv\Scripts\python.exe scripts\make_testfile.py` | Kleine Testkarte für das Dateiformat erzeugen (`output\test_stadion`) |

Zusätze für `make_map.py`:

| Zusatz | Bedeutung |
|---|---|
| `--bbox W S O N` | Kartenbereich in Grad: West, Süd, Ost, Nord (Pflicht) |
| `--scale 10000` | Maßstab 1:10 000 (Standard: 4000) |
| `--symbolsatz "ISOM 2017-2"` | Kartenart: `ISSprOM 2019` (Sprint), `ISOM 2017-2` (Wald), `ISMTBOM` (Mountainbike), `ISSkiOM 2019` (Ski) |
| `--aequidistanz 2` | Abstand der Höhenlinien in Metern |
| `--zaehlkurve 10` | Abstand der Zählkurven in Metern (Vielfaches der Äquidistanz) |
| `--format ocd` | Datei für OCAD statt für OpenOrienteering Mapper (`omap`) |
| `--kein-osm` | ohne OpenStreetMap-Objekte |
| `--kein-kataster` | ohne Flächen aus dem Kataster |
| `--out Ordner` | anderer Zielordner statt `output` |

## Lokal: Prüfen

| Befehl | Was er macht |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest` | Schnelle Tests ohne Internet (etwa 30 Sekunden), nach jeder Änderung am Code |
| `.\.venv\Scripts\python.exe -m pytest -m netz` | Test mit Internet: baut eine ganze Referenzkarte (bis 1 Minute), nach größeren Umbauten |
| `.\.venv\Scripts\python.exe -m pyflakes src api scripts tests` | Sucht unbenutzte Teile und Tippfehler im Code |

## Git und GitHub

| Befehl | Was er macht |
|---|---|
| `git status` | Zeigt, was geändert und noch nicht gespeichert (committet) ist |
| `git log --oneline -10` | Zeigt die letzten 10 Commits |
| `git add <Datei>` und `git commit -m "Beschreibung"` | Änderungen auswählen und als Commit speichern (nur am eigenen Rechner) |
| `git push` | ⚠️ Commits auf das öffentliche GitHub hochladen |
| `git pull` | Neue Commits von GitHub holen |

## Selten gebraucht

| Befehl | Was er macht |
|---|---|
| `powershell -ExecutionPolicy Bypass -File deploy\einrichten.ps1` | Cloud-Projekt zum ersten Mal einrichten (schon erledigt) |
| `.\.venv\Scripts\python.exe scripts\make_orthofoto_index.py` | Liste der BEV-Orthofotos erneuern (etwa einmal im Jahr; vorher im Skript die neue Adresse eintragen) |
| `.\.venv\Scripts\python.exe scripts\symbolsaetze_rev6.py` | Symbolsätze auf den Stand der IOF-Revision 6 bringen (schon erledigt) |
| `.\.venv\Scripts\python.exe scripts\symbolmuster.py` | Musterkarten mit den geänderten Symbolen erzeugen (`output\symbolmuster`) |
| `.\.venv\Scripts\python.exe scripts\symbole_vergleichen.py <oom.omap> <ocad.xlsx> <ocad-vergleich.txt>` | Symbole von OpenOrienteering Mapper und OCAD vergleichen |

## Neuer Rechner

| Befehl | Was er macht |
|---|---|
| `& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m venv .venv` | Python-Umgebung für das Projekt anlegen (Python 3.12 muss installiert sein) |
| `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt` | Alle nötigen Pakete installieren (auch nach Änderungen an `requirements.txt`) |

## Anmelden

| Befehl | Was er macht |
|---|---|
| `gcloud auth login` | Bei Google Cloud anmelden (für alles unter „Online“) |
| `firebase login` | Bei Firebase anmelden (für die Website) |

Was hinter den Befehlen steckt, steht in [project.md](project.md) unter „Betrieb in der Cloud“.
