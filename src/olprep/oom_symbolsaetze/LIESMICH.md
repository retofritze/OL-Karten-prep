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

Die Symbolsätze von OOM 0.9.6 sind älter als die **IOF-Revision 6 vom Jänner 2024** von
ISOM 2017-2 und ISSprOM 2019-2; OpenOrienteering hat bisher keine aktualisierten Sätze
veröffentlicht (geprüft 2026-12-05). `scripts/symbolsaetze_rev6.py` trägt die Maß- und
Farbänderungen der Revision 6 ein (2026-12-05):

- **ISOM 2017-2 (1:10 000 und 1:15 000; Maße für 1:15 000, bei 1:10 000 × 1,5):**
  104 Böschung, Hauptlinie 0,18 → 0,25 mm (104, 104.1, 104.2); 301.4 Uferlinie und 307.2
  Sumpf-Randlinie 0,18 → 0,12 mm; 308.1 Sumpf (Mindestgröße), Linien 0,10 → 0,12 mm;
  214 Fels: Farbe „Black 25% (Grey)“ → „Black 35% (Grey)“ (K 25 → 35 %).
- **ISSprOM 2019-2 (1:4 000):** 113 kleinkupiertes Gelände, Punkte 0,2 → 0,3 mm (113, 113.1,
  113.2); 210 steiniger Boden, Punkte 0,2 → 0,25 mm (210, 210.1); 415 deutliche Kulturgrenze
  0,10 → 0,15 mm; 709.1/709.2 Sperrgebiet, Randlinie 0,25 → 0,40 mm.

Noch nicht umgesetzt: neue bzw. umnummerierte Symbole der Revision 6 (105.1, 105.2, 203.1,
203.2, 533, 715; überarbeitete 509.2 und 710.1).
