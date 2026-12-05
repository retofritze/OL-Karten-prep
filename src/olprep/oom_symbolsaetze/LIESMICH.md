# Symbolsätze und Zuordnungstabellen aus OpenOrienteering Mapper 0.9.6

Kopien (mit den unten aufgeführten Änderungen) aus dem Ordner `symbol sets` von OpenOrienteering Mapper 0.9.6
(<https://www.openorienteering.org/apps/mapper/>, Quellcode: <https://github.com/OpenOrienteering/mapper>).
Sie stehen wie OpenOrienteering Mapper unter der **GNU General Public License v3.0** (siehe `LICENSE`
im Projektordner) und werden hier mitgeliefert, weil es in der Cloud keine OOM-Installation gibt
(project.md, Entscheidung 18).

- `<Maßstab>/<Symbolsatz>_<Maßstab>.omap`: Symbolsätze, Vorlage jeder erzeugten Karte
- `OSM-*.crt`: Zuordnung von OpenStreetMap-Tags zu OL-Symbolen

Mitgeliefert werden nur die Symbolsätze und Maßstäbe, die das Programm anbietet
(`ressourcen.SYMBOL_SETS`).

## Änderungen gegenüber OOM 0.9.6

Die Symbolsätze von OOM 0.9.6 sind älter als die IOF-Korrekturen von 2020 bis 2024, zuletzt die
**Revision 6 vom Jänner 2024** von ISOM 2017-2 und ISSprOM 2019-2. OpenOrienteering hat bisher keine
aktualisierten Sätze veröffentlicht (geprüft 2026-12-05). `scripts/symbolsaetze_rev6.py` bringt die
Sätze ISOM 2017-2 (1:10 000, 1:15 000) und ISSprOM 2019 (1:4 000) auf diesen Stand (2026-12-05).
Quellen: IOF-Normen, Änderungshinweise und Symbolzeichnungen im IOF-Wiki
(<https://omapwiki.orienteering.sport/>), abgeglichen mit OCAD-Symboltabellen aus der OL-Community.
Maße gelten bei ISOM für 1:15 000, im Satz 1:10 000 sind sie × 1,5 gespeichert.

**ISOM 2017-2**

- Neue bzw. umnummerierte Symbole: 105 → **105.1** Erdwall; **105.2** Stützender Erdwall (neu);
  203.1 Felsloch oder Höhle, die OOM-Variante „mit deutlichem Eingang“ heißt jetzt **203.1.1**
  (in `OSM-ISOM 2017-2.crt` angepasst); **203.2** Gefährliches Loch (neu); 513 → **513.1** Mauer;
  **513.2** Stützmauer (neu, 2022); **715** Startpunkt nach Kartenwechsel (neu, wie die anderen
  Bahnsymbole ausgeblendet).
- Maße: 104 Böschung 0,18 → 0,25 mm; 301.4 Uferlinie und 307.2 Sumpfrand 0,18 → 0,12 mm; 308.1
  Linien 0,10 → 0,12 mm; 415 deutliche Kulturgrenze 0,14 → 0,10 mm (2020); 601 blaue Nordlinien
  0,18 → 0,12 mm (2022); 709 Sperrgebiet, Schraffur 0,25 → 0,20 mm, Lücke 0,8 → 1,2 mm (2022).
- Farben: 214 Fels 25 % → 35 % Schwarz; 521 große Gebäude 65 % → 50 % Schwarz (2022).

**ISSprOM 2019**

- Neue bzw. umnummerierte Symbole: 105 → **105.1** Kleiner Erdwall (0,21 → 0,27 mm, Punkte
  0,6 → 0,7 mm); **105.2** Stützender Erdwall (neu); **533** Gebiet mit Hindernissen (neu);
  **715** Startpunkt nach Kartenwechsel (neu).
- Maße: 113 Punkte 0,2 → 0,3 mm; 210 Punkte 0,2 → 0,25 mm; 404 Punkte 0,8 → 0,7 mm; 415
  0,10 → 0,15 mm; 505 Randlinien 0,10 → 0,12 mm (2022); 509.2 Straßenbahn 0,1 mm Schwarz 50 % →
  0,08 mm Schwarz 100 %; 513.2 Mindestlänge 2,4 → 1,4 mm, Halbpunkte 0,05 mm von der Mittellinie;
  709 Schraffur 0,25 → 0,20 mm, Lücke 0,8 → 1,2 mm (2022), Randlinie 0,25 → 0,40 mm; 710.1
  Durchgang 3,0 → 4,5 mm, Linie 0,35 → 0,5 mm.
- Farben: 214 Fels 30 % → 35 % Schwarz; 521 Gebäude 60 % → 50 % Schwarz (2022).

**Noch nicht umgesetzt** (größere Umbauten): ISSprOM 2019-2 Aufteilung in 410 Vegetation: Kampf
und 411 Unpassierbare Vegetation (dunkelgrün), 512 Brücken/Unterführungen (neue Grafik), 512.3,
532 Treppe; ISOM 416 deutliche Vegetationsgrenze in Dunkelgrün; kleinere Grafikkorrekturen
(z. B. 408, 410, 514, 517); die Sätze ISMTBOM und ISSkiOM.

Zum Prüfen in OOM erzeugt `scripts/symbolmuster.py` Musterkarten mit allen geänderten Symbolen
(`output/symbolmuster/`).
