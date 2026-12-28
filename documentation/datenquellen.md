# Datenquellen

Erste Recherche 2026-11-02 für Wien und Niederösterreich, ergänzt bis 2026-12-28. Alle Angaben
unten mit **(geprüft)** wurden direkt am Server getestet (Abruf von Dateien, Kacheln bzw.
Capabilities). Die übrigen stammen von den Webseiten der Anbieter. basemap.at, das BEV-DGM und
OpenStreetMap decken **ganz Österreich** ab; die Spalte „übriges Österreich“ gilt für alle
Bundesländer außer Wien (getestet in Niederösterreich und Tirol).

## Übersicht: welche Quelle wofür (Stand 2026-12-28)

Dieselbe Tabelle steht auf der Website unter „Datenquellen“ (`web/index.html`, `#datenquellen`).

| Daten | Wofür | Wien | Übriges Österreich | Lizenz |
|---|---|---|---|---|
| **Orthofoto** | Vorlage zum Abzeichnen (Karte) | Stadt Wien WMTS `lb` (Orthofoto 2025), höchstens 10 cm | basemap.at WMTS `bmaporthofoto30cm`, meist 20 cm | CC BY 4.0 |
| **Orthofoto, Ersatz** | wenn der Server der beiden anderen Orthofotos ausfällt | BEV DOP, 20 cm | BEV DOP, 20 cm | CC BY 4.0 |
| **Geländemodell (DGM) 1 m** | Höhenlinien berechnen, Schummerung (Karte) | BEV ALS-DGM | BEV ALS-DGM | CC BY 4.0 |
| **Höhenlinien** | Höhenlinien und Zählkurven (Karte) | Stadt Wien WFS `HOEHENLINIEOGD` (fertig, 1 m), wenn Äquidistanz und Zählkurve ganze Meter sind; sonst aus dem DGM | aus dem BEV-DGM berechnet | CC BY 4.0 |
| **Stadtgrenze Wien** | Prüfen, ob der Bereich ganz in Wien liegt | Stadt Wien WFS `LANDESGRENZEOGD`, als Datei beigelegt (Stand 2026-12-25) | – | CC BY 4.0 |
| **Flächen-Mehrzweckkarte (FMZK)** | Gebäude, Verkehrs-, Grün- und Wasserflächen (Karte, alle Symbolsätze), Mauern (nur Sprint und Wald) | Stadt Wien, GeoPackage-Download (Stand 2026-01-12), daraus eigene 1-km-Kacheln | – | CC BY 4.0 |
| **Kataster** | Gebäude, Straßen-, Wasser-, Wald- und Gartenflächen außerhalb Wiens (Karte, alle Symbolsätze) | – (nur ohne FMZK) | BEV, Vektorkacheln; Ersatz: OpenStreetMap | CC BY 4.0 |
| **OpenStreetMap** | Vorplatzierte Symbole mit Tags (Karte); in Wien mit FMZK nur Wege, Punkte und Details | eigene Kacheln aus dem Geofabrik-Auszug Österreich (monatlich); Ersatz: Overpass (overpass.private.coffee, overpass-api.de, overpass.kumi.systems, der Reihe nach) | wie Wien | ODbL |
| **Symbolsätze und `.crt`-Tabellen** | Kartenvorlage, Zuordnung OSM-Tags → OL-Symbole | OpenOrienteering Mapper 0.9.6 (mitgeliefert in `src/olprep/oom_symbolsaetze/`, ISOM und ISSprOM auf IOF-Revision 6 gebracht) | wie Wien | GPL-3.0 |
| **Erdmagnetfeld** | Deklination, Drehung nach magnetisch Nord | World Magnetic Model (NOAA/BGS) über `pygeomag`, offline | wie Wien | gemeinfrei |
| **Koordinatensystem der Karte** | Georeferenzierung | Gauß-Krüger M34 (EPSG:31256) | M28/M31/M34 nach der Kartenmitte (Grenzen 11°50′ und 14°50′ Ost) | – |
| **Hintergrundkarten** | Bereich auswählen (Website) | basemap.at `geolandbasemap` und Orthofoto | wie Wien | CC BY 4.0 |
| **Titelbild** | Startseite (Website) | – | Höhenlinien im Innviertel, aus dem BEV-DGM berechnet | CC BY 4.0 |

Was auf die fertige Karte geschrieben werden muss, steht unten unter „Namensnennung“ und in jeder
`QUELLEN.txt`. Software der Website: Leaflet 1.9.4 (BSD-2-Clause), Schrift Manrope (SIL Open
Font License), beide selbst ausgeliefert.

---

## Orthofoto

### Wien: Stadt Wien, Orthofoto 2025

- **WMTS (geprüft):** Capabilities `https://mapsneu.wien.gv.at/wmtsneu/1.0.0/WMTSCapabilities.xml`
  - Kachel-URL: `https://mapsneu.wien.gv.at/wmts/lb/farbe/google3857/{z}/{row}/{col}.jpeg`
  - Layer `lb` = aktuelles Orthofoto (2025), ältere Jahrgänge als `lb2024` … `lb2014`, historische Luftbildpläne `lb1938` … `lb1992`.
  - Zoomstufen bis 21 (am Stadion geprüft). Kachelsystem Web-Mercator EPSG:3857, daher muss das Bild auf das Koordinatensystem der Karte umprojiziert werden.
  - Pixelgröße in Wien (48,2° N): Zoom 19 ≈ 0,20 m, Zoom 20 ≈ 0,10 m, Zoom 21 ≈ 0,05 m.
  - **Zoom 21 bringt kaum echte Details (geprüft):** Gegenüber der hochskalierten Zoom-20-Kachel
    weicht Zoom 21 im Mittel nur um 4,0 Grauwerte ab, Zoom 20 gegenüber Zoom 19 um 9,7.
    Zoom 21 ist also großteils hochgerechnet, bei vierfacher Datenmenge. **Wir nehmen höchstens Zoom 20 (10 cm).**
    Seit 2026-11-15 richtet sich die Zoomstufe nach dem Maßstab (0,025 mm pro Pixel auf dem Papier,
    project.md Entscheidung 20): Zoom 20 bei 1:4 000, Zoom 19 auf 25 cm verkleinert bei 1:10 000 usw.
  - **Abdeckung (geprüft):** Das Orthofoto reicht etwa 1–2 km über die Stadtgrenze hinaus
    (echte Bilder in Klosterneuburg, Schwechat und Perchtoldsdorf, nicht mehr in Mödling).
    Außerhalb antwortet der Server mit 404. Halbleere Randkacheln gab es im Test nicht.
    Das Programm nimmt deshalb das Wiener Orthofoto, wenn alle Kacheln vorhanden sind, sonst basemap.at.
  - Mit einer wiederverwendeten Verbindung (keep-alive) kommen ca. 30–60 Kacheln/s. Mit einer
    neuen Verbindung je Kachel waren es nur ca. 4/s, und der Server brach nach einigen hundert Kacheln ab.
- **Alternative: Kacheln als JPG-Download** aus dem Geodatenviewer der Stadtvermessung
  (`https://www.wien.gv.at/ma41datenviewer/public/start.aspx`): 2,5 × 2,5 km, 15 cm, EPSG:31256, ca. 40 MB je Kachel,
  so wie das Test-Orthofoto `36_3_op_2025.jpg`. Die Download-Links erscheinen nur im Viewer, deshalb ist die Automatisierung schwieriger als beim WMTS.
- Befliegung 2025: 20. März und 30. April 2025 (also vor dem Laubaustrieb), jährliche Aktualisierung, True-Orthofoto.
  Quelle: <https://www.wien.gv.at/stadtplanung/orthofoto-produktinformation>
- Lizenz CC BY 4.0, Namensnennung „Datenquelle: Stadt Wien – data.wien.gv.at“.

### Niederösterreich (und ganz Österreich): basemap.at

- **WMTS (geprüft):** Capabilities `https://mapsneu.wien.gv.at/basemapneu/1.0.0/WMTSCapabilities.xml`
  - Kachel-URL: `https://mapsneu.wien.gv.at/basemap/bmaporthofoto30cm/normal/google3857/{z}/{row}/{col}.jpeg`
  - Auflösung 29 cm flächendeckend, 15 cm in einzelnen Regionen. Zoom 19 gibt es überall,
    Zoom 20 nur in manchen Gebieten. Geprüft: Zoom 20 in Wien vorhanden, in Melk, Gmünd und Hollabrunn nicht,
    in Waidhofen/Ybbs auch nicht (2026-11-15). 10 cm gibt es damit verlässlich nur im Wiener Orthofoto,
    sonst meist 20 cm (Zoom 19).
  - Das Flugjahr ist je Region verschieden. Es steht als Wasserzeichen in den Kacheln ab Zoom 17 und im Datensatz
    „Erfassungsstände“: <https://www.data.gv.at/datasets/8795c23b-4db6-4a01-97a2-617adbe750a2?locale=de>
  - Lizenz CC BY 4.0, Namensnennung „Datenquelle: basemap.at“ mit Link auf <https://basemap.at/>.
  - Download-Limits nennt basemap.at nicht. Wir laden trotzdem nur den benötigten Bereich, speichern die Kacheln zwischen und laden sie nicht mehrfach.
- **Land NÖ selbst:** Der WMS `https://geo.noe.gv.at/geoserver/ows` enthält nur INSPIRE-Themen
  (Schutzgebiete, Flächenwidmung …), kein Orthofoto (geprüft). Auf
  <https://www.noe.gv.at/noe/Karten-Geoinformationen/DownloadGeodatenKarten.html> gibt es nur
  Blattschnitt-Übersichten (`bs_faof.zip`). Die Orthofotos selbst bietet der kostenpflichtige NÖ Geoshop an. Für uns ist deshalb basemap.at die Quelle.

---

## Höhenlinien

### Wien: Stadt Wien, Schichtenlinien 1 m

- **WFS (geprüft):** `https://data.wien.gv.at/daten/geo?service=WFS&version=1.1.0&request=GetFeature&typeName=ogdwien:HOEHENLINIEOGD&srsName=EPSG:31256&outputFormat=json&bbox=<xmin>,<ymin>,<xmax>,<ymax>,EPSG:31256`
  - Ausschnitt 1 × 1 km am Stadion: 238 Linien, 1 MB GeoJSON, in Sekunden geladen.
  - Attribute: `HOEHE_ADRIA` (Höhe über Adria), `HOEHE_WIEN` (über Wiener Null), `LAYER` = `ISO_1` / `ISO_5` / `ISO_100`
    (normale Linie / jede 5. / jede 100.).
  - **Die Linien liegen auf ganzen Metern über Wiener Null**, also auf …,68 m über Adria (Wiener Null = 156,68 m ü. A.).
    Für die Karte ist das unerheblich, die Zählkurven liegen dann eben auf „runden“ Wiener-Null-Höhen.
  - Die Linien sind an den Grenzen des 2,5-km-Kachelrasters geschnitten und müssen vor dem Import wieder zusammengefügt werden.
  - Mit 1 m Abstand lassen sich 1-, 2- und 5-m-Linien direkt auswählen. **2,5 m geht nicht**, dafür muss aus dem DGM gerechnet werden.
  - Kein Mengenlimit erkennbar: 10 × 10 km = 23 008 Linien (geprüft). Das Programm vergleicht
    trotzdem `totalFeatures` mit der Anzahl gelieferter Linien.
  - Stadtgrenze als Polygon: Layer `ogdwien:LANDESGRENZEOGD`. Damit prüft das Programm, ob der Bereich ganz in Wien liegt. Seit 2026-12-25 liegt sie als `src/olprep/quellen/stadtgrenze_wien.json.gz` bei, weil der Server oft mit HTTP 500 antwortet. Dasselbe trifft die Höhenlinien; dort fragt das Programm bis zu dreimal und rechnet sie sonst aus dem Geländemodell.
  - **Höhenvergleich mit dem BEV-DGM (geprüft, 3852 Punkte am Stadion):** Das BEV liegt im Median
    0,53 m tiefer als `HOEHE_ADRIA` (Höhensystem EVRF2000 statt Adria), die Streuung beträgt ±0,46 m.
    Die beiden Quellen passen also zusammen.
- Ganzer Datensatz auch als SHP/GeoPackage auf data.gv.at. Ebenfalls CC BY 4.0, „Datenquelle: Stadt Wien – data.wien.gv.at“.

### Niederösterreich: kein brauchbarer fertiger Datensatz

- **Land NÖ:** Kein freier Download von Höhenlinien oder DGM gefunden. Nur der NÖ Geoshop
  (<https://geoshop.noel.gv.at/>, Login nötig, Preise unbekannt) und die Anzeige im NÖ Atlas.
- **BEV Höhenschichtlinien** (<https://www.bev.gv.at/Services/Produkte/Digitales-Gelaendehoehenmodell/Hoehenschichtlinien.html>):
  5 m Abstand, aus dem alten photogrammetrischen Geländemodell abgeleitet, seit 2020 nicht mehr aktualisiert,
  mittlerer Fehler im Wald ±10 m. Nur als Gesamtdatei für Österreich (10 GB). **Für OL-Karten zu ungenau.**
- → Genau der Fall „schlechte fertige Höhenlinien“: **In NÖ rechnen wir die Linien selbst aus dem BEV ALS-DGM.**

---

## Flächen-Mehrzweckkarte Wien (FMZK)

Stand 2026-12-25. Flächige Bodennutzung für ganz Wien, aus den Linien der Mehrzweckkarte gebildet,
Lagefehler im Straßenbereich höchstens 10 cm, laufend aktualisiert.
Produktinformation: <https://www.wien.gv.at/stadtplanung/flaechen-mehrzweckkarte-produktinformation>,
Attribute: <https://www.wien.gv.at/pdf/ma41/fmzk-attribute-wertebereiche.pdf>.

- **WFS/WMS (nicht verwendet, unzuverlässig):** Anfang Dezember lieferten alle acht Ebenen `ogdwien:FMZKBKMOGD`, `FMZKGEBOGD`, `FMZKGEWOGD`,
  `FMZKGRUEN1OGD`, `FMZKGRUEN2OGD`, `FMZKMAUOGD`, `FMZKVERKEHR1OGD`, `FMZKVERKEHR2OGD`
  Serverfehler: 2026-12-04 „ORA-04063“, 2026-12-07 „java.io.IOException“. Ebenso WFS 1.0 als
  Shape-ZIP und WMS. Laut Monitoring antwortet der WFS inzwischen meistens (87 % seit 2026-12-08),
  in den 24 Stunden vor dem 2026-12-25 aber nur zu 43 %. Deshalb bleibt es beim Download.
- **GeoPackage-Download (geprüft):** `https://www.wien.gv.at/ma41datenviewer/downloads/Wien/FMZK/FMZK_WIEN_20260112_GP.zip`
  (Datensatz „Flächen-Mehrzweckkarte Vektordaten 2026 Wien“ auf data.gv.at,
  `f32034d4-5f3d-4cbb-8c43-77f4cf82b0d5`; Metadaten über
  `https://www.data.gv.at/api/hub/search/datasets/<id>`). 640 MB ZIP, darin `FMZK_WIEN_GP.gpkg`
  mit 1,6 GB, in 42 s geladen. Server erlaubt Teil-Downloads (`Accept-Ranges`), hilft aber nicht,
  weil das GeoPackage im ZIP komprimiert ist.
  - Eine Ebene `FMZK_WIEN_20260112`, 2,7 Mio. Flächen, EPSG:31256, mit R-Baum-Index. Ein
    1-km²-Ausschnitt lässt sich mit `sqlite3` in 1–2 s lesen (ohne GDAL).
  - Spalten: `F_KLASSE` (Nutzung, z. B. 11 Gebäude, 13 Flugdach, 21 Fahrbahn, 23 Gehsteig,
    52 Wald, 58 Grünfläche, 71 Mauer, 74 Stiege), `F_KLASSE_TEXT`, `KLASSE_SUB` (Nutzung darunter,
    z. B. Grünfläche unter einem Flugdach), `LM`, `GEWAESSER`, `FMZK_ID`, `BW_*_ID`, `BEZUG`.
  - Rund 1 % der Flächen enthalten **Kreisbögen** (`CurvePolygon`, `CircularString`,
    `CompoundCurve`), die shapely nicht lesen kann. `quellen/wien_fmzk.py` rechnet sie in Polygone
    um (höchstens 1 cm Abweichung). Einzelne Flächen sind ungültig (Selbstüberschneidung) und
    werden repariert.
  - **Mauern** (71) und **Sockelzäune** (73) sind Flächen von etwa 0,25 m Breite; das Programm
    zeichnet ihre Mittellinie. **Stiegen** (74) sind einzelne Stufen von etwa 0,26 m Tiefe.
- Ältere Jahrgänge: „Flächen-Mehrzweckkarte Vektordaten 2024/2025 Wien“; außerdem Download für
  quadratische Gebiete im Geodatenviewer (<https://www.wien.gv.at/stadtplanung/geodatenviewer-ogd-daten-herunterladen>).
- Lizenz CC BY 4.0, Namensnennung „Datenquelle: Stadt Wien – data.wien.gv.at“.
- **Im Programm:** lokal die Datei unter `cache/fmzk/FMZK_WIEN_GP.gpkg` (oder
  `OLPREP_FMZK`), sonst **eigene Kacheln** (seit 2026-12-19, siehe „Eigene Datenkopien“): 1-km-Kacheln
  in EPSG:31256 mit den schon umgerechneten Flächen. Lokaler Test: 502 Kacheln, rund 800 MB,
  in 6 Minuten gebaut. Am Stadion liefern sie dieselben 6868 Flächen wie das GeoPackage
  (gleiche Geometrie und Klasse), in 0,5 s statt 2,2 s. Gibt es weder Datei noch Kacheln,
  kommen die Flächen aus dem Kataster.

---

## Geländemodell: BEV ALS-DGM 1 m (ganz Österreich)

- Produktseite: <https://www.bev.gv.at/Services/Produkte/Digitales-Gelaendehoehenmodell/ALS-Hoehenraster.html>
- **Download (geprüft):** `https://data.bev.gv.at/download/ALS/DTM/<Stichtag>/ALS_DTM_CRS3035RES50000mN<N>E<E>.tif`
  - Neuester Stichtag: `20250915`. Ältere: `20240915`, `20230915`, `20220915`.
  - `<N>`, `<E>` = linke untere Ecke der 50-km-Kachel in EPSG:3035, z. B. Stadion (E 4 797 783, N 2 808 865)
    → `N2800000E4750000`. Formel: Koordinate auf volle 50 000 m abrunden.
  - Kachelübersicht: <https://data.bev.gv.at/download/ALS/ALS_Kacheluebersicht.pdf>
  - Eine Kachel hat 5 bis 11 GB, aber sie ist ein **Cloud Optimized GeoTIFF** (512er-Blöcke, LZW, Übersichten).
    Mit GDAL/rasterio lässt sich ein Ausschnitt direkt per Teil-Download lesen: **1 km² in ca. 5 s** (geprüft), ohne die ganze Datei zu laden.
  - Rasterweite 1 m, float32, NoData −9999, Lage EPSG:3035 (ETRS89 LAEA), Höhe EVRF2000 (EPSG:9274).
  - Höhengenauigkeit ±0,5 m. Fortführung abschnittsweise, Daten bis zu 10 Jahre alt.
  - Verzeichnislisten sind gesperrt (403), die Dateinamen müssen also wie oben berechnet werden.
- Lizenz CC BY 4.0 (laut Metadaten), Namensnennung z. B. „Datenquelle: BEV – Bundesamt für Eich- und Vermessungswesen“.
- Liegt der Bereich an einer Kachelgrenze, liest das Programm zwei bis vier Kacheln und setzt sie zusammen.

---

## Orthofoto des BEV als Ersatz (eingebaut 2026-12-28)

Das Wiener Orthofoto und basemap.at liegen auf demselben Server (`mapsneu.wien.gv.at`). Antwortet er nicht,
nimmt das Programm das Orthofoto des BEV (`quellen/orthofoto_bev.py`), auch die Vorabprüfung berücksichtigt es.

- 32 Operate (je eine Befliegung, 2022–2025), Cloud Optimized GeoTIFF, 20 cm, zusammen ganz Österreich, rund 460 GB;
  gelesen wird nur der nötige Teil. Adresse: `https://data.bev.gv.at/download/DOP/<Stichtag>/<Operat>_Mosaik_RGB.tif`.
- Stichtage: 14 Operate unter `20260415`, 7 unter `20250415`, 10 unter `20240625`, eines (2022260 Zeltweg) unter `20221231`.
- Umrisse und Adressen stehen in `orthofoto_bev.json.gz` (8 kB). Bei einem neuen Stichtag (etwa einmal im Jahr) in
  `scripts/make_orthofoto_index.py` die Adresse der Umrisse ändern und das Skript ausführen. Ohne das zeigt der Ersatz ältere Flüge.
- Das neueste Operat hat Vorrang, ältere füllen, was fehlt. Feiner als 20 cm gibt es nicht (Sprintkarte 1:4 000 sonst 10 cm).
- **Geprüft 2026-12-28:** Umrisse stimmen bei allen 32 Dateien mit dem Bildinhalt überein (99,3–100 %). Versatz gegenüber
  den gewohnten Orthofotos 0–0,4 m (Wien, Melk, Innsbruck, Graz, Bregenz). 500 × 500 m in 7–9 s, A3 bei 1:20 000 in 65 s.
- Grenze: gleicher Server wie das Geländemodell (`data.bev.gv.at`).

---

## Mögliche weitere Ersatzquellen für Orthofoto und Geländemodell (Recherche 2026-12-28, nicht eingebaut)

„Getestet“ heißt: ein kleiner Ausschnitt wurde geladen. Lizenz überall CC BY 4.0, wo nichts anderes steht.

**Orthofoto**

| Quelle | Gebiet | Auflösung | Zugang | Bewertung |
|---|---|---|---|---|
| **BEV DOP (RGB)** | ganz Österreich (32 Operate, Flugjahre 2022–2025) | 20 cm | Cloud Optimized GeoTIFF, Teil-Download wie beim DGM: `https://data.bev.gv.at/download/DOP/<Stichtag>/<Operat>_Mosaik_RGB.tif`; 500 × 500 m in 6–7 s (getestet) | **eingebaut** (voriger Abschnitt) |
| Land Tirol | Tirol | 20 cm | WMS `…/Service_Public/orthofoto`, Ebene `Image_Aktuell_RGB` (getestet) | zweiter Ersatz |
| Land Vorarlberg | Vorarlberg | 10 cm (2025) | WMS `i_luftbilder_r_wms.map`, Ebene `ef2025_10cm` (getestet) | zweiter Ersatz, Lizenz noch prüfen |
| Land Kärnten | Kärnten | 2022–2024 | WMTS; Beschreibung lesbar, Kachel-Abruf nicht gelungen | nicht nötig |
| BEV WMS | ganz Österreich | – | nur mit Registrierung per E-Mail | nicht nötig |
| Land Salzburg, Stadt Linz | Salzburg, Linz | – | Download-Seite bzw. Dateien | zu aufwendig |

**Geländemodell**

| Quelle | Gebiet | Raster | Zugang | Bewertung |
|---|---|---|---|---|
| Land Steiermark | Steiermark | 1 m | WCS `OGD/ALSGelaendeinformation_1m_UTM33N`, Ebene `Gelaendehoehe_Gesamtmodell` (getestet) | gleichwertig |
| Land Tirol | Tirol | 5 m | WCS `Service_Public/terrain`, `Coverage1` (getestet) | Höhenlinien gröber |
| Land Oberösterreich | Oberösterreich | 0,5 m | ZIP je Gemeinde (Adresse geprüft) | gut, aber je Gemeinde laden |
| Land Salzburg | Salzburg | 1 m bzw. 5 m | 1 m über Download-Seite, 5 m als ZIP (0,9 GB) | Lizenz noch prüfen |
| Land Kärnten | Kärnten | 5 m | ZIP (0,9 GB) | eigene Kopie möglich |
| Land Burgenland | Burgenland | 5 m | Download-Seite | nicht geprüft |
| Geoland.at | ganz Österreich | 10 m | ein ZIP (1,9 GB) | **einfachste Notlösung**: grobe Höhenlinien und Schummerung, für Sprint zu ungenau |
| Eigene Kopie des BEV-DGM | ganz Österreich | 1 m, oder auf 2–5 m verkleinert | eigener Cloud-Speicher | genaueste Lösung, laufende Kosten noch zu berechnen |

Niederösterreich bietet nur 10 m, Vorarlberg und Wien wurden für das Geländemodell nicht gefunden bzw. nicht
untersucht. In Wien gibt es die fertigen Höhenlinien der Stadt.

---

## Kataster (BEV), Stand 2026-12-25

- **Vektorkacheln:** `https://kataster.bev.gv.at/tiles/kataster/{z}/{x}/{y}.pbf` (Mapbox Vector
  Tiles, EPSG:3857, bis Zoomstufe 16). Laut BEV tagesaktuell und auf Stufe 16 zentimetergenau.
  Lizenz CC BY 4.0. Beschreibung:
  <https://www.bev.gv.at/dam/jcr:0b1df72b-93a6-46c0-aac2-1662cb33b429/BEV_S_KA_Katastralmappe_VTC.pdf>
- Ebene `nfl` = Nutzungsflächen, Attribut `ns` = Nutzungsart (z. B. 41 Gebäude, 52 Gärten,
  56 Wald, 95 Straßen); `gst` = Grundstücke. Keine Flächenwidmung, keine Eigentümer*innen.
- **Test** Waidhofen an der Ybbs und Innsbruck-Hungerburg, je etwa 2 km²: 20 Kacheln, unter 1 s,
  0,5–1 MB, Flächen lückenlos (100 % Abdeckung).
- **Vergleich mit OSM** (gespeicherte Daten vom 2026-11-02): Gebäude in Waidhofen 22,1 ha (OSM
  23,6 ha, gemeinsam 20,2 ha), mittlerer Versatz unter 5 cm; Hungerburg 3,6 ha (OSM 4,9 ha,
  gemeinsam 3,1 ha), Versatz etwa 0,4 m. Der Kataster ist also nicht überall vollständiger.
- **Schwächen:** keine Wege, Mauern, Zäune, Bäume; Fahrbahn und Gehsteig sind eine Fläche;
  Lichtungen können als Wald geführt sein (Beispiel Hungerburg); Acker und Wiese nicht getrennt.
- **Vergleich mit der FMZK in Wien** (fünf Gebiete, je 800 × 800 m): nicht dieselben Daten, aber
  gemeinsame Grundlage. Von den FMZK-Gebäudeumrissen liegen 34–65 % weniger als 10 cm neben dem
  Kataster (Median 0–6 cm, Stadion 53 cm). Übereinstimmung der Gebäudeflächen: 94 % Innenstadt,
  91 % Donaustadt, 89 % Hernals, 78 % Seestadt, 46 % Stadion. Die FMZK hat 31–38 statt 11–14
  Flächenarten, trennt Fahrbahn und Gehsteig und enthält Mauern und Gartenhütten. In der Seestadt
  fehlen dem Kataster einzelne Neubauten. In Wien daher weiter die FMZK.
- **Stichtagsdaten** (1. April, 1. Oktober): GeoPackage für ganz Österreich 35 GB, Shapefiles je
  Bundesland. Nur als Reserve, falls die Kacheln wegfallen.

## Koordinatensystem der Karte

**Befund:** Die Quellen geben das Koordinatensystem nicht vor. BEV-DGM (EPSG:3035) und
basemap.at bzw. Stadt-Wien-WMTS (EPSG:3857) müssen ohnehin umprojiziert werden. Nur die Wiener
Höhenlinien liegen schon in EPSG:31256 vor. Das Land NÖ verwendet intern einheitlich BMN M34
(EPSG:31259). Das ist dieselbe Projektion wie GK M34 (EPSG:31256), nur mit 750 km verschobenem Rechtswert.

**Wie groß ist der Unterschied?** Die Verzerrung ist bei allen Varianten für eine OL-Karte vernachlässigbar:

| Variante | Maßstabsfehler in NÖ (max.) | Auf 1 km |
|---|---|---|
| GK, passender Streifen (≤ 1,5° vom Mittelmeridian) | 0,015 % | 15 cm |
| GK M34 auch im Westen von NÖ (bis 1,9°, Westgrenze ca. 14°27′) | 0,024 % | 24 cm |
| UTM 33N | −0,04 % | 40 cm |

Zum Vergleich: Bei 1:4000 entsprechen 0,1 mm auf dem Papier 40 cm im Gelände. Die Meridiankonvergenz
(bis ca. 1,1° im passenden Streifen, 1,4° mit M34 im Westen NÖ) verschwindet nicht durch die Streifenwahl, sondern wird über die Grivation in der `.omap` korrekt berücksichtigt.

**Umgesetzt (Entscheidung 7):** Gauß-Krüger-Streifen **nach der Kartenmitte**:

| Kartenmitte | EPSG | Streifen |
|---|---|---|
| östlich von 14°50′ (ganz Wien, größter Teil NÖ) | 31256 | MGI / Austria GK East (M34) |
| westlich von 14°50′ (westliches Wald- und Mostviertel) | 31255 | MGI / Austria GK Central (M31) |
| westlich von 11°50′ (Tirol, Vorarlberg) | 31254 | MGI / Austria GK West (M28) |

Begründung: Das ist das in Österreich übliche System, OOM kennt es, die Wiener Daten passen direkt ohne
Umrechnung, und es ist geometrisch die genaueste Variante. Eine Karte, die über die Streifengrenze reicht,
bekommt einfach den Streifen ihrer Mitte. Der kleine Zusatzfehler dabei ist laut Tabelle bedeutungslos.

---

## OpenStreetMap

- **Eigene Kacheln aus dem Geofabrik-Auszug (seit 2026-12-19, erste Wahl):** Im Monitoring
  waren die drei Overpass-Server vom 2026-12-08 bis 2026-12-19 nur 3 % (overpass-api.de),
  10 % (private.coffee) und 12 % (kumi.systems) der Zeit erreichbar. Deshalb:
  - Quelle: `https://download.geofabrik.de/europe/austria-latest.osm.pbf` (818 MB, täglich neu),
    Gebiet `https://download.geofabrik.de/europe/austria.poly`. Lizenz ODbL wie OSM.
  - Am 1. jedes Monats baut der Job `olprep-aufbereitung` daraus Kacheln von 0,1° × 0,05°
    (etwa 7,4 × 5,6 km) mit allen Objekten, die einen der 15 Hauptschlüssel haben, im
    Overpass-Format (`out geom`). Sehr große Multipolygone liegen einmal separat.
  - Lokaler Testlauf (2026-12-19, Auszug vom 2026-12-18): 2,12 Mio. Punkte, 9,14 Mio. Wege,
    91 148 Multipolygone (3 davon separat), 2856 Kacheln, 1,26 GB, 32 Minuten. Am Stadion
    stimmen 2327 von 2328 Objekten mit dem gespeicherten Overpass-Download (2026-11-15)
    überein; das eine fehlende wurde inzwischen gelöscht, die 26 zusätzlichen sind neu
    eingetragen oder lange Wege, deren Umriss-Rechteck den Bereich berührt. Lesen: 1,5–2 s.
  - Erste Fassung ließ jeden Punkt durch Python laufen (über 40 Minuten nur für Durchgang 2);
    jetzt filtert pyosmium in C++ (`KeyFilter`, `IdFilter`), die Koordinaten der Wege kommen
    über `WKBFactory` und numpy.
  - Das Datum des Auszugs steht in `QUELLEN.txt` („Datenstand … (Auszug von Geofabrik)“).
  - Außerhalb des Auszugs (oder ohne Kacheln) fragt das Programm wie bisher Overpass.

- **Overpass** (Ersatz): der vorgesehene Dienst für reine Lesezugriffe. Abfrage aller Knoten, Wege und
  Multipolygone mit einem der 15 Hauptschlüssel aus den OOM-Tabellen (`highway`, `building`,
  `landuse`, `natural` …), Ausgabe mit Geometrie (`out geom`).
- **Mehrere Overpass-Server** (seit 2026-11-29, `quellen/osm.py`, `OVERPASS`), der Reihe nach:
  1. `https://overpass.private.coffee/api/interpreter`: betrieben von Private.coffee, einem
     österreichischen gemeinnützigen Verein. Laut Startseite kostenlos, ohne Anmeldung, ohne
     Ratenbegrenzung, ausdrücklich für Projekte und auch kommerziell nutzbar, keine
     personenbezogenen Daten. Am 2026-11-29 war die Startseite erreichbar, die API aber nicht
     (keine Antwort, auch nicht nach 90 s).
  2. `https://overpass-api.de/api/interpreter`: Hauptserver (am 2026-11-29 zuerst 502, eine
     Stunde später lieferte er wieder).
  3. `https://overpass.kumi.systems/api/interpreter`: bekannter freier Server (am 2026-11-29 keine Antwort).
  - private.coffee und kumi.systems haben die Adresse des Monitorings am 2026-12-27 gesperrt (zu viele
    abgebrochene Anfragen, dann weitere Anfragen während der Sperre). Das Monitoring fragt sie seit 2026-12-28
    nicht mehr ab; als Ersatz im Kartenprogramm stehen sie weiter in der Liste.
  - Nicht verwendet: `maps.mail.ru` antwortete zwar, lieferte aber für das Stadion keine Gebäude
    (offenbar unvollständige Daten).
  - Je Server höchstens 60 s, der letzte bekommt die restliche Zeit, alle zusammen höchstens
    180 s. Eine Antwort 200 mit „runtime error“ zählt als Fehler. Die Liste lässt sich mit
    `OLPREP_OVERPASS` (durch Komma getrennt) ändern, z. B. zum Testen oder wenn ein Server
    dauerhaft ausfällt.
  - Sind alle Server gestört, bietet die Website auf der Fehlerseite den Knopf „Ohne OpenStreetMap
    erstellen“ an (gleiche Einstellungen, `osm: false`).
- **Am 2026-11-02 war Overpass zeitweise gestört** (502/504, auch die Statusseite und andere
  öffentliche Overpass-Server). Deshalb gibt es einen Ersatzweg über die **OSM-API**
  (`https://api.openstreetmap.org/api/0.6/map.json?bbox=…`): 1 km² in 2 s, ca. 3 MB.
  Die API liefert vollständige Wege, aber angeschnittene Flächen-Relationen (z. B. ein großer Wald)
  ohne ihre äußeren Teile. Diese lädt das Programm mit `/relation/<id>/full.json` nach.
  Bei zu vielen Knoten (Limit 50 000) teilt das Programm den Bereich in Viertel.
  Die API ist eigentlich fürs Editieren gedacht, deshalb nur als Ersatz und nur für kleine Bereiche.
  **Auf der öffentlichen Website (Cloud) gibt es diesen Ersatzweg nicht** (`OLPREP_OSM_API_ERSATZ=0`):
  Deckt keine eigene Kachel den Bereich ab und ist Overpass gestört, bietet sie die Karte ohne OpenStreetMap an.
- **User-Agent** aller Downloads (seit 2026-11-15): `OL-Karten-prep/0.1 (+https://github.com/retofritze/OL-Karten-prep)`,
  wie es Overpass und OSM für automatische Zugriffe verlangen (Kontakt über das öffentliche Repository).
- Rohdaten bleiben im Ergebnisordner unter `daten/osm.json`.
- Lizenz ODbL, Namensnennung siehe unten.

## Namensnennung (für jede erzeugte Karte)

Das Programm schreibt die Quellen in `QUELLEN.txt` im Ergebnisordner und in die Kartennotizen
(`<notes>`) der `.omap`. Text seit 2026-11-16 nach Vorgabe der*des Benutzer*in (Code:
`ausgabe/kartenordner.py`, `QUELLEN`). Es erscheinen nur die tatsächlich verwendeten Quellen:

| Quelle | Eintrag unter „Datenquellen:“ | Zeile, die auf der Karte stehen muss |
|---|---|---|
| Orthofoto basemap.at | Orthofoto: basemap.at (CC BY 4.0; basemap.at; Lizenz-Link) | Datenquelle: basemap.at |
| Orthofoto Wien | Orthofoto: Stadt Wien (CC BY 4.0; data.wien.gv.at; Lizenz-Link) | Datenquelle: Stadt Wien - data.wien.gv.at |
| BEV-Geländemodell (außer bei Karten ohne Geländemodell) | Geländemodell (Höhenlinien und Schummerung bzw. nur Schummerung daraus gerechnet): Bundesamt für Eich- und Vermessungswesen (CC BY 4.0; https://www.bev.gv.at/public.html; Lizenz-Link) | Datenquelle: bev.gv.at/public.html |
| Höhenlinien Wien | Höhenlinien in Wien: Stadt Wien (CC BY 4.0; data.wien.gv.at; Lizenz-Link) | Datenquelle: Stadt Wien - data.wien.gv.at |
| Flächen-Mehrzweckkarte | Gebäude, Verkehrs-, Grün- und Wasserflächen, Mauern in Wien: Stadt Wien, Flächen-Mehrzweckkarte (CC BY 4.0; data.wien.gv.at; Lizenz-Link) | Datenquelle: Stadt Wien - data.wien.gv.at |
| Kataster | Gebäude, Straßen-, Wasser-, Wald- und Gartenflächen: Bundesamt für Eich- und Vermessungswesen, Kataster (CC BY 4.0; https://www.bev.gv.at/public.html; Lizenz-Link) | Datenquelle: bev.gv.at/public.html |
| OpenStreetMap | Schon vorplatzierte Symbole: OpenStreetMap (ODbL; openstreetmap.org; ODbL-Link) | Datenquelle: openstreetmap.org / OpenStreetMap-Mitwirkende |

Reihenfolge der Kartenzeilen: basemap.at, OpenStreetMap, BEV, Stadt Wien (die Wien-Zeile nur,
wenn Wiener Daten verwendet wurden, und nur einmal). Schlusszeile: „Keine Gewähr auf rechtliche
Angaben!“. Der erste Absatz (Angaben zur Karte) schreibt alle Abkürzungen aus.

## Offen

- Flugjahre von basemap.at je Region aus dem data.gv.at-Datensatz auslesen und in der Karte vermerken.
