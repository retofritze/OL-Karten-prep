# OL-Karten-prep

## Projektidee

Ein Programm, das das Zeichnen von Orientierungslauf-(OL-)Karten vereinfacht.
Nachdem auf einer "normalen" Karte ein Bereich ausgewählt wurde, führt das
Programm alle Vorbereitungsschritte automatisch durch und gibt eine
Open-Orienteering-Mapper-Datei (`*.omap`) aus:

1. Luftbild (Orthofoto) importieren
2. Höhenschichtenmodell / Höhenlinien importieren
3. OpenStreetMap-Daten importieren
4. Karte von geografisch Nord nach magnetisch Nord drehen (Deklination)

Ergebnis: eine `.omap`, in der der Kartenzeichner direkt mit dem eigentlichen
Zeichnen bzw. der Feldbegehung anfangen kann.

---

## Analyse des Referenzvideos

**Quelle:** "Online Fortbildung: Kartenerstellung", ÖFOL Orienteering, ca. 1:47 h
<https://www.youtube.com/watch?v=igycyNkwa_w>
(Analyse auf Basis des automatisch erzeugten deutschen YouTube-Transkripts;
Bildschirminhalte waren nicht verfügbar.)

Kontext: Fortbildung für Lehrer/Trainer, die eine kleine **Schulkarte**
(Sprint, 1:4000) erstellen wollen. Der Fokus liegt auf Österreich.

### Gezeigter manueller Workflow (mit Zeitmarken)

| Zeit | Schritt | Relevanz fürs Projekt |
|---|---|---|
| 02:19 | Im ÖFOL-Kartenarchiv prüfen, ob es schon eine Karte gibt (Schulkarten pink) | optional: Hinweis/Check |
| 06:11 | **Orthofoto beschaffen**: Landes-GIS (z. B. Steiermark-Atlas) → Download → Flugjahr (neuestes) → Rasterkachel anklicken → Download. Kachelgröße bzw. Kachelung (Raster vs. Gemeinde) je Bundesland unterschiedlich | **Kern – automatisieren** |
| 08:00–21:50 | Purple Pen: Bahnlegung direkt auf dem Luftbild | außerhalb des Scopes |
| 21:54 | OpenOrienteeringMap (Web, OSM-basiert, 5-m-Höhenlinien) als Schnell-Alternative; Qualität abhängig von OSM | Vergleich/Inspiration |
| 24:39 | OOM: neue Karte, **Maßstab 1:4000**, **Symbolsatz ISSprOM** | **Kern** – Vorlage für die .omap |
| 25:40–49:00 | OOM-Zeichenwerkzeuge (Punkt/Linie/Fläche, Kurven, Füllen, Farbreihenfolge …) | nicht automatisierbar, Handarbeit |
| 49:30 | **Luftbild als Vorlage laden**: GeoTIFF ist georeferenziert; JPG braucht Worldfile (`.jgw`) | **Kern** |
| 50:57 | Georeferenzierung wichtig für GPS-Apps (Navita, Livelox) | Anforderung |
| 51:33 | **Deklination**: Referenzpunkt prüfen, Deklination "abrufen" (Graz: ~5,05°), Vorzeichen-Fehler im Video → Luftbild wird nach magn. Nord gedreht | **Kern – automatisieren** (Vorzeichen sauber lösen!) |
| 1:00:58 | **OSM-Export** (openstreetmap.org → Export → Bereich) → OOM "Datei importieren" → Zuordnungstabelle OSM → OL-Symbol (Standard passt gut) | **Kern – automatisieren** |
| 1:04:19 | Nicht zuordenbare Objekte (violette Punkte, unbekannte Flächen/Linien) per "Alle Objekte mit diesem Symbol auswählen" löschen | **automatisieren** (Aufräumen) |
| 1:05:12 | JPG ohne Georeferenz: manuell über Passpunkte einpassen – mühsam | zeigt Nutzen georef. Daten |
| 1:08:00 | OSM-Qualität: Gebäude gut, Bäume teils verschoben; Stadt gut, Land schlecht | Hinweis an Nutzer*innen |
| 1:11:05 | **Höhenlinien**: basemap.at (Böschungen), Landes-GIS (Wien: 1-m-Schichtenlinien als Download) → als Vorlage/Import in OOM | **Kern – automatisieren** |
| 1:19:50 | Zählkurven fehlen → manuell jede 5. Linie umsymbolisieren; Äquidistanz nur durch Löschen änderbar | **automatisieren**: Zählkurven + frei wählbare Äquidistanz |
| 1:25:07 | Export für Purple Pen: `.omap` direkt öffnen (Maßstab bleibt erhalten) | Ausgabe muss PP-kompatibel sein |
| 1:28:20 | Alte, nicht georeferenzierte Karte nachträglich einpassen | spätere Erweiterung |
| 1:31:00 | **Koordinatensystem**: Wien = MGI/GK M34, Steiermark/Kärnten oft M31 → wurde nicht automatisch erkannt, musste manuell nachgeschaut werden | **Kern** – CRS automatisch korrekt setzen |
| 1:42:02 | Tipp: Höhenlinien selbst aus Laserscan-DGM rechnen (freie Äquidistanz) | **Kern – bevorzugter Weg** |

### Erkenntnisse / Schmerzpunkte, die das Programm lösen soll

- Datenquellen sind je Bundesland verschieden (Portal, Kachelung, Format, CRS).
- Georeferenzierung/CRS geht leicht verloren oder wird falsch erkannt.
- Deklinations-Vorzeichen ist fehleranfällig (selbst im Video passiert).
- Fertige Höhenlinien gibt es nicht überall, oft ohne Zählkurven und mit fester Äquidistanz.
- OSM-Import erzeugt "Müll"-Objekte, die manuell gelöscht werden.
- Alles zusammen kostet Einsteiger viel Zeit, bevor überhaupt gezeichnet wird.

---

## Ziel-Pipeline (Entwurf)

```
[1] Bereich wählen (Rechteck/Polygon auf Webkarte)  + Maßstab + Symbolsatz
        │
[2] Projektion bestimmen (z. B. UTM 33N / MGI GK M28|M31|M34 / Lambert)
        │
        ├─[3a] Orthofoto laden (WMTS/WMS, z. B. basemap.at) → zuschneiden → GeoTIFF
        ├─[3b] DGM laden (ALS 1 m Land / 10 m AT) → Höhenlinien rechnen
        │        (Äquidistanz wählbar, Zählkurven, Glättung, Mindestlänge)
        ├─[3c] OSM via Overpass laden → OL-Symbole zuordnen → Unbekanntes verwerfen
        └─[3d] Deklination berechnen (WMM, Datum) → Grivation
        │
[4] .omap (XML) schreiben:
      - Georeferenzierung (CRS, Referenzpunkt, Deklination/Grivation, Maßstab)
      - Symbolsatz (ISSprOM 2019-2 / ISOM 2017-2)
      - Objekte: Höhenlinien, Zählkurven, OSM-Objekte
      - Vorlagen: Orthofoto (+ ggf. Schummerung/Hangneigung aus DGM)
        │
[5] Ausgabeordner: karte.omap + QUELLEN.txt + daten/  (in OOM und Purple Pen öffnbar)
```

*(Entwurf vom 2026-10-28. Umgesetzt sind [1]–[5] ohne Webkarte. Das Orthofoto wird als
JPG + `.jgw` gespeichert, als Koordinatensystem dient der GK-Streifen der Kartenmitte.)*

### Technische Notizen (vorläufig)

- **.omap** ist XML und wird von uns erfolgreich geschrieben (verifiziert
  per Round-Trip-Test, siehe [omap-format.md](omap-format.md)). Drehung nach
  magnetisch Nord geschieht über die Georeferenzierung, nicht durch Drehen der
  Daten selbst.
- **Symbolsätze** aus der OOM-Installation übernehmen (GPL) statt selbst definieren.
- **Stack**: Python 3.12 (`.venv`, je Rechner neu anlegen, siehe Wiedereinstieg), im Einsatz:
  lxml (XML), pyproj (Koordinaten), pygeomag (Deklination, WMM offline), rasterio (Raster
  lesen/umprojizieren, auch Teil-Downloads aus Cloud Optimized GeoTIFF), requests (Downloads),
  shapely (Geometrie), contourpy (Höhenlinien), scipy (Glättung), FastAPI + uvicorn (API),
  siehe `requirements.txt`; zum Entwickeln pytest, httpx, pyflakes (`requirements-dev.txt`).
  Geplant: Bereichsauswahl über eine kleine Leaflet-Weboberfläche; Betrieb auf Firebase/Cloud Run.
- **Datenquellen** (recherchiert und geprüft 2026-11-02, siehe [datenquellen.md](datenquellen.md)):
  Orthofoto Stadt Wien (WMTS) bzw. basemap.at (WMTS) für den Rest Österreichs, Höhenlinien
  Stadt Wien (WFS), BEV ALS-DGM 1 m für ganz Österreich, OpenStreetMap (Overpass / OSM-API).
- Lizenzen/Attribution der Datenquellen beachten (OSM: ODbL, basemap.at: CC BY).

---

## Planung (Phasen)

*Dateinamen in den Phasen 1–4 beziehen sich auf den Stand vor dem Umbau vom 2026-11-15
(z. B. `osm.py` liegt heute unter `verarbeitung/`), siehe „Projektstruktur“.*

1. **Recherche & Spike**
   - ✅ `.omap`-Format analysiert und Schreiben verifiziert (2026-10-29):
     Georeferenzierung, Deklination, Objekte, Orthofoto-Vorlage mit relativem Pfad.
   - ✅ Datenquellen Wien/NÖ recherchiert und am Server geprüft (2026-11-02):
     [datenquellen.md](datenquellen.md).
2. **MVP (CLI)**: Bounding-Box + Maßstab rein → `.omap` mit Georeferenzierung,
   Deklination und Orthofoto als Vorlage raus.
   - ✅ Erste Version läuft (2026-11-02): `scripts/make_map.py`. Lage des Orthofotos
     gegen das Original der Stadt Wien geprüft (kein messbarer Versatz).
   - ✅ Test in OOM bestanden (2026-11-02): Stadion (Wien, M34) und Waidhofen/Ybbs
     (NÖ, M31) ohne Warnung, Orthofoto scharf und richtig gedreht, OOM läuft flüssig.
3. **Höhenlinien**: DGM laden, Konturen rechnen, Zählkurven, Glättung → als
   OL-Objekte in die `.omap`.
   - ✅ Erste Version läuft (2026-11-02): `src/olprep/hoehenlinien.py`. Fertige Wiener
     Linien (WFS), wenn der Bereich ganz in Wien liegt und Äquidistanz und Zählkurve ganze
     Meter sind, sonst selbst gerechnet aus dem BEV-DGM. Symbole 101 (Höhenlinie) und 102
     (Zählkurve), in allen vier Symbolsätzen gleich codiert.
   - Generalisierung (in mm auf dem Papier, wächst mit dem Maßstab): Glättung des DGM
     σ = 0,3 mm, Vereinfachung 0,05 mm, Linien unter 2,5 mm Länge fallen weg.
     Bei 1:4000 also 1,2 m / 0,2 m / 10 m, bei 1:10000 3 m / 0,5 m / 25 m.
   - ✅ Test in OOM bestanden (2026-11-02): Linien braun, Zählkurven dicker, passen zum
     Gelände (Waidhofen), Glättung „genau richtig“, OOM flüssig. Im flachen Prater weichen
     Wiener Linien (2 m, Wiener Null) und selbst gerechnete (2,5 m, Adria) stark voneinander
     ab. Das ist erwartet: Im flachen Gelände verschiebt schon ein kleiner Höhenunterschied
     eine Linie um viele Meter.
4. **OSM-Import**: Overpass, Zuordnungstabelle OSM-Tags → OL-Symbole
   (Sprint & Wald), Aufräumen nicht zuordenbarer Objekte.
   - ✅ Erste Version läuft (2026-11-02): `src/olprep/osm.py`. Regeln aus den
     OOM-Tabellen (`OSM-ISSprOM 2019.crt`, `OSM-ISOM 2017-2.crt`, `OSM-ISSkiOM 2019.crt`),
     bei mehreren Treffern gilt die letzte Regel. Nicht Zuordenbares wird gar nicht erst
     übernommen. Für ISMTBOM gibt es keine Tabelle, dort kein OSM-Import.
   - Download über Overpass, bei Störung über die OSM-API (`/map` + `/relation/<id>/full`
     für angeschnittene Flächen). Beide Wege liefern fürs Stadion dieselben 1960 Objekte.
   - Jedes Objekt bekommt seine OSM-Tags und `osm_id` als OOM-Tags mit (in OOM über
     „Objekte nach Tags auswählen“ nutzbar). Flächen mit Löchern (Lichtungen, Innenhöfe)
     werden als ein Objekt mit Löchern geschrieben.
   - Lage geprüft: Gebäude und Straßen liegen auf dem Orthofoto (Stadion, Waidhofen).
   - ✅ Test in OOM (2026-11-02): keine Warnung, alles passt zusammen. Die OSM-Einzelbäume
     bleiben (lassen sich in OOM bei Bedarf gesammelt löschen).
   - **Entscheidung 12:** Wald (`natural=wood`, `landuse=forest`) wird weiß „405 Forest“
     statt hellgrün „406 langsam belaufbar“ wie in der OOM-Tabelle. Ausdrücklich als dicht,
     jung oder licht eingetragener Wald behält 408 bzw. 404 (`RULE_CHANGES` in `osm.py`).
   - Gebäude: Die Sprint-Tabelle (ISSprOM, 1:4000) ergibt graue Gebäude, die Wald-Tabelle
     (ISOM, 1:10000/15000) schwarze. So ist es in den IOF-Normen vorgesehen.
   - ✅ Tags in OOM bestätigt (2026-11-02): im deutschen OOM im „Anmerkungseditor“,
     z. B. `landuse = meadow`, `osm_id = way/807912677`.
   - ✅ **Schummerung** (`schummerung.py`, 2026-11-02) aus dem BEV-DGM, 1 m, Licht aus
     Nordwesten (315°, 45° hoch), als zweite Vorlage, anfangs ausgeblendet, weil sie das
     Orthofoto verdecken würde. Lichtrichtung an einem künstlichen Hügel geprüft (NW hell,
     SO dunkel), in OOM bestätigt (passt zu den Höhenlinien). Das DGM wird nur einmal geladen
     und für Höhenlinien und Schummerung gemeinsam genutzt.
   - Nordlinien wurden kurz eingebaut und auf Wunsch wieder entfernt (Entscheidung 14).
5. ✅ **Umbau und API** (2026-11-15): Tests, Schichten, Auftrag mit Prüfung und Fortschritt,
   lokale API (FastAPI), A3-Grenze und Orthofoto-Auflösung nach Maßstab. Details unter
   „Stand und nächste Schritte“.
6. ✅ **Betrieb in der Cloud (Firebase / Cloud Run)** (2026-11-15): online unter
   <https://ol-karten-prep.web.app>, siehe „Betrieb in der Cloud“ unter Wiedereinstieg.
7. ✅ **Weboberfläche** (2026-11-26, lokal fertig und getestet): Startseite → Kartenart →
   Maßstab → Bereich auf der Webkarte (A3-/A4-Rahmen) → Höhenlinien → Name/OSM → Übersicht →
   Erstellen und Download → Abschluss. Siehe „Website“ unter Wiedereinstieg und Entscheidung 25.
8. **Erweiterungen**: Hangneigung als zusätzliche Vorlage, bessere Landesdaten weiterer
   Bundesländer, Vegetation aus LiDAR (vgl. Karttapullautin), weitere Länder, Einpassen
   alter Karten.

### Außerhalb des Scopes (im Video gezeigt)

- Bahnlegung (Purple Pen), Navita-Events
- Manuelles Zeichnen/Bearbeiten in OOM
- Feldbegehung

---

## Entscheidungen (2026-10-28)

1. **Region**: Österreich, vorerst nur **Ost-Österreich (Wien, Niederösterreich)**,
   weil jedes Bundesland eigene Datenportale hat. *(Stand 2026-11-02: Da die gewählten
   Quellen österreichweit sind, läuft das Programm bereits in ganz Österreich, getestet in Tirol.)*
2. **Kartentyp**: Maßstab wird in der Oberfläche gewählt; der Workflow ist für
   alle Maßstäbe gleich (Sprint/ISSprOM und Wald/ISOM nur unterschiedlicher Symbolsatz).
3. **Bedienung**: Ziel ist eine Weboberfläche; begonnen wird als
   Python-Bibliothek/Kommandozeilentool, die Weboberfläche folgt später.
4. **Technik**: Python + Geodaten-Bibliotheken, wird im Laufe der Planung überprüft.
5. **Ergebnis ist ein Ordner**, nicht nur eine `.omap`: alle erzeugten und
   heruntergeladenen Dateien (Orthofoto, DGM-Ableitungen, OSM-Rohdaten …)
   liegen darin und werden von der `.omap` so referenziert, dass OOM sie
   direkt öffnet (relative Pfade, Ordner verschiebbar).

## Entscheidungen (2026-11-02)

6. **Deklination**: Stichtag ist immer das Datum, an dem die Karte erzeugt wird
   (so bereits umgesetzt: `date.today()` in `Georeferencing.create`).
7. **Koordinatensystem**: Gauß-Krüger-Streifen nach der Kartenmitte, östlich von
   14°50′ EPSG:31256 (M34), westlich EPSG:31255 (M31), westlich von 11°50′ EPSG:31254
   (M28). Nach Recherche bestätigt, Begründung in [datenquellen.md](datenquellen.md).
8. **Höhenlinien**: fertige Downloads verwenden, wo sie gut sind (Wien: 1-m-Linien der
   Stadt). Wo es keine oder nur schlechte gibt (NÖ: nur BEV 5 m, veraltet), selbst aus dem
   BEV ALS-DGM 1 m rechnen. Auch in Wien selbst rechnen, wenn 2,5 m Abstand gewünscht ist.

## Entscheidungen (2026-11-02, Fortsetzung)

9. **Orthofoto-Auflösung**: immer die beste verfügbare mit echten Details. Wien: Zoom 20
   (10 cm), Zoom 21 ist nur hochgerechnet. basemap.at: Zoom 20, wo vorhanden, sonst 19 (20 cm).
   *Seit 2026-11-15 ersetzt durch Entscheidung 20 (Auflösung nach Maßstab); 10 cm bleibt die
   feinste Stufe und gilt weiterhin für Sprint (1:4 000).*
10. **Quelle Wien/NÖ**: Stadt-Wien-Orthofoto, wenn alle Kacheln des Bereichs vorhanden
    sind (Abdeckung reicht ca. 1–2 km über die Stadtgrenze), sonst basemap.at.
11. **Datumstransformation MGI ↔ WGS84**: überall die Standardtransformation von PROJ,
    „MGI to WGS 84 (3)“ (angegebene Genauigkeit 1,5 m). pyproj und GDAL wählen sie gleich
    (0,000 m Unterschied). Die Wiener Orthofoto-Kacheln passen damit ohne Versatz auf das
    Original in EPSG:31256, viele OSM-Daten sind von diesen Luftbildern abgezeichnet. Die
    genauere Variante (8) würde OSM und Orthofoto gegeneinander verschieben.
12. **Wald aus OSM weiß** (405) statt hellgrün (406), siehe Phase 4.
13. **Ein Datenordner**: Alle Dateien einer Karte liegen in `daten/` (Orthofoto,
    Schummerung, OSM-Rohdaten), daneben nur `.omap` und `QUELLEN.txt`.
14. **Keine automatischen Nordlinien**: OOM hat dafür das Flächensymbol „Nordlinien-Raster“
    (ISOM 601.2 schwarz / 601.4 blau, ISSprOM 601.1 / 601.6). Damit zeichnet die*der Benutzer*in
    die Nordlinien schnell selbst und wählt dabei schwarz oder blau.
15. **Orthofoto immer der neueste Jahrgang**, keine Auswahl.

## Architektur (Entscheidungen 2026-11-10)

16. **Logik und Oberfläche getrennt über eine API.** Website, Kommandozeile und spätere
    Oberflächen nutzen dieselbe Logik. Die API arbeitet mit Aufträgen (Auftrag abschicken →
    Nummer, Fortschritt abfragen, ZIP herunterladen), weil eine Karte 30 s bis Minuten dauert.
17. **Ein Repository, ein Python-Paket mit getrennten Schichten** (keine getrennten
    Projekte: gleicher Stack, eng verzahnt, kleines Team; später trennbar). GitHub:
    <https://github.com/retofritze/OL-Karten-prep> (**öffentlich seit 2026-11-15**, Branch
    `main`). Vor dem Veröffentlichen geprüft: keine Passwörter oder Schlüssel; lokale Pfade mit
    Benutzernamen entfernt; die Versionsgeschichte (7 Commits ab 2026-11-14) durch einen
    einzigen bereinigten Commit ersetzt (alte Commits bleiben über ihre Kennung abrufbar, bis
    GitHub aufräumt; endgültig entfernen nur über den GitHub-Support). In Doku und Lab Notebook künftig keine lokalen Pfade
    mit Benutzernamen (`C:\Users\<Benutzer>\…` schreiben). Lizenz **GPL-3.0** (`LICENSE`). Commits mit der anonymen GitHub-Adresse
    `355008406+retofritze@users.noreply.github.com` (nur im Repository eingestellt, nicht global).
    Zeilenenden: LF (`.gitattributes`). Nicht im Repository: `.venv`, `cache/`, `output/`,
    `data/spec/` (IOF-PDFs, 18 MB), das Test-Orthofoto `36_3_op_2025.jpg` (40 MB, Bezug
    siehe datenquellen.md; ohne Orthofoto erzeugt `make_testfile.py` die Karte ohne Vorlage)
    und Office-Dateien wie die Vorlage der Infografik (`*.pptx`, `*.docx`: Metadaten enthalten
    den Namen des Autors).
    Struktur (umgesetzt 2026-11-15, nur `web/` fehlt noch; Details unter „Projektstruktur“):
    ```
    src/olprep/
      quellen/        Daten beschaffen: Orthofoto, Geländemodell, OSM, Wien-Daten (+ Zwischenspeicher)
      verarbeitung/   Georeferenz, Höhenlinien, Schummerung, Symbolzuordnung
      ausgabe/        .omap, Kartenordner, ZIP; Speicher austauschbar (lokal / Cloud Storage)
      auftrag.py      Steuerung: Auftrag rein, Ergebnis raus, meldet Fortschritt
    api/              FastAPI
    web/              Website (HTML/JS, Leaflet)
    scripts/          Kommandozeile
    tests/
    documentation/
    ```
    Abhängigkeiten nur in eine Richtung: web → api → auftrag → verarbeitung/ausgabe → quellen.
18. **Ziel-Plattform Firebase (öffentlich):** Firebase Hosting (Website), Cloud Run
    (Python-Container mit API und Logik; empfohlen statt Cloud Functions wegen GDAL,
    Speicher und Laufzeit), Firestore (Auftragsstatus), Cloud Storage (ZIPs), optional
    Firebase Authentication. Erfordert den Tarif „Blaze“, Budget-Warnung einrichten.
    Grenzen von Cloud Run / Functions vor der Festlegung in der aktuellen Doku prüfen.
    Folgen für den Code:
    - **OOM-Symbolsätze und `.crt`-Tabellen mitliefern** (in der Cloud gibt es keine
      OOM-Installation). Sie stehen unter der GPL, deshalb Projektlizenz voraussichtlich GPL-3.0.
    - **OSM für eine öffentliche Website:** Die OSM-API ist als Ersatz nicht erlaubt. Overpass
      oder ein eigener Datenauszug, dazu eine Begrenzung der Kartengröße.

## Entscheidungen (2026-11-15): Kartengröße, Orthofoto, Betrieb

19. **Höchstens A3:** Der Bereich muss beim gewählten Maßstab auf ein A3-Blatt passen
    (420 × 297 mm, hoch oder quer; `PAPIER_MM` in `auftrag.py`). Ersetzt die vorläufige
    Grenze von 4 km². In der Natur: 1:4 000 → 1,68 × 1,19 km, 1:10 000 → 4,2 × 2,97 km,
    1:15 000 → 6,3 × 4,46 km, 1:20 000 → 8,4 × 5,94 km.
20. **Auflösung des Orthofotos nach Maßstab:** 1 Pixel = 0,025 mm auf dem Papier
    (`PIXEL_MM`), nie gröber als 0,5 m. 10 cm bei 1:4 000 (wie bisher), 25 cm bei 1:10 000,
    50 cm bei 1:20 000. Volles A3 = 16 800 × 11 880 Pixel bei jedem Maßstab. Kacheln werden auf
    der gröbsten Zoomstufe geladen, die (bis 10 % Toleranz) fein genug ist, und mit
    Mittelwertbildung verkleinert (`Resampling.average`), damit schmale Merkmale (Wege, Zäune,
    Kulturgrenzen) als blassere Linie erhalten bleiben. Gebäude, Wege, Zäune kommen zusätzlich
    als OSM-Vektoren. Außerhalb Wiens liefert basemap.at meist höchstens 20 cm.
21. **Gemessen (2026-11-15, volles A3):** 1:10 000 bei Waidhofen/Ybbs (4,1 × 2,8 km): 5040
    Kacheln, 151–175 s, Spitze 1,7 GB Arbeitsspeicher, ZIP 44 MB. 1:20 000 (8,1 × 5,7 km,
    ohne OSM): 4920 Kacheln, 164 s, Spitze 1,7 GB, ZIP 49 MB. Ein Aufteilen des Orthofotos ist
    nicht nötig. **Cloud Run: 4 GB** (Dateien liegen dort ebenfalls im Arbeitsspeicher).
22. **Öffentlicher Zugang** zur Website, ohne Anmeldung (erwartet: eine Handvoll Nutzer*innen).
    Schutz über die A3-Grenze und die Warteschlange (Aufträge nacheinander).
23. **Rechenzentrum `europe-west1`** (Belgien), obwohl die Nutzer*innen in Österreich sind:
    Laufzeit eines Auftrags (Minuten) überwiegt die Netzlaufzeit bei Weitem, günstigere
    Preisstufe als Frankfurt/Zürich, Weiterleitung von Firebase Hosting möglich (beim
    Einrichten in der aktuellen Doku prüfen).
24. **Quellen- und Lizenztext** (2026-11-16, Vorlage der*des Benutzer*in): `QUELLEN.txt` und
    Kartennotizen beginnen mit den Angaben zur Karte (alle Abkürzungen ausgeschrieben, z. B.
    „World Geodetic System 1984“, „Gauß-Krüger Österreich Ost … European Petroleum Survey Group“,
    „World Magnetic Model“, „Bundesamt für Eich- und Vermessungswesen“). Danach „Datenquellen:“
    mit Lizenz und Link je Quelle, die Zeilen, die auf der Karte stehen müssen, und „Keine Gewähr
    auf rechtliche Angaben!“. Nur verwendete Quellen erscheinen; die Wien-Zeile nur bei Wiener
    Daten. Gegenüber der Vorlage korrigiert: „vorplatzierte“, „Eich- und Vermessungswesen“,
    „OpenStreetMap“ (zusammen), „OpenStreetMap-Mitwirkende“ (mit Bindestrich), bei den Wiener
    Höhenlinien „Stadt Wien“ als Quelle ergänzt, Orthofoto der Stadt Wien ergänzt, Klammer beim
    Geländemodell je nach Herkunft der Höhenlinien. Details: datenquellen.md („Namensnennung“).

25. **Website** (Vorgabe 2026-11-26): Startseite mit kurzer Erklärung (Platzhalter) → Auswahl
    in Schritten, jederzeit zurück → Download-Seite → Abschlussseite (Platzhalter) → wieder zur
    Startseite. Reihenfolge: Kartenart (= Symbolsatz) vor Maßstab, damit nur passende Maßstäbe
    erscheinen; Maßstab vor Bereich, weil der Rahmen davon abhängt. Bereich (seit 2026-11-29):
    mit der Maus markieren wie mit dem Snipping Tool (Werkzeug „Bereich markieren“; mit „Karte
    verschieben“ das Gebiet suchen). Der Rahmen wächst vom Startpunkt aus und hält an der
    A3-Grenze des Maßstabs an (quer, wenn breiter als hoch, sonst hoch), höchstens 95 % des
    Blatts (Rand für Legende, Reserve für die A3-Prüfung des Servers); unter 100 m Seitenlänge
    zählt es als Klick. Funktioniert mit Maus, Stift und Finger (Pointer-Events). Hintergrund basemap.at
    (Karte/Luftbild). Höhenlinien als Auswahl (Sprint 2/2,5/5 m, sonst 2,5/5/10 m; Zählkurve jede
    4./5./10. Linie), Name mit derselben Prüfung wie der Server, OSM bei MTBO gesperrt.
    Gestaltung im Stil der Website des Österreichischen Fachverbands für Orientierungslauf (Weiß,
    Rot #e30613 als einziger Akzent, rechteckige Knöpfe, rote Linie über Überschriften), aber
    mit eigenem Namen und Zeichen, ohne Logo oder Bilder des Verbands. Titelbild (seit
    2026-11-29): braune Höhenlinien (5 m, Zählkurve 25 m) im Innviertel um 12,9657° O /
    48,0792° N, mit dem eigenen Programm aus dem BEV-Geländemodell berechnet, als SVG
    (`web/bilder/hoehenlinien.svg`). Schrift und Leaflet werden selbst ausgeliefert: keine
    Anfragen an fremde Server außer den Kartenkacheln von basemap.at. Navigation über die
    Adresse (`#kartenart` …), so funktioniert auch der Zurück-Knopf des Browsers.
    Seit 2026-11-29 außerdem: Knopf von der Startseite direkt zur Erklärungsseite; die
    Warteseite zeigt die Auftragsnummer (mit Kopieren) und hat eine eigene Adresse
    `#auftrag-<Nummer>`; „Auftrag abholen“ auf der Startseite (Eingabe der Nummer, dazu der
    letzte Auftrag dieses Browsers aus `localStorage`). Die API meldet `abrufbar_bis`
    (fertig + 1 Tag) und antwortet nach dem Löschen des ZIPs mit 410 statt eines toten Links.
    Alle Texte gegendert (Genderstern).
26. **Overpass-Ersatzserver und „Ohne OpenStreetMap erstellen“** (2026-11-29): Das Programm
    fragt der Reihe nach overpass.private.coffee (österreichischer gemeinnütziger Verein, auf
    Wunsch der*des Benutzer*in an erster Stelle), overpass-api.de und overpass.kumi.systems ab;
    je Server 60 s, zusammen 180 s (Details in datenquellen.md). Sind alle gestört, meldet der
    Status `fehlercode: "osm_nicht_erreichbar"` und die geprüften `einstellungen`; die Website
    zeigt dann den Knopf „Ohne OpenStreetMap erstellen“, der denselben Auftrag mit `osm: false`
    neu anlegt. Außerdem: „Weiter“ auf der Download-Seite rot, Fußzeile „Mithilfe von KI
    programmiert.“, Logo mit dem roten Dreieck links unten.
27. **Texte, Abschlussseite, Datenquellen** (2026-12-04): Texte der Start- und Abschlussseite
    von der*dem Benutzer*in (Quelle: `documentation/websitetexte.txt`; nur Tippfehler und
    Grammatik korrigiert), Links direkt im Text. Abschlussseite nach Skizze: links Überschrift und
    Video, rechts der Text, darunter „Zur Startseite“. Das YouTube-Video lädt erst auf Klick
    (Zwei-Klick-Lösung, `youtube-nocookie.com`, vorher keine Anfrage an YouTube); die
    Minutenangaben im Text starten das Video an der Stelle. Neuer Reiter „Datenquellen“
    (`#datenquellen`) mit derselben Tabelle wie datenquellen.md. Aufruf von `/` setzt `#start`
    in die Adresse (im Browser; ein Server-Redirect auf `/#start` würde endlos kreisen, weil der
    Teil nach `#` nie zum Server geht). „Ski“ statt „Ski-OL“. Am Handy: Äquidistanz und
    Zählkurve untereinander; Infografik der Projektübersicht mit Kachel 2.5 in Kachel 2 und
    senkrechter Klammer „Generierung .omap Datei“ rechts neben 2, 2.5 und 3.

## Ablauf auf der Website (Vorgabe 2026-11-02)

Die*der Benutzer*in stellt möglichst viel selbst ein, damit das Programm für viele
verschiedene Karten taugt. Aus den Einstellungen entscheidet das Programm selbst,
welche Daten es verwendet (z. B. fertige Höhenlinien oder selbst gerechnete).

| Schritt | Eingabe | Kommandozeile (heute / geplant) |
|---|---|---|
| 1 | Bereich auswählen | `--bbox W S O N` ✅ |
| 2 | Symbolsatz (wie beim Anlegen einer neuen Karte in OOM) | `--symbolsatz` ✅ |
| 3 | Maßstab | `--scale` ✅ |
| 4 | Äquidistanz (Abstand der Höhenlinien) | `--aequidistanz` ✅ |
| 5 | Zählkurvenabstand | `--zaehlkurve` ✅ |
| 6 | weitere Einstellungen, die sich später ergeben: OSM ja/nein | `--kein-osm` ✅ |
| – | Download des fertigen Kartenordners (ZIP) | `output/<name>.zip` ✅, API `…/ergebnis` ✅ |

**Größe des Bereichs (seit 2026-11-15, Entscheidung 19):** höchstens A3 beim gewählten
Maßstab. Die Website soll deshalb beim Aufziehen des Bereichs einen A3-Rahmen für den
gewählten Maßstab anzeigen (hoch oder quer).

**Symbolsatz und Maßstab hängen zusammen:** OOM liefert jeden Symbolsatz nur für
bestimmte Maßstäbe mit (Stand OOM 0.9.6):

| Symbolsatz | Maßstäbe |
|---|---|
| ISSprOM 2019 (Sprint) | 4000 |
| ISOM 2017-2 (Wald) | 10000, 15000 |
| ISMTBOM (Mountainbike-OL) | 5000, 7500, 10000, 15000, 20000 |
| ISSkiOM 2019 (Ski) | 5000, 7500, 10000, 12500, 15000 |

`Course_Design` (Bahnlegung) wird nicht angeboten. Die Website zeigt nach der Wahl des
Symbolsatzes nur die passenden Maßstäbe an.

**Für Schritt 6 entschieden (2026-11-02):** Die Schummerung kommt immer mit, ohne
Einstellung. Nordlinien gibt es nicht (Entscheidung 14). Kein Orthofoto-Jahrgang zum
Auswählen, es wird immer der neueste genommen. OSM-Einzelbäume bleiben drin (lassen sich
in OOM gesammelt löschen).

Details zum Dateiformat: [omap-format.md](omap-format.md)
Details zu den Datenquellen: [datenquellen.md](datenquellen.md)

## Fachliche Vorgaben (IOF-Spezifikationen in `data/spec`)

Die PDFs (ISSprOM 2019-2, Best Practices Sprint 2025, Ankündigung ISSprOM 2031)
beschreiben den Karteninhalt, nicht das Dateiformat. Für die Automatisierung relevant:

- Sprint: Maßstab 1:4000 (Vergrößerung 1:3000), **Äquidistanz 2 m oder 2,5 m**
  (5 m nur in steilem Gelände). Wald (ISOM): üblicherweise 5 m.
- Karte nach **magnetisch Nord** ausgerichtet; Nordlinien (Symbol 601) im
  Abstand von 30 mm auf Papier (Sprint = 120 m). Zeichnet die*der Benutzer*in selbst mit dem
  Nordlinien-Raster von OOM (Entscheidung 14).
- Mindestgrößen und Generalisierungsregeln (Best Practices) → später für das
  Aufbereiten der OSM-Daten nützlich.
- ISOM wird gerade überarbeitet (Entwurf Herbst 2026), ISSprOM 2031 folgt. Die
  Symbolsätze sollten deshalb austauschbar bleiben.

## Projektstruktur (Stand 2026-11-15)

```
CLAUDE.md           Arbeitsregeln für Claude (Sprache, Lab Notebook, OOM-Dateien)
LICENSE             GPL-3.0
.gitignore, .gitattributes   was nicht ins Repository kommt; Zeilenenden LF
documentation/      project.md (diese Datei), omap-format.md, datenquellen.md,
                    unterhaltung.md (Lab Notebook), websitetexte.txt (Texte der
                    Website von der*dem Benutzer*in); wird nicht veröffentlicht
web/                von Firebase Hosting veröffentlicht (seit 2026-11-26):
  index.html, style.css, app.js   Website (Auswahl in Schritten, Fortschritt, Download)
  projektuebersicht.html          Projektseite (Infografik, Links, Checkliste; bis 2026-11-26
                                  unter documentation/; nicht auf claude.ai veröffentlichen)
  vendor/leaflet/   Leaflet 1.9.4 (BSD-2-Clause), selbst ausgeliefert
  fonts/            Schrift Manrope (SIL Open Font License), selbst ausgeliefert
  bilder/           Titelbild hoehenlinien.svg: eigene Höhenlinien aus dem BEV-Geländemodell (CC BY 4.0)
data/               Eingangs- und Referenzdaten (nicht vom Programm erzeugt)
  ocad_vergleich/   OCAD-Symboltabellen und -Vergleiche aus dem Feedback (nicht im Repository)
  spec/             IOF-Spezifikationen (PDF)
  Orthofoto_Wien_Stadion/   Test-Orthofoto Stadt Wien (JPG + .jgw, EPSG:31256)
  referenz_georef.omap      in OOM erstellte Referenz
  test_stadion_roundtrip.omap  unsere Testdatei, in OOM gespeichert
src/olprep/         Python-Paket in Schichten (seit 2026-11-15, Entscheidung 17):
  ressourcen.py     OOM-Symbolsätze und .crt-Tabellen (Ort, Maßstäbe), von allen Schichten genutzt
  oom_symbolsaetze/ mitgelieferte Kopien aus OOM 0.9.6 (GPL-3.0): Symbolsätze je Maßstab, OSM-*.crt
  quellen/          Daten beschaffen: orthofoto.py (Kacheldienste), gelaende.py (BEV-DGM),
                    wien.py (WFS: Höhenlinien; Stadtgrenze als Datei), osm.py (Overpass / OSM-API),
                    netz.py (User-Agent, Zwischenspeicher)
  verarbeitung/     georef.py (Georeferenzierung, GK-Streifen), hoehenlinien.py (Wien oder
                    selbst berechnet), schummerung.py, osm.py (Regeln, OSM → OL-Symbole)
  ausgabe/          omap.py (.omap schreiben), bilder.py (JPG + .jgw),
                    kartenordner.py (Text für QUELLEN.txt, ZIP)
  auftrag.py        Auftrag (Einstellungen + Prüfung) und ausfuehren() mit Fortschritt
                    Abhängigkeiten nur auftrag → verarbeitung/ausgabe → quellen;
                    tests/test_schichten.py prüft das.
api/                HTTP-API (FastAPI): main.py (Adressen, Datenmodelle = OpenAPI-Doku),
                    auftraege.py (lokal: Warteschlange, Status, Ergebnis), cloud.py (Cloud:
                    Firestore, Cloud Run Jobs, Cloud Storage), job.py (Einstieg des Cloud Run Jobs);
                    nutzt olprep.auftrag
deploy/             einstellungen.ps1, einrichten.ps1 (einmalig), hochladen.ps1 (je Version)
Dockerfile, requirements-cloud.txt, .gcloudignore   Container für Cloud Run (feste Versionen)
firebase.json, .firebaserc, firestore.rules          Firebase Hosting und Firestore-Regeln
scripts/            make_map.py (Kommandozeilenprogramm), make_testfile.py (Formattest)
tests/              pytest-Tests; referenz/stadion.json = Zusammenfassung der Referenzkarte,
                    referenz/stadion_osm.json.gz = gespeicherter OSM-Download dafür
pytest.ini, requirements-dev.txt   Testeinstellungen; Pakete zum Entwickeln (pytest, pyflakes)
output/             erzeugte Ergebnisordner, je Karte: <name>.omap, QUELLEN.txt und
                    daten/ mit orthofoto.jpg + .jgw, schummerung.jpg + .jgw, osm.json;
                    daneben <name>.zip mit dem ganzen Ordner (seit 2026-11-15)
                    (nur output/test_stadion/ hat noch die alte Form mit templates/)
cache/              heruntergeladene Kacheln (wird wiederverwendet, darf gelöscht werden)
```

Die Ordner sind normal verschachtelt (z. B. `output` → `test_stadion` → `templates`).
VS Code zeigt Ordner mit nur einem Unterordner zusammengefasst als
`output\test_stadion` an (Einstellung `explorer.compactFolders`).

## Wiedereinstieg

**Speicherorte:**
- bis 2026-10-31: auf dem alten Laptop
- 2026-11-01 bis 2026-11-10: im OneDrive-Ordner der Schule
- ab 2026-11-10: `C:\Users\<Benutzer>\Documents\OL-Karten-prep` (**außerhalb von OneDrive**, weil
  sich Git und OneDrive schlecht vertragen; der Ordner „Dokumente“ wird auf diesem Laptop
  nicht von OneDrive synchronisiert, geprüft 2026-11-10).

**Nach dem Umzug:**
1. `.venv` neu anlegen (siehe „Neu aufsetzen“ unten). Eine verschobene `.venv` funktioniert
   oft nur halb, weil manche Startdateien den alten Pfad enthalten.
2. Claude Code im neuen Ordner starten. Die Arbeitsregeln für Claude stehen in `CLAUDE.md`
   im Projektordner und ziehen deshalb mit um. Claudes automatisches Gedächtnis ist dagegen
   an den alten Pfad gebunden.
3. Testlauf: `.\.venv\Scripts\python.exe scripts\make_testfile.py`.

```powershell
# Karte erzeugen: Name, Bereich West Süd Ost Nord (Grad, WGS84), Maßstab,
# optional --symbolsatz, --aequidistanz, --zaehlkurve, --kein-osm (Hilfe: --help)
# Vorher prüfen, dass die Karte nicht in OOM offen ist (der Ordner wird überschrieben).
.\.venv\Scripts\python.exe scripts\make_map.py stadion --bbox 16.415 48.203 16.427 48.211 --scale 4000
.\.venv\Scripts\python.exe scripts\make_map.py stadion_2m --bbox 16.415 48.203 16.427 48.211 --scale 4000 --aequidistanz 2 --zaehlkurve 10
.\.venv\Scripts\python.exe scripts\make_map.py waidhofen_ybbs --bbox 14.765 47.955 14.781 47.965 --scale 10000
.\.venv\Scripts\python.exe scripts\make_map.py innsbruck_hungerburg --bbox 11.385 47.284 11.405 47.296 --scale 10000

.\.venv\Scripts\python.exe scripts\make_testfile.py   # Formattest: output\test_stadion\test_stadion.omap
```

**Website lokal testen:** API starten (siehe unten) und <http://127.0.0.1:8000/> öffnen. Der
lokale Server liefert `web/` mit aus, Website und API haben so dieselbe Adresse wie auf
Firebase. Die Projektübersicht lässt sich auch direkt öffnen:
`web\projektuebersicht.html` (Doppelklick).

**API lokal starten** (Ergebnisse unter `output\api\<Auftragsnummer>\`):

```powershell
.\.venv\Scripts\python.exe -m uvicorn api.main:app --reload
# Doku zum Ausprobieren: http://127.0.0.1:8000/api/docs   Beenden: Strg+C
$job = Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/v1/auftraege -ContentType "application/json" `
  -Body '{"name":"stadion","bbox":[16.415,48.203,16.427,48.211],"massstab":4000}'
Invoke-RestMethod http://127.0.0.1:8000/api/v1/auftraege/$($job.id)          # Status, Fortschritt
Invoke-WebRequest http://127.0.0.1:8000/api/v1/auftraege/$($job.id)/ergebnis -OutFile stadion.zip
```

**Neu aufsetzen** (nötig auf jedem neuen Rechner, denn eine `.venv` ist an den Pfad
des Python-Interpreters gebunden und lässt sich nicht kopieren):

```powershell
winget install --id Python.Python.3.12 --scope user     # falls kein Python installiert ist
Remove-Item -Recurse -Force .venv
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt   # Programm + pytest
```

**Werkzeuge für Firebase** (installiert 2026-11-15: Node.js 26.13.1, Firebase-CLI 15.36.0,
Google Cloud SDK 593.0.0; Installation fragt nach Administrator-Bestätigung):

```powershell
winget install --id OpenJS.NodeJS.LTS -e
winget install --id Google.CloudSDK -e
npm install -g firebase-tools          # nach Neustart von VS Code, damit node/npm im Pfad sind
firebase login                         # Anmeldung im Browser
gcloud auth login
```

**Betrieb in der Cloud** (seit 2026-11-15, Projekt `ol-karten-prep`, Region `europe-west1`):

- Öffentliche Adresse: <https://ol-karten-prep.web.app> (Website), Projektübersicht unter
  `/projektuebersicht.html`, API unter `/api/v1/…`, Doku zum Ausprobieren unter
  <https://ol-karten-prep.web.app/api/docs>.
- **Aufbau:**
  - *Firebase Hosting* liefert den Ordner `web/` aus (Website und Projektübersicht; `*.md` und
    Office-Dateien ausgeschlossen, `firebase.json`; bis 2026-11-26 war es `documentation/`) und
    leitet `/api/**` an den Cloud-Run-Service `olprep-api` weiter.
  - *Service `olprep-api`* (1 GB, 0–2 Instanzen, öffentlich): nimmt Aufträge an, speichert sie
    in Firestore (Sammlung `auftraege`) und startet je Auftrag eine Ausführung des Jobs mit
    `AUFTRAG_ID`. Höchstens 3 Aufträge gleichzeitig (sonst 429). Download = Weiterleitung (307)
    auf einen 1 Stunde gültigen, signierten Link in Cloud Storage; nach dem Löschen des ZIPs
    410. Der Status enthält `abrufbar_bis`, `fehlercode` und die geprüften `einstellungen`
    (damit lässt sich ein Auftrag z. B. ohne OSM neu anlegen).
  - *Job `olprep-auftrag`* (4 GB, 2 CPU, höchstens 30 min, keine Wiederholung): baut die Karte
    in `/tmp`, meldet den Fortschritt an Firestore, lädt das ZIP nach
    `gs://ol-karten-prep-ergebnisse/<id>/<name>.zip`.
  - *Cloud Storage* `ol-karten-prep-ergebnisse`: privat, ZIPs werden nach 1 Tag gelöscht.
  - *Firestore* (Native, `europe-west1`): nur der Server greift zu, Zugriff aus dem Browser
    ist per Regeln gesperrt (`firestore.rules`).
  - Dienstkonto `olprep-runner` für Service und Job, mit nur den nötigen Rechten
    (Firestore-Benutzer, Objekt-Admin am Bucket, Job starten, eigene Signatur für die Links).
- **Unterschiede zu lokal:** OSM nur über Overpass (`OLPREP_OSM_API_ERSATZ=0`; drei Server der
  Reihe nach, siehe datenquellen.md), Kachel-Cache in
  `/tmp`, Fehlermeldungen ohne interne Details. Container mit fest eingestellten Versionen
  (`requirements-cloud.txt`), OOM-Symbolsätze aus `src/olprep/oom_symbolsaetze/`.
- **Einmal eingerichtet** mit `deploy\einrichten.ps1` (Dienste, Firestore, Bucket, Image-Ablage,
  Dienstkonto). **Neue Version hochladen** (nach den Tests und einem Commit; das Image trägt die
  Commit-Kennung):

  ```powershell
  powershell -ExecutionPolicy Bypass -File deploy\hochladen.ps1
  ```

- **Getestet 2026-11-15** über die öffentliche Adresse: Stadion 1:4 000 in 72 s, ZIP mit
  derselben Orthofoto-Datei wie lokal; ungültige Eingabe → 422; `*.md` und `*.pptx` nicht
  abrufbar. **2026-11-29:** Website durchgeklickt (Bereich markieren, Abholen per Nummer),
  Stadion mit OSM in 161 s (Ersatzserver griff), ohne OSM in 78 s.
  **2026-12-04:** Version `eacccc9` online durchgeklickt (Texte, Abschlussseite mit Video,
  Datenquellen, `#start`, Handy-Ansichten), keine JavaScript-Fehler.
- Steht hinter der Image-Kennung `-lokal`, gab es beim Bauen nicht committete Änderungen an
  versionierten Dateien (nicht versionierte Dateien zählen seit 2026-11-29 nicht mehr).
- **Logs:** Google Cloud Console → Cloud Run → `olprep-api` bzw. `olprep-auftrag` → Logs.

**Tests** (pytest, Einstellungen in `pytest.ini`, Stand 2026-11-15: pytest 9.2.0):

```powershell
.\.venv\Scripts\python.exe -m pytest            # 107 schnelle Tests ohne Internet, ca. 10 s
.\.venv\Scripts\python.exe -m pytest -m netz    # Referenzkarte, mit Internet, 15 s bis 1 min
.\.venv\Scripts\python.exe -m pyflakes src scripts tests   # ungenutzte Importe u. Ä.
```

- Schnelle Tests: GK-Streifen, Gitterkorrektur und Deklination gegen die von OOM gespeicherten
  Dateien in `data/`, `.omap` schreiben und zurücklesen, OSM-Regeln und Symbolzuordnung,
  Prüfung der Eingaben. Tests, die die OOM-Symbolsätze brauchen, werden ohne OOM übersprungen.
- Referenzkarte (`tests/test_referenzkarte.py`): erzeugt `stadion` (1:4000) in einem
  temporären Ordner mit festem Datum 2026-11-15 (die Deklination dreht sonst alle
  Papierkoordinaten) und vergleicht mit `tests/referenz/stadion.json` (Dateien,
  Georeferenz, Vorlagen, Bildgrößen, Objekte je Symbol und Prüfsummen der Koordinaten).
  OSM kommt dabei aus einem gespeicherten Overpass-Download (`tests/referenz/stadion_osm.json.gz`,
  2026-11-15), weil sich OSM laufend ändert und der Ersatzweg über die OSM-API dieselben
  Objekte in anderer Form liefert. Orthofoto, Geländemodell und Wiener Höhenlinien werden
  geladen (Kacheln aus `cache/`, dann ca. 15 s). Die Referenz stammt vom Code vor dem
  Umbau 5b; der umgebaute Code ergibt exakt dieselbe Karte.
  Nur nach größeren Umbauschritten laufen lassen. Neue Referenz nur bei gewollter Änderung:
  `$env:OLPREP_REFERENZ_NEU = "1"` setzen, Test laufen lassen, Variable wieder löschen.

Stand 2026-11-02: Python 3.12.10, lxml 6.1.3, pyproj 3.8.0 (PROJ 9.8.1), pygeomag 1.1.0,
rasterio 1.5.2 (GDAL 3.12.2), requests 2.34.2, shapely 2.2.0, contourpy 1.4.0, scipy 1.18.1
(für den OSM-Import kamen keine neuen Pakete dazu).
OOM 0.9.6 liegt unter `C:\Program Files\OpenOrienteering Mapper 0.9.6` (sonst
Umgebungsvariable `OOM_SYMBOL_SETS` setzen).

Erwartete Ausgabe: Grid-Faktor 1.000005; Deklination/Grivation hängen vom Tag ab
(Deklination wird für das aktuelle Datum berechnet, steigt in Wien um ca. 0,1°/Jahr):
am 2026-10-29 5.38°/5.32°, ab 2026-11-01 5.39°/5.33°. Die Datei öffnet in OOM 0.9.6
ohne Warnung, der Kreis liegt mittig ums Stadion (bestätigt 2026-10-29).

## Stand und nächste Schritte (2026-11-29)

**Fertig und in OOM bestätigt:** Phasen 1–4. Das Kommandozeilenprogramm erzeugt für einen
Bereich in ganz Österreich (höchstens A3 beim gewählten Maßstab) einen Kartenordner mit
Georeferenzierung und Deklination, Orthofoto (Auflösung nach Maßstab, Entscheidung 20),
Höhenlinien und Zählkurven (Wien fertig, sonst aus dem BEV-DGM), Schummerung, OSM-Objekten
mit Symbolzuordnung und Tags sowie Quellen- und Lizenzhinweisen (Kartennotizen und
`QUELLEN.txt`), dazu ein ZIP des Ordners.

**Fertig seit 2026-11-15 (Phase 5):** Code in Schichten mit 88 schnellen Tests und einem
Referenzkarten-Test, Auftrag mit Prüfung und Fortschritt, lokale API, öffentliches
GitHub-Repository. Orthofoto-Auflösung nach Maßstab von der*dem Benutzer*in bestätigt („passt so“).

**Online seit 2026-11-15/29:** Programm auf Firebase / Cloud Run, Website unter
<https://ol-karten-prep.web.app> mit Auswahl in Schritten, Bereich mit der Maus markieren,
Auftragsnummer zum Abholen, Overpass-Ersatzservern und „Ohne OpenStreetMap erstellen“
(Entscheidungen 25 und 26). Zuletzt online getestet am 2026-11-29: Stadion 1:4 000 mit OSM in
161 s (private.coffee hing, overpass-api.de lieferte). 107 schnelle Tests.

**Ganz Österreich (getestet 2026-11-02):** Orthofoto (basemap.at), Geländemodell (BEV) und
OSM decken ganz Österreich ab, die Wahl des GK-Streifens ebenso. Testkarte
`innsbruck_hungerburg` (Tirol, 1:10000): Streifen M28 (EPSG:31254) automatisch gewählt,
Höhenlinien 602–1362 m passen zur Nordkette, 970 OSM-Objekte. Wien-spezifisch sind nur die
Extras (10-cm-Orthofoto, fertige Höhenlinien).

**Testkarten** in `output/`: `stadion` (Wien, 1:4000), `stadion_2m` (Wien, fertige
Höhenlinien 2 m), `waidhofen_ybbs` (NÖ West, M31, 1:10000), `innsbruck_hungerburg` (Tirol,
M28, 1:10000), `test_stadion` (Formattest von Phase 1). Seit 2026-11-15 zusätzlich
`wald_a3_10000` (Waidhofen, volles A3 bei 1:10 000, 25 cm), `mtbo_a3_20000` (volles A3 bei
1:20 000, 50 cm, ohne OSM), `vergleich_wien_10cm` / `vergleich_wien_25cm` (Schwarzenbergpark,
1 × 1 km, Vergleich der Auflösungen) und `api/` (Ergebnisse der lokalen API). Die älteren
Testkarten stammen noch aus der Zeit vor der Auflösung nach Maßstab.

**Schritte (Stand 2026-11-29):**
1. ✅ Projektordner aus OneDrive verschoben, `.venv` neu angelegt, Testlauf ok (2026-11-10).
2. ✅ Git 2.56.0 und GitHub-CLI 2.103.3 installiert (`winget install --id Git.Git`,
   `winget install --id GitHub.cli`, 2026-11-10), Anmeldung als `retofritze` (2026-11-14).
3. ✅ Anonyme GitHub-Adresse für die Commits, Lizenz GPL-3.0 (2026-11-14).
4. ✅ `.gitignore` erweitert, `.gitattributes` (LF), erster Commit, Push nach GitHub (2026-11-14).
5. Code in die Schichten aus Entscheidung 17 umbauen (Verhalten unverändert, mit Tests absichern).
   ✅ 5a Tests (2026-11-15), siehe „Tests“ unter Wiedereinstieg. ✅ 5b Module in
   `quellen/`, `verarbeitung/`, `ausgabe/` aufgeteilt (2026-11-15, Ergebnis unverändert).
   ✅ 5c `auftrag.py` (2026-11-15): `Auftrag` mit den Feldern des API-Entwurfs und
   `geprueft()` (Name, Bereich in Österreich, Fläche, Symbolsatz/Maßstab, Äquidistanz,
   Zählkurve; Standardwerte werden eingesetzt), `ausfuehren()` meldet Schritt + Prozent und
   schreibt zusätzlich `<name>.zip`. Ersetzt `build.py`; Karte unverändert (Referenztest).
6. ✅ **API lokal** (2026-11-15, FastAPI 0.163, uvicorn 0.54), wie im Entwurf der
   Projektübersicht: `GET /api/v1/symbolsaetze`, `POST /api/v1/auftraege` (202),
   `GET /api/v1/auftraege/{id}`, `GET /api/v1/auftraege/{id}/ergebnis` (ZIP; 409 solange nicht
   fertig). Fehler immer als `{"fehler": "…"}` (404, 409, 422), JSON mit `charset=utf-8`
   (sonst falsche Umlaute in Windows PowerShell 5.1). Aufträge laufen **nacheinander** in
   einem Hintergrund-Thread (wartende zeigen „wartend“); Status im Arbeitsspeicher (geht beim
   Neustart verloren), Ergebnisse in `output/api/<id>/`. 13 API-Tests mit Ersatz-Ablauf ohne
   Download; ein echter Auftrag über den Server getestet (Stadion, 62 s, davon 48 s Overpass).
   Seit 2026-11-15 außerdem A3-Grenze und Orthofoto-Auflösung nach Maßstab (Entscheidungen 19–21).
7. ✅ **Firebase / Cloud Run** (2026-11-15; von der*dem Benutzer*in vor die Website gezogen): online unter
   <https://ol-karten-prep.web.app>, Aufbau unter „Betrieb in der Cloud“. Geprüft in der
   aktuellen Doku: Firebase Hosting bricht weitergeleitete Anfragen nach 60 s ab (`europe-west1`
   ist eine empfohlene Region), Cloud Run Jobs laufen bis 168 h und lassen sich mit eigenen
   Umgebungsvariablen starten (Recht `run.jobs.runWithOverrides`). Zwei Fehler beim ersten
   Hochladen behoben: fehlende Systembibliothek `libexpat` für rasterio (der Build prüft jetzt
   die Importe) und das Lesen der Job-Beschreibung (`run.jobs.get`) ohne Berechtigung.
8. ✅ **Website** (2026-11-26) in `web/`, Entscheidung 25. Lokal durchgeklickt bis zum Download
   (Stadion, A3 quer 1:4 000, ZIP 41 MB), keine JavaScript-Fehler, auch am Handy ohne
   waagrechtes Scrollen. Online seit 2026-11-29 unter <https://ol-karten-prep.web.app>
   (Freigabe durch die*den Benutzer*in). Offen: Texte für Start- und Abschlussseite
   (Platzhalter, schreibt die*der Benutzer*in). Lizenzhinweis: Die Downloadseite verweist auf
   `QUELLEN.txt`.
9. **Service-Log** (Vorgabe 2026-11-15): bei jedem Aufruf die Caller-ID (z. B. IP-Adresse), den
   Maßstab und alle anderen Angaben aus dem API-Aufruf speichern; Auswertung später.
   Datenschutz beachten: Eine IP-Adresse ist nach DSGVO ein personenbezogenes Datum. Vorher
   festlegen: Zweck, Aufbewahrungsdauer (z. B. 30 Tage, danach löschen oder IP kürzen) und ein
   Hinweis auf der Website (Datenschutzerklärung).
10. ✅ **Lizenztext geändert** (2026-11-16): Text in `QUELLEN.txt` und in den Kartennotizen
    nach der Vorlage der*des Benutzer*in, siehe Entscheidung 24 und datenquellen.md
    („Namensnennung“).
11. ✅ **Website erweitert und online** (2026-11-29): Titelbild mit Höhenlinien, Bereich mit
    der Maus markieren, Auftragsnummer und „Auftrag abholen“, Knopf von der Startseite zur
    Erklärung, Overpass-Ersatzserver, „Ohne OpenStreetMap erstellen“, gegenderte Texte
    (Entscheidungen 25, 26).

**Als Nächstes offen:**
- Service-Log (Schritt 9), vorher Datenschutz klären.
- Feedback aus der OL-Community einholen, dokumentieren und ggf. einarbeiten (Checkliste der
  Projektübersicht). Erstes Feedback am 2026-12-04, siehe unten.

### Feedback aus der OL-Community (2026-12-04)

Vier Punkte, Einschätzung und Vorschlag (noch nicht umgesetzt, Reihenfolge mit der*dem
Benutzer*in abzustimmen):

1. **Farben/Symbole „nicht richtig definiert“.** *Stand 2026-12-05:* Vergleich mit
   `scripts/symbole_vergleichen.py` (Bericht in `output/symbolvergleich/`, nur lokal). Ergebnis:
   (a) OCAD vergleicht Farben nach Position in der Liste, daher scheinbar fast alle Farben
   „bearbeitet“; (b) viele Unterschiede sind andere Nummerierung der Untersymbole oder Symbole
   nur in einem Satz; (c) **die OOM-0.9.6-Sätze sind älter als die IOF-Revision 6 (Jänner
   2024)**, die OCAD-Referenz folgt ihr – Maß- und Farbänderungen der Revision 6 mit
   `scripts/symbolsaetze_rev6.py` eingetragen (Liste in `src/olprep/oom_symbolsaetze/LIESMICH.md`);
   (d) die Referenz verwendet eine andere Farbpalette als die IOF-Norm (z. B. Braun 25/75/100/0
   statt 0/56/100/18, Grün 80/0/100/0 statt 76/0/91/0; laut BOF „OCAD base colours“), die
   OOM-Werte entsprechen der Norm. **Entscheidung 2026-12-05: bei den IOF-Normwerten bleiben.**
   *Stand 2026-12-05 (Nachmittag):* Neue und umnummerierte Symbole der Revision 6 ergänzt (ISOM
   105.1/105.2, 203.1/203.2, 715; ISSprOM 105.1/105.2, 533, 715) und geprüft – Maße aus den
   Normzeichnungen im IOF-Wiki, abgeglichen mit den OCAD-Tabellen: keine sichtbaren Unterschiede
   mehr. Bei der Prüfung zeigte sich, dass auch ältere IOF-Korrekturen (2020–2022) fehlten; die
   einfachen sind mit umgesetzt (u. a. ISOM 513.1/513.2, 415, 601, 709, Gebäude 50 %; ISSprOM
   505, 521, 709). Fehler der ersten Runde behoben: Die Grauwerte (214 Fels) hängen in diesen
   Sätzen am Rasteranteil der Schmuckfarbe, nicht am CMYK-Wert. Liste und noch offene größere
   Umbauten (ISSprOM 410/411, 512; ISOM 416; ISMTBOM, ISSkiOM) in
   `src/olprep/oom_symbolsaetze/LIESMICH.md`; Musterkarten zum Prüfen in OOM:
   `scripts/symbolmuster.py`. Test: Jeder Code der `.crt`-Tabellen muss im Symbolsatz vorkommen.
   *Nachtrag:* Der Stand von Commit `001342e` ließ OOM beim Öffnen abstürzen (eingefügte Symbole
   hatten IDs am Ende statt in Dateireihenfolge, siehe `omap-format.md`). Behoben, mit Test; alle
   Sätze und Musterkarten in OOM geöffnet und per Screenshot geprüft.
   Fragen an die Person mit dem Feedback werden lokal in `data/ocad_vergleich/` gesammelt (nicht
   im Repository). Aktuelle Sätze im OOM-Format gibt es von British Orienteering (v6.3, ohne
   Lizenzangabe, mit britischen Zusätzen) – nicht verwendet.
   Ursprüngliche Einschätzung: Grundlage: OCAD-Vergleiche einer nach OCD
   umgewandelten Karte des Programms mit einer OCAD-Referenzkarte (Wald 1:10 000 und Sprint)
   und die OCAD-Symboldefinitionen als Tabellen, abgelegt in `data/ocad_vergleich/` (nicht im
   Repository: fremde Definitionen, Pfade mit Benutzernamen). Über 300 Unterschiede je Vergleich.
   Ein Teil sind Folgen der Umwandlung `.omap` → `.ocd` (z. B. Strichlänge 6 mm bei
   durchgezogenen Linien, andere Reihenfolge der Farben, „Registration black“ als Füllfarbe bei
   Mustern), ein Teil Unterschiede zwischen den OOM- und den OCAD-Symbolsätzen, manche könnten
   echte Fehler sein (z. B. 104 Böschung: Strichbreite 0,27 statt 0,38 mm). Vorschlag: ein
   Vergleichsskript OOM-Symbolsatz ↔ OCAD-Tabelle, Einordnung jedes Unterschieds (sichtbar /
   nur Umwandlung / andere Version), sichtbare Unterschiede gegen die IOF-Norm (`data/spec`)
   prüfen und in den mitgelieferten Symbolsätzen (`src/olprep/oom_symbolsaetze/`, GPL)
   korrigieren. Aufwand mittel.
2. **Mehrzweckkarte Wien statt OSM** (vor allem für Sprint). *Stand 2026-12-07: erste Version
   lokal fertig.* Der Kartendienst der Stadt ist weiter kaputt, daher GeoPackage-Download (ganz
   Wien, 1,6 GB, siehe `datenquellen.md`). Neu: `quellen/wien_fmzk.py` (Lesen mit sqlite3,
   Kreisbögen umrechnen), `verarbeitung/fmzk.py` (Zuordnung `F_KLASSE` → ISSprOM/ISOM, gleiche
   Flächen zusammengefasst, Mauern als Mittellinie), in `auftrag.py`, wenn der Bereich ganz in
   Wien liegt und die Datei vorhanden ist; OSM liefert dann nur noch Wege, Punkte und Details
   (`fmzk.OSM_ERSETZT`). Stadion 1:4 000: 1284 FMZK-Objekte, Karte in 47 s. Offen: Datei in die
   Cloud bringen; Zuordnung mit der OL-Community abstimmen (Mauern passierbar/unpassierbar,
   Höfe, Baustellen, Gleiskörper); Stiegen als Treppensymbol. Ursprünglicher Text: Die Flächen-Mehrzweckkarte (FMZK)
   ist über dieselbe WFS-Schnittstelle wie die Wiener Höhenlinien abrufbar: Ebenen
   `FMZKGEBOGD` (Gebäude), `FMZKBKMOGD` (Bauwerke), `FMZKMAUOGD` (Mauern), `FMZKVERKEHR1/2OGD`,
   `FMZKGRUEN1/2OGD`, `FMZKGEWOGD`; Attribute siehe
   <https://www.wien.gv.at/pdf/ma41/fmzk-attribute-wertebereiche.pdf>. Am 2026-12-04 lieferten
   alle FMZK-Ebenen einen Fehler am Server der Stadt (ORA-04063, Datenbankansicht defekt).
   Vorschlag: neue Quelle für Wien mit Zuordnung der FMZK-Klassen zu ISSprOM/ISOM, OSM nur noch
   für das, was in der FMZK fehlt. Aufwand mittel bis groß. Lizenz CC BY 4.0 (Stadt Wien).
3. **Kataster (BEV) außerhalb Wiens.** Laut BEV CC BY 4.0. Downloads je Bundesland
   (GeoPackage/Shapefile, groß), dazu ein INSPIRE-WFS-Downloaddienst des BEV. Zu prüfen: ob der
   WFS Gebäude und Nutzungen für einen Bereich liefert. Wenn ja, Einbau ähnlich wie bei Wien;
   wenn nur ganze Bundesländer, Aufbereitung in eigenen Speicher nötig (größerer Aufwand).
   Hinweis: Der Kataster enthält Benützungsarten (Gebäude, Wald, Acker …), keine
   Flächenwidmungen; diese sind Daten der Länder.
4. **`.ocd` statt `.omap`.** Ohne OCAD möglich: Das Format ist in OpenOrienteering Mapper (GPL)
   umgesetzt, OOM exportiert OCD 8–12. Zwei Wege: (a) eigener OCD-Schreiber mit den
   OOM-Symbolen (ähnliche Verluste wie der OOM-Export), (b) OCD mit einem OCAD-Symbolsatz als
   Vorlage schreiben (Symbole und Farben unverändert aus der Vorlage, nur Objekte,
   Georeferenz und Vorlagen-Bilder dazu) – kein Umwandlungsverlust. Für (b) braucht es eine
   OCAD-Vorlage; OCADs Symbolsätze dürfen wir ohne Erlaubnis nicht öffentlich ausliefern. Größter
   Aufwand der vier Punkte.

### Server-Monitoring (2026-12-08 bis 2027-01-06)

**Online seit 2026-12-08, 14:09 Wiener Zeit** (Version `42832d7`, Zeitplan `olprep-monitoring`
eingerichtet; Aufrufe ohne gültiges Token werden mit 403 abgelehnt, geprüft).

Zweck: entscheiden, wie die Flächen-Mehrzweckkarte (1,6 GB) und andere Daten in die Cloud
kommen (Kacheln in Cloud Storage, im Image oder jedes Mal laden) und wie verlässlich die
fremden Server sind. Vorgaben der*des Benutzer*in: Prüfung alle 15 Minuten, bis 6. Jänner
2027, Seite öffentlich, aber von der Startseite nur über zwei Klicks erreichbar (Website →
Projektübersicht → Link bei GitHub und API).

- `api/monitoring.py`: 13 Dienste (Orthofoto Wien, Höhenlinien und Stadtgrenze Wien,
  FMZK als WFS und als Download, basemap.at, BEV-DGM, drei Overpass-Server, OSM-API, eigene
  Website und API). Jede Prüfung ist eine kleine Anfrage wie im Programm; erreichbar heißt:
  auch der **Inhalt** stimmt (die Wiener WFS-Ebenen und zwei Overpass-Server antworteten am
  2026-12-08 mit „200 OK“ und einer Fehlermeldung im Inhalt). Langsamer als 10 s = gelb.
- Cloud Scheduler `olprep-monitoring` (`deploy/monitoring.ps1`) ruft alle 15 Minuten
  `POST /api/v1/intern/pruefen` auf. Der Endpunkt nimmt nur ein OIDC-Token des Dienstkontos mit
  der Audienz `ol-karten-prep-monitoring` an; nach dem 6. Jänner prüft er nichts mehr. Nach Ende:
  `deploy\monitoring.ps1 -Loeschen`.
- Speicherung: Firestore-Sammlung `monitoring`, ein Dokument pro UTC-Tag mit allen Messungen.
  `GET /api/v1/verfuegbarkeit` fasst pro Stunde zusammen (höchstens alle 5 Minuten neu
  gerechnet, Firebase-CDN hält die Antwort 5 Minuten).
- Seite `web/verfuegbarkeit.html` (eigenständig, ohne fremde Bibliotheken): je Dienst ein
  Stundenbalken, Verfügbarkeit 24 h und gesamt, Median der Antwortzeit, letzter Fehler.
- Kosten: erwartet 0 € (Scheduler: 3 Zeitpläne frei; Cloud Run, Firestore im freien
  Kontingent), schlimmstenfalls etwa 1 € im Monat.

### Eigene Datenkopien (2026-12-19)

Entscheidung der*des Benutzer*in nach dem Monitoring: Stadt Wien und BEV wie bisher direkt
nutzen (ihre Ausfälle waren einmalig bzw. Wartung). Für Overpass, das kaum erreichbar war, und
für die Flächen-Mehrzweckkarte (1,6 GB) eigene Kopien in Cloud Storage, **monatlich**
aktualisiert (einmal im Monat reicht, in einem Kartenausschnitt ändert sich wenig). Kein eigener
Overpass-Server (Raspberry Pi mit USB-Stick: Abnutzung, Heimnetz von außen offen; Firebase kann
keine Datenbankserver betreiben, eine virtuelle Maschine kostet ab etwa 15 € im Monat).

- `quellen/datenablage.py`: Ordner lokal (`cache/daten`), Bucket `ol-karten-prep-daten` in der
  Cloud (`OLPREP_DATEN_BUCKET`).
- OSM: `aufbereitung/osm_kacheln.py` (Bau, pyosmium) und `quellen/osm_kacheln.py` (Lesen);
  `quellen/osm.py` fragt zuerst die Kacheln, dann Overpass, dann (nur lokal) die OSM-API.
- FMZK: `aufbereitung/fmzk_kacheln.py` (nur wenn sich die Datei der Stadt geändert hat) und
  `quellen/wien_fmzk.py` (GeoPackage lokal, sonst Kacheln).
- Job `olprep-aufbereitung` (`api/aufbereitung.py`, 8 GiB, bis 3 h), Zeitplan
  `olprep-aufbereitung-monatlich` am 1. um 03:00 (`deploy/daten.ps1`). Alte OSM-Stände
  löscht eine Regel nach 70 Tagen.
- Kosten: im kostenlosen Kontingent (ein Lauf von etwa 30–60 Minuten pro Monat), Speicher
  etwa 2 GB (wenige Cent im Monat).
- Tests: `tests/test_kacheln.py` (kleine selbst erzeugte OSM-Datei durch die ganze Kette).
  In allen Tests ist die Datenablage abgeschaltet (`tests/conftest.py`).
- Befund 2026-12-19: Ist der BEV-Server weg, scheitert jede Karte (Schummerung und Höhenlinien
  außerhalb Wiens). Ein BEV-Ausfall von über 12 Stunden kam im Monitoring vor.

### Vorabprüfung und Karten ohne einzelne Datenquelle (2026-12-19)

Vorgabe der*des Benutzer*in: Fällt ein Server aus (z. B. BEV), soll man die Karte ohne seine
Daten erstellen können, wie bisher bei OpenStreetMap; vor jeder Karte wird geprüft, ob die
Server erreichbar sind, damit die Meldung früher kommt und kein Auftrag zweimal läuft.

- Neue Auftragsfelder `orthofoto` und `gelaende` (wie `osm`, Standard `true`). Ohne
  Geländemodell: keine Schummerung, Höhenlinien nur aus den fertigen Linien der Stadt Wien
  (ganze Meter), sonst keine; `QUELLEN.txt` sagt, was fehlt.
- `olprep/erreichbarkeit.py`: prüft vor dem Start nur, was der Auftrag braucht, parallel, mit
  kurzen Zeitlimits: Orthofoto-Kachel in der Bereichsmitte (Wien, sonst basemap.at), die ersten
  Bytes der BEV-Kacheln, OSM nur wenn die eigenen Kacheln den Bereich nicht abdecken (dann
  Overpass, lokal auch die OSM-API). Nicht geprüft: Stadt-Wien-WFS (Höhenlinien weichen aufs
  Geländemodell aus) und die eigene Datenablage.
- API: `POST /api/v1/auftraege` antwortet 503 mit `fehlercode` `quellen_nicht_erreichbar` und
  `nicht_erreichbar` = {Quelle: Grund}, ohne einen Job zu starten (gemessen bei BEV-Ausfall:
  5 s). Fällt ein Server erst während der Erstellung aus: `fehlercode`
  `<quelle>_nicht_erreichbar` (`orthofoto`, `gelaende`, `osm`).
- Website: in beiden Fällen der Knopf „Ohne … erstellen“ mit denselben Einstellungen.
- Nebenbei behoben: Ein Ausfall des Stadt-Wien-WFS bei der Wien-Prüfung ließ die Höhenlinien
  abbrechen statt auf das Geländemodell auszuweichen; ohne Bilder wurde der Kartenordner nicht
  angelegt.
- Tests: `tests/test_erreichbarkeit.py` (11, ohne Internet); in allen anderen Tests gelten die
  Server als erreichbar (`tests/conftest.py`). Am echten BEV-Ausfall (2026-12-19) lokal geprüft:
  Meldung nach 5 s, Knopf, Karte ohne Geländemodell fertig.
- Online seit 2026-12-19 (Version `12bb5fd`, API-Revision `olprep-api-00010-btv`). Erste
  Aufbereitung in der Cloud am selben Tag, erfolgreich in 29 min (OSM-Stand 2026-12-18 mit
  2856 Kacheln, FMZK-Stand 2026-01-12 mit 502 Kacheln). Erster vollständiger Online-Test war
  die Karte `66e08046ece2`: ohne Geländemodell (BEV ausgefallen), mit 2276 FMZK-Objekten und
  2504 OSM-Objekten aus den eigenen Kacheln.
- Referenzkarten-Test (`pytest -m netz`) am 2026-12-25 nachgeholt: bestanden.

### Hinweis zum Entpacken (2026-12-19)

Wird die `.omap` per Doppelklick direkt aus dem ZIP geöffnet, legt Windows nur diese eine Datei
in einen temporären Ordner, ohne `daten/`. OOM meldet dann „Mindestens eine Vorlage nicht
gefunden“. Die Website sagt deshalb unter dem Download-Knopf mit unterstrichenem „Entpacke das
ZIP“, dass man das ZIP vorher entpacken muss (Text der*des Benutzer*in).

### Kataster (BEV) außerhalb Wiens: Untersuchung und Plan (2026-12-25)

Befund (Einzelheiten in `datenquellen.md` → „Kataster“): Das BEV stellt den Kataster als
Vektorkacheln bereit (tagesaktuell, zentimetergenau, CC BY 4.0). Eine Karte braucht nur die
Kacheln ihres Ausschnitts, eigene Datenkopien sind nicht nötig. **Alle fünf
Schritte umgesetzt am 2026-12-25.**

1. **Kacheln lesen:** `quellen/kataster.py` lädt die Kacheln der Zoomstufe 16, entschlüsselt das
   Format (Mapbox Vector Tiles) und fügt an Kachelgrenzen zerschnittene Flächen zusammen. Tests
   ohne Internet mit einer gespeicherten Kachel.
2. **Zuordnung:** Tabelle Nutzungsart → Symbol für ISSprOM und ISOM (Vorschlag unten). Das
   Zeichnen aus `verarbeitung/fmzk.py` für beide Quellen gemeinsam verwenden.
3. **Einbau in die Karte:** Kataster überall dort, wo die FMZK nicht verwendet wird; OSM liefert
   weiterhin Wege, Punkte und Details. `QUELLEN.txt` ergänzen. Zwei Testkarten (Ort und Wald)
   zur Prüfung in OOM.
4. **Ausfall des Servers:** Vorabprüfung, Knopf „Ohne Kataster erstellen“ (dann alles aus OSM wie
   bisher), Kataster ins Monitoring aufnehmen.
5. **Abschluss:** Referenzkarten-Test, Doku, Projektübersicht, Upload nach Freigabe.

| Nutzungsart (`ns`) | ISSprOM 2019 | ISOM 2017-2 |
|---|---|---|
| Gebäude 41 | 521 | 521 |
| Straßen 95, Parkplatz 42 | 501 | nur Parkplatz 501, Straßen als Linien aus OSM |
| Forststraßen 58 | Wege aus OSM | Wege aus OSM |
| Gewässer 59, 60 | 301 | 301 |
| Wald 56 | 405 | 405 |
| Äcker/Wiesen/Weiden 48, Alpen 54 | 401 (Acker oder Wiese aus OSM) | wie links |
| Weingärten 53 | 414 | 414 |
| Gärten 52, Gebäudenebenflächen 83, Schienen 92, Betriebsflächen 63, Friedhöfe 72 | 520 | 520 |
| Freizeit 96, Randflächen 64/65, Verbuscht 57, Fels 87 und übrige | vorerst nicht, OSM bleibt | wie links |

**Ski- und MTB-Karten** (Vorgabe 2026-12-25: auch dort Flächen und Vorabprüfung):
- ISSkiOM wie ISOM, aber Wasser 301.2.
- ISMTBOM hat andere Nummern: Gebäude 526, Wasser 301.2, Wald 405, offen 401, Weingarten 413,
  Gärten und Betriebsflächen 527 (Siedlung), Parkplatz 529.2. Friedhöfe, Schienen und Straßen
  bleiben leer. Ohne OSM-Import (keine `.crt`-Tabelle) fehlen auf MTB-Karten weiterhin die Wege.
- In Wien kommen die Flächen auch hier aus der FMZK, aber ohne deren Mauern und Zäune: In einem
  Wohngebiet (1:10 000) waren es 3880 Mauern und 2003 Zäune, die die ganze Karte schwarz
  überdeckten. Mauern und Zäune aus OSM bleiben auf der Ski-Karte.

Entscheidungen (2026-12-25): Gärten werden Sperrgebiet 520; offene Flächen aus OSM haben Vorrang
vor dem Wald des Katasters.

Umsetzung:
- `quellen/kataster.py` (Kacheln laden, lesen, zusammenfügen), `verarbeitung/kataster.py`
  (Zuordnung, Zusammenspiel mit OSM), `verarbeitung/flaechen.py` (Zeichnen, auch für die FMZK).
- In Wien bleibt die FMZK (Vergleich in `datenquellen.md`). Der Kataster gilt außerhalb, am
  Stadtrand (Bereich nicht ganz in Wien) und wenn die FMZK fehlt.
- OSM-Vegetation (401–414 außer 405) wird aus Wald, Wiesen und Weingärten des Katasters
  ausgeschnitten, OSM-Parks auch aus den Gärten.
- Flächen ohne sichere Zuordnung bleiben leer (Entscheidung 2026-12-25: lieber eine Lücke als
  etwas Falsches). Das gilt auch für Gärten, die in OSM als `leisure=garden` ohne Hinweis auf
  „privat“ stehen: Sie könnten öffentlich sein (Beispiel Gartenstreifen am Weg Fuchslueg in
  Waidhofen). Dort wird kein Sperrgebiet gezeichnet.
- OSM-Gebäude, -Gewässer und befestigte Flächen (521, 301, 501) entfallen nur, wenn mindestens
  30 % davon im Kataster gleich sind. Sonst fehlten echte Häuser (Hungerburg: 123 behalten).
- Serverausfall (Schritt 4): Feld `kataster` in Auftrag und API (Standard `true`),
  `make_map.py --kein-kataster`. Die Vorabprüfung lädt eine Kachel der Bereichsmitte. Fehlt der
  Server, kommt 503 mit `nicht_erreichbar.kataster` und der Knopf „Ohne Kataster (BEV) erstellen“;
  fällt er während der Erstellung aus, `kataster_nicht_erreichbar` mit demselben Knopf. Ohne
  Kataster kommen die Flächen aus OSM. Liegt der Bereich ganz in Wien, zählt der Ausfall nicht (FMZK).
- Monitoring: Dienst `bev_kataster` (lädt eine Kachel und liest sie), wirkt ab dem Upload.
- Stadt-Wien-WFS: antwortet zeitweise mit HTTP 500 und gleich danach richtig. Das Programm fragt
  bei 5xx bis zu dreimal. Das reichte nicht immer, und einer Wiener Karte fehlte dann die FMZK.
  Die Stadtgrenze liegt deshalb als Datei bei (`quellen/stadtgrenze_wien.json.gz`).
- Testkarten: `output/kataster_waidhofen` (Sprint 1:4 000) und `output/kataster_hungerburg` (Wald
  1:10 000), je unter 1 min, öffnen sich in OOM. Tests: `tests/test_kataster.py`.

## Offene Fragen

- Höhenbezug: Fertige Wiener Linien liegen auf ganzen Metern über Wiener Null, selbst
  gerechnete auf Vielfachen der Äquidistanz über Adria (EVRF2000, im Mittel 0,5 m unter
  den Wiener Höhen). Für die Kartenform egal. Höhenzahlen an Zählkurven später ggf. angleichen.
- Lokale API: Alte Aufträge werden nicht gelöscht (`output/api/` wächst; bei Bedarf von Hand
  löschen). In der Cloud löscht Cloud Storage die ZIPs nach 1 Tag. Die Einträge in Firestore
  bleiben (wenige Bytes je Auftrag), bei Bedarf später eine Aufbewahrungsregel (TTL) einrichten.
- Budget-Warnung im Google-Cloud-Zahlungskonto: von der*dem Benutzer*in eingerichtet (2026-11-15).
- Der Testclient von FastAPI meldet, dass `httpx` dort veraltet ist und `httpx2` erwartet
  wird (Hinweis, Tests laufen). Umstellen, sobald das Paket geprüft ist.
- **Overpass auf der öffentlichen Website:** Am 2026-11-29 war Overpass ausgefallen. Gelöst mit
  mehreren Servern (Entscheidung 26) und dem Knopf „Ohne OpenStreetMap erstellen“. Falls die
  öffentlichen Server öfter gleichzeitig ausfallen: eigener OSM-Auszug für Österreich.
- Overpass war am 2026-11-02 meist gestört. Für eine öffentliche Website mit vielen
  Benutzer*innen ist die OSM-API als Ersatz nicht gedacht (siehe [datenquellen.md](datenquellen.md)).
