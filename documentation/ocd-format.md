# Das .ocd-Dateiformat (OCAD 12)

Stand 2026-12-27. Umsetzung: `src/olprep/ausgabe/ocd.py`, Tests: `tests/test_ocd.py`. Grundlagen:

- OCAD-Wiki, „OCAD 12 File Format“ (<https://www.ocad.com/wiki/ocad/en/index.php?title=OCAD_12_File_Format>)
- OCD-Export von OpenOrienteering Mapper 0.9.6 (GPL-3, `src/fileformats/ocd_file_export.cpp`): Vorbild für
  das Übersetzen der Symbole
- Quellcode von Purple Pen (BSD-3) und eine Beispieldatei aus OCAD 11

**Status:** Purple Pen liest Karten aller vier Symbolsätze, OOM hat eine Sprintkarte geöffnet.
In OCAD Orienteering 2020.8.7 (Testversion) sind vier Karten geprüft (2026-12-27), siehe unten.

## Aufbau

Binärdatei, little-endian: 60 Byte Kopf, danach Zeichenketten, Symbole und Objekte. Drei Ketten von
Indexblöcken (je 256 Einträge) sagen, wo sie stehen. Ein Objekt-Eintrag enthält auch ein Rechteck um
alle Punkte samt Reichweite des Symbols.

| | `.omap` | `.ocd` |
|---|---|---|
| Einheit | 1/1000 mm | 1/100 mm |
| y-Achse | nach unten | nach oben |
| Loch in einer Fläche | Kennzeichen am letzten Punkt davor | Kennzeichen am ersten Punkt des Lochs |
| Maßstab bezogen auf | Gelände (`grid_scale_factor`) | Koordinatengitter: Positionen werden umgerechnet |
| Reihenfolge der Farben | zuerst = oben | zuerst = oben |

## Zeichenketten

| Typ | Inhalt |
|---|---|
| 9 | Farbe (Name, Nummer, CMYK) |
| 8 | Hintergrundkarte (Vorlage): Datei, sichtbar, Pixelgröße, Mittelpunkt auf dem Papier, Winkel |
| 1030 | Ansicht |
| 1039 | Maßstab, Koordinaten der Papiermitte, Winkel, Koordinatensystem |
| 1061 | Kartennotizen (Text von `QUELLEN.txt`) |

- **Koordinatensystem:** Gitter 3 (Österreich) × 1000 + Zone: EPSG 31254 → 3035, 31255 → 3036, 31256 → 3038.
- **Bilder:** Sie liegen in `daten/`. OCAD findet sie dort nur über das Feld `c` mit dem relativen Ordner samt
  Schrägstrich am Ende: `orthofoto.jpg`, Feld `c` = `daten\`. In OCAD ausprobiert: `daten\orthofoto.jpg` als
  Name und `c` = `daten` ohne Schrägstrich werden nicht gefunden.

## Symbole

- **Nummern:** OCAD hat drei Nachkommastellen, 501.1 ist dort 501.100. Zusatzsymbole von OOM mit zweistelliger
  Nummer werden zu 501.010, 501.011 usw. (501.10 wäre sonst gleich 501.1).
- **Fläche mit Randlinie** (z. B. Gebäude): Flächensymbol mit Randsymbol. Ist die Randlinie kein eigenes
  Symbol, entsteht ein zusätzliches („…, Rand“).
- **Fläche mit Grundfarbe und Muster** (412) und **zwei Linien übereinander** (z. B. Eisenbahn, Schneisen): ein Symbol.
- **Ohne Entsprechung:** 502.2 (Straße mit zwei Fahrbahnen) und 511.2 (große Hochspannungsleitung) in ISOM und
  ISSkiOM werden zwei Symbole, jedes Objekt wird zwei Objekte.
- **Kleine Abweichungen:** Der Anfang von Schraffuren lässt sich in OCD nicht verschieben. Strichlängen rundet
  jedes Programm etwas anders.
- Die Symbolbildchen zeichnet das Programm selbst.

**Werte, die OCAD beim Umwandeln selbst neu berechnet** (abgeleitet aus zwei von OCAD gespeicherten Karten;
unser Schreiber rechnet gleich):

- Reichweite eines Symbols in ganzen 1/100 mm: Abstand des fernsten Punktes, gerundet, plus halbe Strichstärke;
  Kreis (Durchmesser + Breite) / 2, abgerundet.
- Farbliste in Zeichenreihenfolge: Füllung, Muster, Rand.
- Objekte mehrfarbiger Symbole haben die Farbe −1. Bei Flächen mit Randsymbol steht die Füllfarbe, und das
  Rechteck enthält keine Reichweite.
- Jedes Symbol speichert seine Position in der Datei.

## Prüfung (2026-12-26)

Purple Pen hat jedes Punkt-, Linien- und Flächensymbol der vier Symbolsätze (je ein Maßstab) einmal aus der
`.omap` und einmal aus der `.ocd` gezeichnet. Weniger als 1 % der Bildpunkte waren verschieden. Die größten
Abweichungen wurden einzeln angesehen: Sie kommen von verschobenen Musteranfängen und Strichlängen; ein Fehler
im Weingartenmuster (414) wurde dabei gefunden und behoben. Textsymbole waren nicht dabei; die Karten enthalten keine Texte.

## Prüfung in OCAD (2026-12-27)

OCAD Orienteering 2020.8.7, Testversion; je eine Sprint-, Wald-, MTB- und Skikarte:

- Beim Öffnen fragt OCAD, ob es die Datei aus dem Format 12 umwandeln soll. Das ist kein Fehler. Die
  Testversion speichert danach im eigenen, neueren Format.
- *Karte → Optimieren/reparieren* meldet bei allen vier Karten 0 reparierte und 0 gelöschte Objekte.
- Maßstab, Koordinatensystem, Koordinaten und Winkel der Sprintkarte stimmen; Bilder werden aus `daten/` geladen.
- Vergleich mit den von OCAD gespeicherten Dateien (Sprint, Wald): Alle Objekte und Koordinaten blieben gleich.
- Orthofoto ansehen: *Ansicht → Entwurfsmodus* (Schieber M für die Karte, B für die Hintergrundkarten) oder
  *Karte → Karte verbergen* (Namen aus OCADs Sprachdatei).
