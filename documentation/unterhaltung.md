# Lab Notebook – Unterhaltung mit Claude

Chronologisches Protokoll: Prompt (wörtlich) und Ergebnis von Claude.
Zwischenschritte (Tool-Aufrufe, Zwischenausgaben) sind nicht enthalten, nur die Abschlussantwort.

---

## 1 · 2026-10-28 · Projektstart und Videoanalyse

### Prompt

> Wir starten ein neues Projekt, um Karten für Orientierungslauf vorzubereiten. Bitte lege einen Ordner an "documentation" und merke dir die Projektidee in der Datei "project.md".
>
> Die Projektbeschreibung liest sich so:
> Programmieren eines Programms zur Vereinfachung des Kartenzeichnens von Orientierungslauf (OL)-Karten. Das Programm soll nach Auswählen eines Bereiches auf einer "normalen" Karte alle Vorschritte (Importieren von Luftbild, Höhenschichtenmodell, Openstreetmap-Daten, Geografisch nach Magnetisch drehen) automatische durchführen und eine Open Orienteering Mapper-Datei *.omap ausgeben.
>
> Bitte beachte: die oben beschriebenen Schritte sind in folgendem Video manuell gezeigt plus noch einiges mehr: https://www.youtube.com/watch?v=igycyNkwa_w
>
> Kannst du dieses Video analysieren und unsere weitere Planung darauf aufbauen?

### Ergebnis

Ich habe den Ordner angelegt und die Projektidee samt Videoanalyse und Planung in `documentation/project.md` festgehalten.

**Zum Video:** Ansehen kann ich ein Video nicht. Ich habe aber das automatisch erzeugte deutsche Transkript geladen und komplett gelesen. Das Video ist „Online Fortbildung: Kartenerstellung“ von ÖFOL Orienteering, rund 1:47 h lang. Was nur auf dem Bildschirm zu sehen war, etwa Menüs oder Links aus den Folien, fehlt mir deshalb.

**Was im Video für das Programm wichtig ist:**
- **Luftbild:** Das Orthofoto wird kachelweise aus dem Landes-GIS geladen, und das ist in jedem Bundesland anders geregelt. Ein GeoTIFF ist georeferenziert, ein JPG nur mit zusätzlicher Begleitdatei.
- **Koordinatensystem:** Wien liegt im Streifen M34, Steiermark und Kärnten oft in M31. Das wurde im Video nicht automatisch erkannt und musste von Hand gesucht werden.
- **Drehung nach magnetisch Nord:** Die Deklination wird in Open Orienteering Mapper abgerufen (Graz etwa 5,05°). Im Video ging das Vorzeichen zuerst schief. Genau diesen Fehler sollte das Programm vermeiden.
- **OpenStreetMap:** Der Bereich wird exportiert und in Open Orienteering Mapper importiert. Danach müssen die Objekte, die keinem OL-Symbol zugeordnet werden konnten, von Hand gelöscht werden. Auch das lässt sich automatisieren.
- **Höhenlinien:** Fertige Downloads gibt es nur in manchen Bundesländern. Ihnen fehlen die Zählkurven, die dann von Hand gesetzt werden, und der Linienabstand ist fest vorgegeben. Der Tipp im Video ist, die Linien selbst aus Laserscan-Höhendaten zu rechnen. Das sehe ich als Hauptweg für uns.
- **Nicht in unserem Umfang:** Bahnlegung in Purple Pen, das eigentliche Zeichnen in Open Orienteering Mapper und das Einpassen alter, nicht georeferenzierter Karten.

**Vorgeschlagene Planung** (Details in der Datei):
1. Eine leere `.omap` in Open Orienteering Mapper anlegen und ihr Format untersuchen, dazu die Datenquellen prüfen.
2. Erste Version als Kommandozeilenprogramm: Bereich und Maßstab eingeben, heraus kommt eine `.omap` mit Georeferenzierung, Deklination und Luftbild als Vorlage.
3. Höhenlinien aus den Höhendaten berechnen, mit Zählkurven und frei wählbarem Abstand.
4. OpenStreetMap-Daten importieren und den Symbolen zuordnen.
5. Eine Weboberfläche, auf der man den Bereich auf einer Karte aufzieht.

**Bevor wir weiterplanen, bräuchte ich von dir vier Entscheidungen:**
- **Region:** Nur Österreich, wie im Video, oder auch Deutschland und weitere Länder?
- **Kartentyp:** Nur Sprint- bzw. Schulkarten im Maßstab 1:4000 oder auch Waldkarten (1:10.000 oder 1:15.000)?
- **Bedienung:** Kommandozeile, Desktop-Programm oder Weboberfläche?
- **Technik:** Ich würde Python mit den üblichen Geodaten-Bibliotheken (GDAL, pyproj) nehmen. Passt das für dich?

Außerdem habe ich mir gemerkt, dass wir auf Deutsch arbeiten.

---

## 2 · 2026-10-28 · Entscheidungen und omap-Format

### Prompt

> *(mit zwei Screenshots: Dialog „Neue Karte erstellen“ in OOM mit Maßstab 1:10000 und Symbolsätzen Course_Design_10000 / ISMTBOM_10000 / ISOM 2017-2_10000; leerer Arbeitsbereich von OpenOrienteering Mapper 0.9.6)*
>
> Entscheidung 1: sowieso starten wir mit Österreich. Zusätzlich fokussieren wir vorerst auf Ost-Österreich (Wien, Niederösterreich), weil jedes Bundesland andere Datenportale zum Runterladen einiger Quell-Daten hat.
>
> Entscheidung 2: Mir scheint der Unterschied zwischen Sprint- und Waldkarten nicht sonderlich gross zu sein. In der Web-Oberfläche kann man daher dann den gewünschten Maßstab an, aber der weitere Workflow wird für jeden Maßstab voraussichtlich gleich ablaufen.
>
> Entscheidung 3: Das Ziel ist eine Weboberfläche. Aber so wie du es in den Planungsschritten runtergebrochen hast, können wir mit einem reinen Programmiertool bzw Kommandozeilentool beginnen, und die Weboberfläche später nachziehen.
>
> Entscheidung 4: ja, aus jetziger Sicht klingt Python + Bibliotheken sinnvoll. Lass uns weiter planen und schauen, ob wir im Zuge der Planung unsere Meinung ändern.
>
> Merke: In dem gesamten Workflow werden diverse Dateien erstellt und runtergeladen (z.B. Orthofoto als eigene Datei). D.h. das Ergebnis ist nicht nur eine *.omap Datei, sondern ein ganzer Ordner mit allen Dateien, die auch alle vom Programm Open Orienteering Mapper vernetzt gelesen werden können.
>
> Starten wir mit dem ersten Schritt:
> Wenn ich das Programm OpenOrienteering Mapper öffne und einen neuen Kurs anlegen will, kriege ich diese Auswahl: (siehe image.png anbei). Wenn ich dann eine Course Design öffne (siehe das grössere Bildanbei), dann öffnet sich ein Arbeitsbereich. Diesen leeren Arbeitsbereich habe ich im Verzeichnis "data/Leeres Course_Design_10000.omap" abgespeichert.
> Wie können wir das omap-Dateiformat analysieren, ob/wie du es schreiben kannst?

### Ergebnis

Ich kann das Format schreiben: Eine `.omap` ist reines XML und lässt sich mit Python direkt lesen und erzeugen. Die Ergebnisse stehen in `documentation/omap-format.md`, deine vier Entscheidungen und die Ordner-Vorgabe in `documentation/project.md`.

**Was in deiner Datei steckt:**
- **Kopfteil mit Georeferenzierung:** Maßstab, Koordinatensystem, Deklination und Grivation (Deklination minus Meridiankonvergenz). Die Drehung nach magnetisch Nord wird nur hier eingetragen, die gezeichneten Objekte selbst werden dafür nicht gedreht.
- **Farben und Symbole:** Der komplette Symbolsatz steckt in der Datei. Deshalb ist auch eine leere Karte rund 370 kB groß.
- **Kartenobjekte:** Koordinaten in 1/1000 mm auf dem Papier, je Punkt mit einer Zahl für Eigenschaften wie „Kurvenstart“ oder „geschlossen“.
- **Vorlagen und Ansicht:** Hier werden später das Orthofoto und andere Vorlagen eingetragen.

**Die Installation von Open Orienteering Mapper (OOM) hilft viel** (unter `C:\Program Files\OpenOrienteering Mapper 0.9.6\`):
- **Leere Kartenvorlagen:** Alle Symbolsätze liegen als leere `.omap` bei, darunter `ISSprOM 2019_4000` und `ISOM 2017-2_10000/15000`. Die nehmen wir als Grundlage und müssen keine Symbole selbst definieren.
- **OSM-Zuordnung:** `OSM-ISOM 2017-2.crt` und `OSM-ISSprOM 2019.crt` sind fertige Tabellen, die OpenStreetMap-Merkmale OL-Symbolen zuordnen. Das ist genau die Tabelle aus dem Video bei 1:03:14, und wir können sie für den OSM-Import übernehmen.
- **Beispielkarte:** `examples/complete map.omap` zeigt, wie eine echte Georeferenzierung (UTM) gespeichert wird.

**Hinweis:** `Course_Design` ist der Symbolsatz für die **Bahnlegung** (Posten, Startdreieck, nur 6 Farben), nicht fürs Kartenzeichnen. Für unsere Karten nehmen wir ISSprOM für Sprint und ISOM für Wald.

**Wie wir sicherstellen, dass ich das Format richtig schreibe:**
1. **Referenzdatei von dir:** Bitte lege in OOM eine Karte an und speichere sie unter `data/referenz_georef.omap`:
   - Neue Karte mit 1:10000 und ISOM 2017-2.
   - Unter *Karte → Georeferenzierung* EPSG 31256 (MGI / Austria GK East) eintragen, einen Referenzpunkt in Wien setzen und die Deklination abrufen.
   - Unter *Vorlagen → Vorlage öffnen* ein beliebiges georeferenziertes Orthofoto laden, also GeoTIFF oder JPG mit `.jgw`.
   - Zum Vergleich je ein Objekt zeichnen: eine Höhenlinie, einen Einzelbaum und eine Fläche.

   Daraus sehe ich genau, wie OOM EPSG-Codes und Vorlagen speichert, insbesondere ob die Pfade relativ sind. Das ist wichtig für den Ergebnisordner.
2. **Testdatei von mir:** Ich erzeuge parallel eine `.omap` (ISOM-Vorlage, georeferenziert, ein paar Testobjekte). Du öffnest sie in OOM, speicherst sie unverändert, und ich vergleiche die beiden Fassungen. Was OOM dabei ändert, zeigt mir, wo meine Datei noch nicht seinem Format entspricht.
3. **Quellcode als Nachschlagewerk:** Für Details wie die genaue Bedeutung der Punkt-Eigenschaften schaue ich im offenen OOM-Quellcode nach.

Soll ich mit der Testdatei loslegen, während du die Referenzdatei erstellst?

---

## 3 · 2026-10-28 · Spezifikationen und erste Testdatei

### Prompt

> die Spezifikation des omap-Formats habe ich runtergeladen von https://orienteering.sport/iof/mapping/ und abgelegt in "data/spec".
>
> Bitte schaue dir die Spezifikation an, ob du daraus noch etwas lernen kannst. Wenn nicht, kannst du die Dateien auch wieder löschen.
>
> Danach, erstelle die Testdatei.
> Die von mir gewünschte Referenzdatei liegt in "data/referenz_georef.omap"

### Ergebnis

Die Testdatei liegt bereit unter `output/test_stadion/test_stadion.omap`. Ob OOM sie korrekt öffnet, kann ich selbst nicht prüfen, dafür brauche ich dich.

**Zu den Spezifikationen in `data/spec`:** Das sind IOF-Vorgaben für den Karteninhalt (ISSprOM 2019-2, Best Practices Sprint 2025, Ankündigung der Überarbeitung ISSprOM 2031), nicht das omap-Dateiformat. Ein paar Punkte sind trotzdem brauchbar, deshalb habe ich die Dateien nicht gelöscht. Ich habe sie in `project.md` festgehalten:
- **Höhenlinien:** Sprint braucht 2 m oder 2,5 m Abstand.
- **Nordlinien:** Sie stehen auf Papier im Abstand von 30 mm und lassen sich automatisch erzeugen.
- **Mindestgrößen:** Die Regeln helfen später beim Aufbereiten der OSM-Daten.

Wenn dir die 18 MB im Ordner stören, kannst du sie gefahrlos löschen.

**Was ich aus deiner Referenzdatei gelernt habe** (Details in `omap-format.md`):
- **EPSG-Speicherung:** OOM schreibt den Code als `+init=epsg:31256`.
- **Relative Pfade:** OOM speichert bei Vorlagen zusätzlich einen relativen Pfad, ein verschiebbarer Ergebnisordner ist also möglich.
- **Rechnung geprüft:** Meine Rechnung für die Kartendrehung ergibt dieselben Werte wie OOM. Die Deklination für Wien beträgt heute 5,39°.
- **Unstimmigkeit in deiner Datei:** Die Deklination wurde beim Laden des Orthofotos abgerufen, und das Foto ist deshalb um 5,39° gedreht. In der Georeferenzierung der Karte selbst steht sie aber auf 0. Foto und Karte passen dort also nicht ganz zueinander. In meiner Testdatei ist sie korrekt eingetragen.

**Code:**
- `src/olprep/georef.py` rechnet Deklination und Drehung und wandelt Landeskoordinaten in Papierkoordinaten um.
- `src/olprep/omap.py` nimmt den ISOM-Symbolsatz aus deiner OOM-Installation als Vorlage und schreibt Georeferenzierung, Objekte und Vorlagen hinein.
- `scripts/make_testfile.py` erzeugt die Testdatei.

Die Python-Umgebung liegt in `.venv`, die benötigten Pakete stehen in `requirements.txt`.

**Inhalt der Testdatei** (Ernst-Happel-Stadion, 1:10000, EPSG:31256):
- Das Orthofoto liegt im Unterordner `templates/` und ist relativ zur `.omap` eingebunden.
- Ein Höhenlinien-Kreis mit 140 m Radius soll das Stadion umschließen, ein Baumsymbol markiert die Mitte.
- Ein Quadrat von 400 m als Zählkurve ist nach Gitternord ausgerichtet und sollte daher um etwa 5,3° gegen den Blattrand gedreht erscheinen.
- Eine kleine Fläche „Offenes Land“ liegt östlich des Stadions.

**Bitte in OOM prüfen:**
1. Öffnet sich die Datei ohne Fehlermeldung, und erscheint das Orthofoto?
2. Liegt der Kreis um das Stadion? Daran sieht man, ob meine Umrechnung zur Platzierung durch OOM passt.
3. Erscheint das Orthofoto gegenüber dem Blattrand gedreht?
4. Speichere die Datei danach unverändert unter `data/test_stadion_roundtrip.omap`. Ich vergleiche sie dann mit meiner Fassung.
5. Optional: Verschiebe den Ordner `output/test_stadion` woandershin. Findet OOM das Orthofoto noch?

Am unsichersten ist Punkt 1: Ich binde das Orthofoto mit dem Vermerk „georeferenziert“ und Koordinatensystem ein, ohne die Transformationsmatrix aus deiner Referenzdatei. Diese Form habe ich aus meiner Kenntnis des OOM-Quellcodes abgeleitet und noch nicht an einer echten Datei bestätigt. Falls OOM das nicht akzeptiert, kann ich die Matrix auch selbst berechnen.

---

## 4 · 2026-10-29 · Testergebnisse aus OOM, Deklinations-Warnung behoben

### Prompt

> Beim Öffnen der Datei erscheint Eine Fehlermeldung:Beim Kartenimport sind Warnmeldungen aufgetreten.
> Inkonsistente Deklination/Nadelabweichung festgestellt.

*(Ergänzung nach Unterbrechung:)*

> ad 1. Beim Öffnen der Datei erscheint Eine Fehlermeldung:
> "Beim Kartenimport sind Warnmeldungen aufgetreten.
> Inkonsistente Deklination/Nadelabweichung festgestellt."
> Aber das Orthofoto erscheint.
> ad 2. Der Kreis erscheint circa um das Stadion, ein wenig nach links versetzt.
> ad 3. ja das Orthofoto scheint ggü dem Blattrand gedreht.
> ad 4. ja, die Datei ist abgespeichert
> ad 5. OOM findet das Orthofoto. Ich hatte den Ordner nach OL-Karten-prep verschoben, aber ich habe ihn mittlerweile wieder zurrückverschoben, damit wir nicht durcheinanderkommen.

### Ergebnis

Ich habe die Deklinations-Warnung behoben und die Testdatei neu erzeugt. Ob OOM sie jetzt ohne Warnung öffnet, musst du noch prüfen.

**Ursache der Warnung:** OOM prüft beim Laden, ob Deklination = Nadelabweichung + Meridiankonvergenz ist (auf 0,01° gerundet). Die Konvergenz berechnet es dabei mit einem eigenen Näherungsverfahren und kommt am Stadion auf 0,0629°. Ich hatte mit der exakten Formel gerechnet (0,0650°). So kam ich auf 5,39°, OOM auf 5,38°. Ich habe OOMs Verfahren aus dessen Quellcode in `georef.py` nachgebaut. Damit stimmt jetzt auch der Maßstabsfaktor 1,000005 aus deiner Referenzdatei. Außerdem habe ich einen Fehler behoben, durch den `1.000005` als `1.00001` in die Datei geschrieben wurde.

**Zum Versatz des Kreises:** Das lag an meiner Stadion-Koordinate, nicht an der Umrechnung. Ich hatte sie aus dem Gedächtnis eingesetzt. Zur Kontrolle habe ich den Bereich direkt aus Orthofoto und `.jgw` ausgeschnitten, ohne OOM: Der Kreis liegt dort genauso etwa 29 m zu weit westlich wie bei dir. Meine Umrechnung und OOM stimmen also überein. Jetzt nehme ich die im Orthofoto gemessene Spielfeldmitte.

**Was dein Test bestätigt hat:**
- **Orthofoto:** Die Einbindung als georeferenzierte Vorlage, ohne Transformationsmatrix, funktioniert.
- **Relative Pfade:** OOM findet das Orthofoto auch, wenn der Ordner verschoben wird.
- **Kartenobjekte:** OOM übernimmt meine Objekte unverändert.

Die Ergebnisse stehen in `omap-format.md`.

**Bitte öffne `output/test_stadion/test_stadion.omap` noch einmal.** Erwartet wird: keine Warnung, und der Kreis liegt mittig um das Stadion. Wenn das passt, können wir die Datei als funktionierende Grundlage nehmen und mit dem nächsten Schritt weitermachen: das Orthofoto für einen gewählten Bereich automatisch laden, für Wien und Niederösterreich.

---

## 5 · 2026-10-29 · Dokumentation prüfen, Lab Notebook anlegen

### Prompt

> Es kommt keine Warnung und der Kreis liegt mittig.
>
> Bitte überprüfe, ob alle *.md-Dateien in documentation konsistent und vollständig sind. Lege ausserdem eine neue Datei "unterhaltung.md" in der du unseren thread (meinen Prompt und dein Ergebnis) reinkopierst - ich brauch das als Lab Notebook.

### Ergebnis

Damit ist die Testdatei bestätigt: keine Warnung, Kreis mittig um das Stadion. Das `.omap`-Format beherrschen wir jetzt.

**Durchsicht der Dokumentation, korrigiert:**
- **`omap-format.md`** komplett neu gegliedert. Erledigte „noch zu prüfen“-Punkte entfernt (EPSG-Schreibweise, Punkt-Flags), die überholte Aussage zum Grid-Faktor ersetzt, Abschnitte zu Vorlagen, Koordinatensystemen Ost-Österreich und zum Code ergänzt.
- **Neuer Befund dabei:** Die Symbol-IDs sind **dateispezifisch**. Im OOM-Symbolsatz hat „Offenes Land“ die ID 79, in deiner Referenzdatei die 74. Symbole müssen also immer über den ISOM-Code nachgeschlagen werden, wie es der Code bereits tut. Die Doku hatte vorher falsche IDs.
- **`project.md`:** Zeittabelle zum Video chronologisch sortiert, Phase 1 als teilweise erledigt markiert, Technik-Stack aktualisiert, Projektstruktur und nächste Schritte ergänzt.
- **Neue offene Fragen:** Niederösterreich liegt in zwei Gauß-Krüger-Streifen (M31/M34), es braucht also eine CRS-Entscheidung. Außerdem: Stichtag der Deklination. Und: genauere Datumstransformation MGI ↔ WGS84 vor dem OSM-Import klären.

**Lab Notebook:** diese Datei (`documentation/unterhaltung.md`), mit deinen Prompts wörtlich und meinen Abschlussantworten.

---

## 6 · 2026-10-31 · Ordnerstruktur, Konsistenzprüfung, Pause

### Prompt

> Bitte ja, schreibe das Lab Notebook ab jetzt automatisch weiter.
>
> Beachte bitte auch: du hast eine Ordnerstruktur mit Backslash angelegt: ist das so gedacht? z.B. "output\test_stadion". - war hier "test_stadion" eher als Unterverzeichnis von output gedacht? analog bei "src\olprep". bitte passe die Ordnernamen bzw Ordnerstruktur passend für eine Windows-Verzeichnisstruktur an.
>
> danach checke noch einmal, dass alles soweit vollständig und konsistent ist. wir schalten dann erstmal aus, und werden dann etwas später mit Schritt 2 weitermachen.

### Ergebnis

Das Lab Notebook schreibe ich ab jetzt nach jeder Runde automatisch weiter.

**Ordnerstruktur:** Es gibt keine Ordner mit Backslash im Namen. Geprüft mit `dir /s /b /ad`: `test_stadion` ist ein echter Unterordner von `output`, `olprep` ein echter Unterordner von `src`. Die Schreibweise `output\test_stadion` kommt von VS Code: Der Explorer fasst Ordner, die nur einen einzigen Unterordner enthalten, zu einer Zeile zusammen (Einstellung `explorer.compactFolders`). Eine Änderung war nicht nötig.

Die Struktur ist so beabsichtigt:
- `output\<kartenname>\`: ein Ergebnisordner pro Karte (`.omap` + `templates\`), wie in Entscheidung 5 festgelegt.
- `src\olprep\`: das Python-Paket. Die Anordnung `src\<paket>` ist die übliche Python-Konvention.

**Konsistenzprüfung:**
- Alle Dateien, auf die die Doku verweist, existieren.
- Der Generator läuft und liefert dieselben Werte wie die in OOM bestätigte Datei (Deklination 5,38°, Grivation 5,32°, Grid-Faktor 1,000005).
- In `project.md` ergänzt: Hinweis zur Ordneranzeige in VS Code und ein Abschnitt „Wiedereinstieg“ mit den Befehlen zum Neuaufsetzen und Testen.

**Stand zum Pausieren:** Phase 1 ist beim Dateiformat abgeschlossen. Weiter geht es mit Schritt 2: Datenquellen für Wien und Niederösterreich recherchieren, danach der automatische Orthofoto-Download.

---

## 7 · 2026-11-01 · Umzug auf neuen Laptop, Python-Umgebung neu aufgesetzt

### Prompt

> Ich bin mit meinem Projekt auf diesen Laptop übersiedelt. Prüfe, ob du die Daten in dem Ordner ".venv" auf diesem laptop verwenden kannst und wenn nicht, lösche sie und lade dir das richtige herunter. Lies dir auch alles andere Durch. verstehst du das Projekt oder hast du fragen? Was ist der nächste schritt. Schreibe alle Dokumentationsdateien weiterhin mit (insbesondere "unterhaltung.md").

### Ergebnis

**Die alte `.venv` war nicht verwendbar.** Sie verwies auf `C:\Python312\python.exe` vom alten Laptop, und auf diesem Laptop war gar kein Python installiert. Eine `.venv` lässt sich grundsätzlich nicht auf einen anderen Rechner kopieren, sie muss dort neu angelegt werden.

**Was ich gemacht habe:**
- Python 3.12.10 per `winget` installiert (nur für dein Benutzerkonto, ohne Admin-Rechte).
- Die alte `.venv` gelöscht, neu angelegt und die Pakete aus `requirements.txt` installiert: lxml 6.1.3, pyproj 3.8.0, pygeomag 1.1.0.
- OOM 0.9.6 liegt hier wie bisher unter `C:\Program Files\...`, die Symbolsätze werden also gefunden.
- **Testlauf erfolgreich:** `scripts\make_testfile.py` erzeugt die Testkarte wieder. Grid-Faktor 1,000005 wie bestätigt.

**Eine kleine Abweichung, kein Fehler:** Heute kommt Deklination 5,39° / Grivation 5,33° heraus statt 5,38° / 5,32°. Das liegt nur am Datum. Die Deklination wird für den heutigen Tag berechnet, und in drei Tagen ist sie von 5,3875° auf 5,3883° gestiegen und rundet jetzt auf. Mit dem Datum 29.10. kommen exakt die alten Werte heraus. Das zeigt auch, dass die offene Frage zum Stichtag der Deklination wirklich entschieden werden muss.

**Doku aktualisiert** (`project.md`): neuer Projektpfad, Anleitung zum Neuaufsetzen auf einem neuen Rechner, aktuelle Paketversionen, Hinweis zur Datumsabhängigkeit.

**Hinweis zu OneDrive:** Der Projektordner liegt jetzt in OneDrive. Die `.venv` (einige tausend Dateien) wird dadurch mitsynchronisiert, und auf jedem anderen Rechner ist sie wieder unbrauchbar. Funktioniert, kostet aber Synchronisationszeit. Falls es stört, kann ich die `.venv` außerhalb von OneDrive anlegen.

**Projektverständnis:** Ja, ich verstehe das Projekt. Ziel ist ein Programm, das für einen gewählten Bereich alle Vorarbeiten für eine OL-Karte erledigt (Orthofoto, Höhenlinien, OSM-Daten, Drehung nach magnetisch Nord) und einen Ordner mit fertiger `.omap` liefert, vorerst für Wien und Niederösterreich. Phase 1, das `.omap`-Format, ist erledigt und in OOM bestätigt.

**Nächster Schritt** (Phase 1, zweiter Teil): Datenquellen für Wien und Niederösterreich recherchieren, also Orthofoto-Dienste, Höhendaten (ALS-DGM), Kachelschema, Koordinatensystem und Lizenz, und in einer neuen Datei `documentation/datenquellen.md` festhalten. Danach folgt der automatische Orthofoto-Download für einen Bereich, der Beginn des Kommandozeilenprogramms (Phase 2).

**Drei offene Fragen** aus `project.md`, die du nicht sofort beantworten musst, die aber spätestens bei Phase 2 wichtig werden:
1. **Deklination:** Für welches Datum soll sie berechnet werden, Erstellungsdatum der Karte oder Wettkampfdatum?
2. **Koordinatensystem für Niederösterreich:** NÖ liegt in zwei Gauß-Krüger-Streifen. Je Karte den passenden Streifen nehmen oder einheitlich UTM 33N? Das entscheide ich gern nach der Datenrecherche als Vorschlag.
3. **Höhenlinien:** Immer selbst aus Höhendaten rechnen, oder fertige Downloads nutzen, wo es sie gibt?

---

## 8 · 2026-11-02 · Entscheidungen, Recherche der Datenquellen Wien/NÖ

### Prompt

> 1. Das datum soll immer am datum des kartenzeichnens sein.
> 2. Ich wäre dafür, dass es nach lage der karte ein unterschiedlicher Streifen ist, damit die karte besser passt, aber rechciere gerne noch mal un sag dann, was du für besser hältst.
> 3. Ich würde sie da, wo es welche vertig gibt, die downloads nehmen, damit es kürtzer dauert, aber wenn es aus irgendeinem grund in einem bundesland schlechte höhenlinien gibt (z.B. wenn es nur 5m-linien oder so gibt), können wir sie in dem bundesland dann auch selber rechnen.
> Bitte beginne mit dem recharchieren und mache die jeweiligen vorschläge, dann beginnen wir mit dem schritt 2.

### Ergebnis

Die Recherche ist fertig und steht in der neuen Datei `documentation/datenquellen.md`. Ich habe nicht nur die Webseiten gelesen, sondern jede Quelle direkt am Server getestet. Alle Quellen sind kostenlos und unter CC BY 4.0 nutzbar.

**Was ich empfehle:**

| | Wien | Niederösterreich |
|---|---|---|
| Orthofoto | Stadt Wien, Orthofoto 2025, bis 5–10 cm | basemap.at, ca. 20 cm (Zoom 20 nur stellenweise) |
| Höhenlinien | fertig von der Stadt Wien, 1 m Abstand | selbst rechnen |
| Geländemodell | BEV, 1 m Raster (ganz Österreich) | BEV, 1 m Raster |

**1. Deklination:** Das Programm rechnet schon jetzt mit dem Tag, an dem die Karte erzeugt wird. Ich habe das als Entscheidung in `project.md` festgehalten.

**2. Koordinatensystem: Ich stimme deinem Vorschlag zu,** also Gauß-Krüger-Streifen nach der Kartenmitte: östlich von 14°50′ M34 (EPSG:31256, ganz Wien und der größte Teil von NÖ), westlich davon M31 (EPSG:31255). Ehrlicherweise ist der Unterschied klein. Selbst die schlechteste Variante verzerrt nur 24 bis 40 cm auf einen Kilometer, also weniger als 0,1 mm auf der Karte. Für den passenden Streifen spricht trotzdem: Er ist am genauesten, in Österreich üblich, und die Wiener Höhenlinien passen ohne Umrechnung. Die Datenquellen schreiben nichts vor, weil wir das Orthofoto und das Geländemodell sowieso umrechnen müssen.

**3. Höhenlinien nach deiner Regel:**
- **Wien:** Die Stadt hat fertige Linien mit 1 m Abstand, die ich direkt für jeden Ausschnitt abfragen kann. Daraus lassen sich 1-, 2- und 5-m-Linien samt Zählkurven auswählen. Nur 2,5 m (bei Sprint erlaubt) geht damit nicht, dafür müssten wir selbst rechnen.
- **Niederösterreich:** Hier gibt es genau den „schlechten“ Fall. Das Land bietet keine freien Höhenlinien an, und die einzigen österreichweiten vom BEV haben 5 m Abstand, sind seit 2020 nicht mehr aktualisiert und im Wald bis zu ±10 m ungenau. Also rechnen wir in NÖ selbst, aus dem Laserscan-Geländemodell des BEV (1 m Raster, ±0,5 m).

**Die wichtigste Entdeckung:** Das BEV-Geländemodell liegt in Kacheln von 5 bis 11 GB vor. Das Format erlaubt aber, nur den benötigten Ausschnitt herunterzuladen. Im Test dauerte 1 km² am Stadion rund 5 Sekunden. Damit ist das eigene Rechnen der Höhenlinien in NÖ kein Zeitproblem.

**Kleine Besonderheiten**, die das Programm berücksichtigen muss:
- Die Wiener Höhenlinien liegen auf ganzen Metern über „Wiener Null“, nicht über Adria, und sind alle 2,5 km abgeschnitten. Das Programm fügt sie wieder zusammen.
- Beide Orthofoto-Dienste liefern Kacheln im Web-Mercator-System. Das Programm setzt sie zusammen und rechnet sie auf das Kartensystem um.
- Die Quellenangaben schreibt das Programm automatisch in jeden Ergebnisordner, so verlangt es die Lizenz.

**Sonst geändert:** `project.md` (Entscheidungen 6–8, Plan für Schritt 2), `omap-format.md` (weitere Koordinatensysteme), `requirements.txt` (neu: `rasterio` zum Lesen und Umrechnen von Rasterdaten).

**Schritt 2** wäre jetzt das erste Kommandozeilenprogramm: Bereich und Maßstab eingeben, heraus kommt ein Ordner mit `.omap`, richtigem Koordinatensystem und Orthofoto als Vorlage, für Wien und NÖ.

**Zwei kleine Fragen dazu:**
1. **Auflösung des Orthofotos:** Ich würde für Sprintkarten (1:4000) ca. 10 cm nehmen und für Waldkarten ca. 20 cm, damit die Dateien nicht zu groß werden. Ein km² hat bei 10 cm rund 30–60 MB. Passt das?
2. **Karten an der Grenze Wien/NÖ:** Das Wiener Orthofoto deckt vermutlich nur das Stadtgebiet ab. Ich würde es deshalb nur nehmen, wenn der ganze Kartenbereich in Wien liegt, sonst basemap.at, das ganz Österreich abdeckt. Einverstanden?

---

## 9 · 2026-11-02 · Schritt 2: erstes Kommandozeilenprogramm mit Orthofoto

### Prompt

> 1. Ich würde immer die beste verfügbare auflösung nehmen, es dauert ja nicht so viel länger.
> 2. das passt so, aber bitte prüfe es nocheinmal.
>
> Dann beginnen wir jetzt zu programmieren.

### Ergebnis

Die erste Version des Programms läuft. Aus Name, Bereich und Maßstab erzeugt es einen fertigen Kartenordner mit Orthofoto als Vorlage. Die beiden Testkarten musst du noch in OOM öffnen.

**Zu deinen zwei Punkten:**
1. **Beste Auflösung:** Dafür habe ich zuerst geprüft, was „beste“ wirklich heißt. Wien bietet zwar 5 cm (Zoom 21) an, aber diese Stufe ist großteils nur hochgerechnet und bringt kaum neue Details, bei vierfacher Datenmenge. Die beste echte Auflösung ist **10 cm in Wien**. Bei **basemap.at** sind es 10 cm, wo vorhanden, sonst 20 cm. Im NÖ-Test (Waidhofen) waren es 20 cm.
2. **Grenze Wien/NÖ, nochmals geprüft:** Meine Vermutung war falsch. Das Wiener Orthofoto reicht etwa 1–2 km über die Stadtgrenze hinaus, mit echten Bildern in Klosterneuburg, Schwechat und Perchtoldsdorf, aber nicht mehr in Mödling. Dahinter liefert der Server einfach keine Kacheln. Die Regel ist deshalb jetzt noch besser: **Das Programm nimmt das Wiener Orthofoto, wenn es den ganzen Bereich abdeckt, sonst basemap.at.** Das prüft es selbst.

**So benutzt du es:**
```powershell
.\.venv\Scripts\python.exe scripts\make_map.py stadion --bbox 16.415 48.203 16.427 48.211 --scale 4000
```
`--bbox` ist der Bereich als West, Süd, Ost, Nord in Grad. Den Maßstab kannst du als 4000 (Sprint, ISSprOM), 10000 oder 15000 (Wald, ISOM) angeben.

**Was das Programm macht:**
- **Koordinatensystem:** wählt den Gauß-Krüger-Streifen nach der Kartenmitte und berechnet Deklination und Drehung für heute.
- **Orthofoto:** lädt die Bildkacheln, setzt sie zusammen, rechnet sie ins Kartensystem um und speichert sie als `templates/orthofoto.jpg` mit `.jgw`, also in der Form, die in OOM schon funktioniert hat.
- **Quellenangaben:** schreibt sie in die Kartennotizen der `.omap` und in `QUELLEN.txt`.
- **Zwischenspeicher:** Geladene Kacheln landen im Ordner `cache/`. Ein zweiter Lauf für dieselbe Gegend geht deshalb sofort.

**Getestet:**
- **Stadion** (Wien, 1:4000, rund 900 × 900 m): Wiener Orthofoto mit 10 cm, 18 MB, 25 Sekunden. Ich habe das Ergebnis mit dem Original-Orthofoto der Stadt Wien verglichen. Es gibt keinen messbaren Versatz.
- **Waidhofen an der Ybbs** (westliches NÖ, 1:10000, rund 1,2 × 1,1 km): automatisch Streifen M31 und basemap.at mit 20 cm, 9 MB, 12 Sekunden. Das Bild zeigt die Altstadt an der Ybbs, liegt also richtig.

**Unterwegs behoben:** Der erste Lauf brach nach etwa 900 Kacheln ab, weil für jede Kachel eine neue Verbindung aufgebaut wurde. Jetzt wird eine Verbindung wiederverwendet. Das ist etwa zehnmal schneller und läuft stabil.

**Neu:** `src/olprep/orthofoto.py`, `src/olprep/build.py`, `scripts/make_map.py`. Neues Paket `requests` in `requirements.txt`. Die Doku ist aktualisiert (`project.md`, `datenquellen.md`, `omap-format.md`).

**Bitte in OOM prüfen:**
1. `output\stadion\stadion.omap` öffnen: keine Warnung? Orthofoto scharf und gegenüber dem Blattrand leicht gedreht?
2. `output\waidhofen_ybbs\waidhofen_ybbs.omap` öffnen: dasselbe, Drehung hier etwas kleiner (ca. 4°).
3. Unter *Karte → Kartennotizen* sollten die Quellenangaben stehen.
4. Läuft OOM mit den großen Bildern flüssig?

Wenn das passt, geht es mit Schritt 3 weiter, den Höhenlinien.

---

## 10 · 2026-11-02 · Test in OOM bestanden, Lizenzhinweis ergänzt

### Prompt

> Stadion: Es erscheint keinen Warnung und das Orthofoto ist gedreht un scharf. Ich kann die Linien auf der Leichtatletikbahn neben dem stadion gut erkennen.
> Waidhofen/Ybbs: Dasselbe, die Schwellen der Schienen sind zwar nicht so gut zu erkennen (Vermutlich weil sie eine ähnlich Farbe wie der Schotter haben), aber die Markierunge auf der Fahrbahn erkennt man gut.
> 3. Quellenangaben: Sowohl unter den Kartennotizen alsauch im txt stehen die Quellenangaben. Ich fände es gut, wenn wir ins txt und in die Kartennotizen noch reinschreiben würden, dass CC BY 4.0 namensnennung heißt und die quellen unbedingt auch auf der Karte stehen müssen. Das können wir später auch nochmal auf der Website Schreiben.
> 4. OOM Läuft flüssig ohne Probleme.

### Ergebnis

Damit ist Schritt 2 bestätigt: Beide Karten öffnen sich in OOM ohne Warnung, das Orthofoto ist scharf, richtig gedreht und läuft flüssig. Bei den Schwellen in Waidhofen liegt es wohl an den 20 cm von basemap.at und dem ähnlich gefärbten Schotter. Besser geht es dort mit den freien Daten nicht.

**Lizenzhinweis ergänzt:** In den Kartennotizen und in `QUELLEN.txt` steht jetzt unter den Datenquellen:

> WICHTIG – Lizenz CC BY 4.0 (Namensnennung):
> Die Daten dürfen frei verwendet werden, auch kommerziell, aber nur mit Nennung der Quelle.
> Die oben genannten Datenquellen MÜSSEN deshalb auf der fertigen Karte stehen
> (z. B. im Kartenrand beim Impressum), auch auf jedem Ausdruck und jeder veröffentlichten Version.
> Lizenztext: https://creativecommons.org/licenses/by/4.0/deed.de

Beide Testkarten sind damit neu erzeugt. Den Hinweis für die spätere Website habe ich in `project.md` vorgemerkt.

**Nächster Schritt 3: Höhenlinien.**
- **Wien:** fertige 1-m-Linien der Stadt laden, an den Kachelgrenzen zusammenfügen, den gewünschten Abstand auswählen und als Höhenlinien und Zählkurven in die Karte schreiben.
- **NÖ:** Ausschnitt aus dem BEV-Geländemodell laden und die Linien selbst berechnen, geglättet und ohne Mini-Schnipsel.
- **Abstand:** Ich schlage als Standard 2,5 m für Sprint (1:4000) und 5 m für Wald vor, frei wählbar mit `--aequidistanz`. Für Wien heißt 2,5 m: selbst rechnen, weil die fertigen Linien nur ganze Meter haben.

---

## 11 · 2026-11-02 · Lab Notebook geprüft, Ablauf der Website festgelegt

### Prompt

> Ich habe wohl unabsichtlich in unterhaltung.md ein paar tasten gedrückt, als ich es gelesen habe. Falls du da etwas falsches findest, lösche es bitte wieder raus, ich wollte nichts verändern.
>
> Ich würde mir den Ablauf auf der Website später so vorstellen:
> 1. Bereich auswählen
> 2. Symbolsatz für später in OOM auswählen (das muss man ja immer beim erstellen einer neuen karte in OOM am anfang auswählen)
> 3. Maßstab auswählen
> 4. Äqidistanz wählen (abstand zwischen den Höhenlinien)
> 5. Zählkurvenabstand Wähen
> 6. noch mehr sachen auswählen, auf die wir später draufkommen, dass wir sie vom Benutzer wissen müssen
> ?. Download
>
> Dadurch kann der Nutzer viel selbst einstellen und das Programm kann für viele verschiedene Karten verwendet werden. Je nachdem rechnen wir die Höhenkurven dann selbst oder nehmen die fertigen.

### Ergebnis

**Lab Notebook:** Ich habe `unterhaltung.md` komplett durchgesehen und nichts Falsches gefunden. Alle Einträge stimmen mit dem überein, was ich geschrieben habe. Auch unsichtbare Zeichen oder Leerzeichen am Zeilenende gibt es keine. Es war also nichts zu löschen.

**Ablauf der Website:** Ich habe ihn in `project.md` festgehalten, mit dem jeweils passenden Schalter im Kommandozeilenprogramm. Bereich und Maßstab gibt es schon. Symbolsatz, Äquidistanz und Zählkurvenabstand kommen mit Schritt 3 dazu.

**Eine Abhängigkeit, die die Website beachten muss:** Symbolsatz und Maßstab hängen zusammen. OOM liefert jeden Symbolsatz nur für bestimmte Maßstäbe mit:
- ISSprOM (Sprint): nur 1:4000
- ISOM (Wald): 1:10000 und 1:15000
- ISMTBOM (Mountainbike-OL): 1:5000 bis 1:20000
- ISSkiOM (Ski-OL): 1:5000 bis 1:15000

Deshalb ist deine Reihenfolge genau richtig: Erst den Symbolsatz wählen, dann zeigt die Website nur noch die passenden Maßstäbe.

**Für Schritt 6** habe ich schon Kandidaten vorgemerkt: Orthofoto-Jahrgang (Wien hat 2014–2025), OSM-Import ja/nein, Nordlinien sowie Schummerung als zusätzliche Vorlage.

**Höhenlinien nach deinem Prinzip:** Das Programm entscheidet selbst. In Wien nimmt es die fertigen Linien, wenn die Äquidistanz ganze Meter hat (1, 2, 5 m …) und der Bereich abgedeckt ist. Sonst rechnet es selbst aus dem BEV-Geländemodell, also bei 2,5 m oder in NÖ. Als Vorgabe, wenn die*der Benutzer*in nichts wählt: 2,5 m für Sprint, 5 m für Wald, Zählkurve jede 5. Linie.

Soll ich mit Schritt 3 (Höhenlinien) loslegen?

---

## 12 · 2026-11-02 · Schritt 3: Höhenlinien

### Prompt

> Ja gerne, beginne mit schritt drei, also den Höhenlinien.

### Ergebnis

Die Höhenlinien sind drin. Das Programm erzeugt jetzt Karten mit Orthofoto **und** Höhenlinien samt Zählkurven. In OOM musst du sie noch prüfen.

**Neue Einstellungen** (wie in deinem Ablauf für die Website):
```powershell
.\.venv\Scripts\python.exe scripts\make_map.py stadion_2m --bbox 16.415 48.203 16.427 48.211 --scale 4000 --aequidistanz 2 --zaehlkurve 10
```
- `--symbolsatz`: ISSprOM 2019, ISOM 2017-2, ISMTBOM oder ISSkiOM 2019. Passt er nicht zum Maßstab, kommt eine verständliche Fehlermeldung, z. B. „ISOM 2017-2 gibt es nur für 1:10000, 1:15000“.
- `--aequidistanz`: Abstand der Höhenlinien, ohne Angabe 2,5 m bei Sprint und sonst 5 m.
- `--zaehlkurve`: Abstand der Zählkurven, ohne Angabe jede 5. Linie. Er muss ein Vielfaches der Äquidistanz sein.

**Wie das Programm entscheidet, nach deinem Prinzip:**
- **Fertige Wiener Linien**, wenn der Bereich ganz in Wien liegt (geprüft an der Stadtgrenze) und Äquidistanz und Zählkurve ganze Meter sind. Die an den Kachelgrenzen zerschnittenen Linien werden wieder zusammengefügt.
- **Sonst selbst gerechnet** aus dem BEV-Geländemodell. Nur der nötige Ausschnitt wird geladen, dann geglättet, die Linien berechnet und vereinfacht, und Mini-Schnipsel fallen weg.
- **Glättung** und Mindestlänge richten sich nach dem Maßstab: Bei 1:10000 wird stärker geglättet als bei 1:4000, weil auf dem Papier weniger Platz ist.

**Getestet, mit nachgezeichneten Linien auf dem Orthofoto kontrolliert:**
- **Waidhofen/Ybbs** (1:10000, 5 m, selbst gerechnet): 97 Linien, die schön dem Ybbstal und den Hängen folgen. 22 Sekunden.
- **Stadion** (1:4000, 2,5 m, selbst gerechnet): Der Prater ist fast flach. Es gibt deshalb nur wenige Linien, vor allem um Böschungen und Baugruben. Das stimmt so.
- **Stadion** (2 m, fertige Wiener Linien): ähnliches Bild, die Zählkurve liegt am Heustadelwasser.
- **Höhen geprüft:** An 3852 Punkten liegt das BEV-Geländemodell im Mittel 0,53 m unter den Wiener Linien. Das ist der bekannte Unterschied zwischen zwei Höhensystemen (europäisch gegenüber „Meter über Adria“). Die Form der Linien stimmt überein.

**Neu:** `src/olprep/hoehenlinien.py`. In `requirements.txt` kommen `shapely`, `contourpy` und `scipy` dazu. `QUELLEN.txt` nennt jetzt auch die Höhendaten, und wie die Linien entstanden sind.

**Bitte in OOM prüfen:**
1. `output\waidhofen_ybbs\waidhofen_ybbs.omap`: Erscheinen die Höhenlinien als braune Linien, die Zählkurven dicker? Passen sie zum Gelände im Orthofoto?
2. Sind die Linien zu glatt, zu zackig oder genau richtig? Daran stelle ich die Glättung ein.
3. `output\stadion\stadion.omap` (2,5 m, selbst gerechnet) und `output\stadion_2m\stadion_2m.omap` (2 m, fertige Wiener Linien): Fällt dir ein Unterschied auf?
4. Läuft OOM mit den vielen Linien weiterhin flüssig?

---

## 13 · 2026-11-02 · Höhenlinien in OOM bestätigt

### Prompt

> 1. Waidhofen/Ybbs: Die Höhenlinien sind Braun, die Zählkurven Dicker und sie passen zum Gelände.
> 2. Glättung: Die Linien sind genau richtig.
> 3. Stadion: Die linien sind teils sehr anders, was aber vermutlich am flachen gebiet und der unterschiedlichen Höhe (über Adria, über Wien Mittelpunkt).
> 4. OOM Läuft flüssig.

### Ergebnis

Damit ist Schritt 3 abgeschlossen: Die Höhenlinien passen zum Gelände, die Glättung bleibt so, und OOM läuft flüssig.

**Zum Stadion:** Deine Vermutung stimmt. Drei Dinge kommen zusammen:
- **Andere Abstände:** 2 m gegenüber 2,5 m. Es sind also großteils gar nicht dieselben Höhen.
- **Anderer Nullpunkt:** Die Wiener Linien zählen ab „Wiener Null“. Das ist kein Mittelpunkt der Stadt, sondern eine Bezugshöhe: der Nullpunkt des alten Donaupegels, 156,68 m über Adria. Die selbst gerechneten Linien zählen ab Adria. Dazu kommt der Unterschied von etwa 0,5 m zwischen den Höhensystemen.
- **Flaches Gelände:** Im Prater verschiebt schon ein halber Meter Höhenunterschied eine Linie um viele Meter. In hügeligem Gelände wie Waidhofen wären die Unterschiede kaum zu sehen.

Für eine Sprintkarte im Prater sind beide Varianten brauchbar. Wirklich wichtig für die Karte sind dort die Böschungen, und die zeigen beide.

**Stand:** Die Karte enthält jetzt Georeferenzierung, Drehung nach magnetisch Nord, Orthofoto, Höhenlinien und Zählkurven, für Wien und NÖ, mit wählbarem Symbolsatz, Maßstab, Äquidistanz und Zählkurvenabstand.

**Nächster Schritt 4: OpenStreetMap-Import.**
- OSM-Daten für den Bereich laden: Gebäude, Wege, Straßen, Gewässer, Zäune …
- Mit den Zuordnungstabellen, die OOM schon mitbringt (dieselbe Tabelle wie im Video), den OL-Symbolen zuordnen.
- Alles weglassen, was keinem Symbol entspricht. Das ersetzt das händische Löschen aus dem Video.
- Davor kläre ich noch eine technische Kleinigkeit zur Umrechnung der OSM-Koordinaten (Unterschied bis ca. 1 m), damit die Umrechnung nicht noch einen Versatz zu den Ungenauigkeiten der OSM-Daten selbst hinzufügt.

---

## 14 · 2026-11-02 · Schritt 4: OpenStreetMap-Import

### Prompt

> Ja, bitte beginne.

### Ergebnis

Der OSM-Import läuft. Die Karten enthalten jetzt zusätzlich Gebäude, Straßen, Wege, Zäune, Gewässer, Bäume und mehr, schon den OL-Symbolen zugeordnet. In OOM musst du sie noch prüfen.

**Wie es funktioniert:**
- **Zuordnung:** Das Programm verwendet genau die Tabellen, die OOM mitbringt, also dieselbe Zuordnung wie im Video. Nicht Zuordenbares wird gar nicht erst übernommen. Das händische Löschen aus dem Video entfällt.
- **Symbolsätze:** Es gibt eine Tabelle für ISSprOM, ISOM und ISSkiOM. Für ISMTBOM (Mountainbike-OL) liefert OOM keine, dort gibt es vorerst keinen OSM-Import.
- **OSM-Merkmale:** Jedes Objekt behält seine OSM-Merkmale, z. B. `building=yes`. In OOM kann man damit gezielt Objekte auswählen.
- **Flächen mit Löchern** (Wald mit Lichtung, Gebäude mit Innenhof) werden richtig übernommen.
- **Abschalten:** mit `--kein-osm`.
- Die OSM-Rohdaten bleiben im Ergebnisordner unter `daten/osm.json`. In `QUELLEN.txt` steht zusätzlich der OSM-Lizenzhinweis („© OpenStreetMap-Mitwirkende“ muss auf die Karte).

**Die Umrechnung der Koordinaten ist geklärt:** Für die Umrechnung zwischen GPS-Koordinaten und dem österreichischen System gibt es zwei Verfahren, die bis zu ca. 1 m auseinanderliegen. Das Orthofoto verwendet nachweislich das Standardverfahren, denn es passt ohne Versatz zum Original der Stadt Wien. Viele OSM-Daten sind von genau diesen Luftbildern abgezeichnet. Ich verwende deshalb überall dasselbe Verfahren, damit OSM und Orthofoto zueinander passen.

**Unterwegs gab es zwei Probleme:**
- **Overpass war gestört**, also der übliche Dienst zum Abfragen von OSM-Daten. Auch dessen Statusseite antwortete mit Fehlern. Ich habe deshalb einen Ersatzweg über die offizielle OSM-Schnittstelle eingebaut. Beide Wege kamen beim Testen zum Einsatz und liefern fürs Stadion genau dieselben 1960 Objekte.
- **Ein Fehler von mir:** Beim ersten Lauf hieß die Kartendatei „403 Rough open land.omap“, weil ich einen Variablennamen doppelt verwendet hatte. Das ist behoben und die falsche Datei gelöscht.

**Getestet**, mit den Objekten aus der `.omap` auf dem Orthofoto nachgezeichnet:
- **Stadion** (ISSprOM): 1960 Objekte, darunter 121 Gebäude und 1080 Bäume, weil in Wien der städtische Baumkataster in OSM eingetragen ist. Der Stadionumriss liegt genau auf dem Luftbild.
- **Waidhofen** (ISOM): 3129 Objekte, darunter 1445 Gebäude, Straßen, Wege und Bach. Die Gebäude sitzen auf den Dächern, die Straßen auf den Fahrbahnen.

**Bitte in OOM prüfen:**
1. `output\stadion\stadion.omap` und `output\waidhofen_ybbs\waidhofen_ybbs.omap` öffnen: Kommt keine Warnung? Sind Gebäude, Straßen und Wege da und passen zum Orthofoto?
2. Ein Objekt anklicken und unter *Bearbeiten → Tags* (bzw. im Tag-Fenster) nachsehen: Stehen dort die OSM-Merkmale? Das Format dafür kenne ich nur aus dem OOM-Quellcode, hier ist dein Test die Bestätigung.
3. Wie wirken die 1080 Bäume am Stadion? Falls sie stören, kann ich eine Einstellung „OSM-Einzelbäume ja/nein“ einbauen.
4. Fällt dir eine Zuordnung auf, die nicht passt? Z. B. ordnet die OOM-Tabelle Wohngebiete (`landuse=residential`) dem olivgrünen „Betreten verboten“ (520) zu.

---

## 15 · 2026-11-02 · Overpass erklärt, Wald weiß, Test in ganz Österreich

### Prompt

> Könntest du mir das mit dem Overpass nocheinmal erklären. Ich habe das nicht ganz verstanden.
>
> Trotzdem zu den Punkten, damit wir nachher gleich weiterarbeiten können:
> 1. Es kommt keine Warnung und alles passt zusammen.
> 2. Was ist das Tag-Fenster und wie öffne ich es. Ich kenne es nicht. Was sollte dort stehen?
> Ich würde die Bäume lassen. Man kann ja immernoch alle Bäume markieren und die dann löschen, aber ich finde es passt so.
> 4. Das Siedlungsgebiet passt, aber der Wald wird immer hellgrün (leichte Laufbehinderung) und nicht weiß (keine Laufbehinderung) dargestellt und in Waidhofen an der Ybbs sind die Häuser schwarz wie bei einer Waldkarte. Hast du da die Wald-Tabelle oder die Sprint-Tabelle genommen. Wenn es die Wald-Tabelle war passt alles, aber wenn es die Sprint-Tabelle war ändere das bitte noch auf das graue Gebäude-Symbol.
>
> Gibt es nach diesen Änderungen noch etwas zu machen oder können wir das ganze schon auf ganz Österreich erweitern?

### Ergebnis

**Overpass, einfach erklärt:** OpenStreetMap ist eine riesige Datenbank. Um daraus nur „alle Gebäude, Wege und Wälder in diesem Rechteck“ zu bekommen, gibt es zwei Zugänge:
- **Overpass** ist ein eigener Abfragedienst, gebaut genau für solche Leseabfragen. Er ist der vorgesehene Weg, wird aber von Freiwilligen betrieben und ist oft überlastet. Heute war er die meiste Zeit gestört.
- **Die OSM-Schnittstelle** ist eigentlich für Programme gedacht, mit denen man OSM bearbeitet. Sie liefert für ein kleines Rechteck einfach alles, was dort liegt. Für unsere kleinen Kartenbereiche ist das in Ordnung. Für große Abfragen oder sehr viele Benutzer*innen sollte man sie aber nicht verwenden.

Das Programm fragt deshalb zuerst Overpass und nimmt, wenn das nicht antwortet, automatisch die OSM-Schnittstelle. Für dich ändert sich nichts, das Ergebnis ist dasselbe. Für die spätere Website sollten wir das im Auge behalten.

**2. Das Tag-Fenster:** Jedes Objekt in OOM kann Zusatzinfos als Paare „Schlüssel = Wert“ tragen, sogenannte Tags. Das Programm schreibt dort die OSM-Merkmale hinein, bei einem Gebäude z. B. `building = yes`, `osm_id = way/12345678` und eventuell `name` oder Adresse. In OOM 0.9.6 öffnest du das Fenster über das Menü **Ansicht → Tag-Editor** (ich habe OOM hier nicht offen und kann den Menüpunkt nicht nachsehen; falls er dort nicht ist, bitte kurz melden). Dann ein Objekt anklicken, und im Fenster erscheinen seine Tags. Nützlich ist das z. B., um später alle Objekte mit `landuse = residential` auf einmal auszuwählen.

**3. Bäume:** bleiben wie sie sind.

**4. Zur Tabelle:** Waidhofen wurde mit 1:10000 erzeugt, also mit dem Waldkarten-Symbolsatz ISOM und der **Wald-Tabelle**. Schwarze Gebäude sind dort richtig. Das Stadion (1:4000, ISSprOM) hat die Sprint-Tabelle und graue Gebäude.

**Wald ist jetzt weiß:** Die OOM-Tabelle macht aus jedem OSM-Wald hellgrünen „langsam belaufbaren“ Wald. Ich habe das geändert: Wald wird jetzt weiß (405). Nur Wald, der in OSM ausdrücklich als dicht oder jung (dunkleres Grün) bzw. licht (gelb-weiß gerastert) eingetragen ist, behält sein eigenes Symbol. Beide Testkarten sind neu erzeugt.

**Ganz Österreich: Das geht schon jetzt.** Die Quellen, die wir gewählt haben, sind alle österreichweit: basemap.at, das BEV-Geländemodell und OSM. Ich habe das mit einer Karte bei **Innsbruck (Hungerburg, 1:10000)** getestet. Das Programm hat automatisch den westlichen Streifen M28 gewählt, den wir bisher nie benutzt hatten. Die Höhenlinien zwischen 602 und 1362 m passen schön zur Nordkette und zur Sillschlucht, und dazu kommen 970 OSM-Objekte. Nur Wien hat Extras (10-cm-Orthofoto, fertige Höhenlinien). Bessere Landesdaten anderer Bundesländer könnten wir später ergänzen, nötig sind sie nicht.

Unterwegs bei Innsbruck eine kleine Bereinigung: Eine große Waldfläche aus 55 Teilen erzeugte eine harmlose Warnung. Ich habe nachgeprüft, dass die Fläche trotzdem vollständig ist (1204 ha), und die Warnung unterdrückt.

**Was noch offen ist:**
- **Kurz in OOM:** `output\innsbruck_hungerburg\innsbruck_hungerburg.omap` öffnen und die Tags ansehen.
- **Der große nächste Schritt ist die Weboberfläche (Phase 5)**: Bereich auf einer Karte aufziehen, die Einstellungen wählen, den fertigen Ordner als ZIP herunterladen. Bisher geht alles nur über die Kommandozeile.
- **Kleinere Extras**, die wir davor oder danach machen können: Nordlinien automatisch einzeichnen (laut IOF alle 30 mm auf dem Papier), Schummerung als zusätzliche Vorlage (macht das Gelände plastisch sichtbar), Wahl des Orthofoto-Jahrgangs.

---

## 16 · 2026-11-02 · Nordlinien, Schummerung, ein gemeinsamer Datenordner

### Prompt

> *(mit Bildschirmfoto des Anmerkungseditors: `landuse = meadow`, `osm_id = way/807912677`)*
>
> Ja, im Tag-Fenster (in der deutschen Version Anmerkungseditor) Steht Etwas Drinnen (siehe beigefügtes Bild).
>
> Ich würde noch die Nordlinien und die Schummerung machen. Die Orthofotho-Jahrgangsauswahl hätte ich nicht gemacht, ich würde einfach immer das neueste nehmen. Außerdem sind im Ergebnissordner zwei Unterordner mit Daten. Im einen ist das Orthofoto und im anderen sind die OSM Daten. Könnten wir das alles in einen Ordner geben?

### Ergebnis

Danke, damit sind auch die Tags bestätigt. Ich habe mir gemerkt, dass das Fenster im deutschen OOM „Anmerkungseditor“ heißt.

**Neu in jeder Karte:**
- **Nordlinien:** Abstand und Symbol stehen in den Symbolbeschreibungen von OOM, und so setze ich sie um. Bei Sprint (ISSprOM) 30 mm auf dem Papier, also 120 m bei 1:4000. Bei Wald (ISOM) 300 m im Gelände, das sind 30 mm bei 1:10000 und 20 mm bei 1:15000. Die Linien gehen durch die Kartenmitte und decken den ganzen Bereich ab. Wo sie wichtige Details verdecken, kann man sie in OOM wie gewohnt unterbrechen.
- **Schummerung:** Aus dem Laserscan-Geländemodell berechnet, mit Licht aus Nordwesten wie in der Kartografie üblich. Sie liegt als zweite Vorlage in der Karte, ist aber **anfangs ausgeblendet**, sonst würde sie das Orthofoto verdecken. In OOM schaltest du sie in der Vorlagenliste ein. Man sieht darauf Rinnen, Böschungen, Wege und kleine Hügel, auch unter Bäumen, wo das Orthofoto nichts zeigt.
- **Ein gemeinsamer Ordner:** Alles liegt jetzt in `daten/`: Orthofoto, Schummerung und OSM-Rohdaten. Daneben gibt es nur die `.omap` und `QUELLEN.txt`.
- **Orthofoto:** Wie gewünscht ohne Jahrgangsauswahl, das Programm nimmt immer das neueste.

**Ein Fehler, den ich selbst gefunden und behoben habe:** Bei der Schummerung kam das Licht zuerst von Südwesten statt von Nordwesten. Die verbreitete Formel, die ich verwendet hatte, setzt eine andere Achsenrichtung voraus. Aufgefallen ist es mir bei einem Test mit einem künstlichen Hügel. Jetzt ist die Nordwestseite am hellsten und die Südostseite am dunkelsten. Das ist wichtig, denn bei Licht „von unten“ wirken Hügel wie Mulden.

**Ein Fehler, den ich dir sagen muss:** Beim Neuerzeugen habe ich den Ordner `innsbruck_hungerburg` gelöscht, während die Karte bei dir in OOM offen war, mit ungespeicherten Änderungen (Sternchen im Titel). Ich hätte vorher prüfen sollen, ob sie offen ist. Die Karte ist neu erzeugt. Bitte schließ die alte Fassung in OOM **ohne zu speichern**, außer du hast bewusst etwas daran geändert. Ab jetzt prüfe ich vor dem Löschen eines Kartenordners, ob OOM die Datei offen hat.

**Neu erzeugt:** alle vier Testkarten (`stadion`, `stadion_2m`, `waidhofen_ybbs`, `innsbruck_hungerburg`).

**Bitte in OOM prüfen** (z. B. Innsbruck, dort sieht man am meisten):
1. Sind die Nordlinien da, schwarz und parallel zum seitlichen Blattrand? (OOM hat auch blaue Varianten. Falls dir die lieber sind, stelle ich um.)
2. In der Vorlagenliste die Schummerung einschalten: Wirkt das Gelände plastisch, und passt sie zu den Höhenlinien?
3. Passt die neue Ordnerstruktur so?

---

## 17 · 2026-11-02 · Nordlinien entfernt, Dokumentation geprüft, Pause

### Prompt

> Die Nordlinien würde Ich doch weglassen, Es gibt ja von OOM Das Symbol Nordlinien-Raster (601.2 und 601.4), Das ist nicht aufwändig zu zeichnen und der Benutzer kann dann delber zwischen schwarz und blau entscheiden. Die Schummerung Stimmt mit den Nordlinien Überein und die Ordnerstruktur passt jetzt.
>
> Ich würde jetzt eine Pause machen. Prüfe, ob alle Dokumentationsdateien vollständig sind und alles bereit zum schließen ist.

### Ergebnis

**Nordlinien entfernt:** Das Programm zeichnet keine Nordlinien mehr, und `nordlinien.py` ist gelöscht. Als Entscheidung 14 in `project.md` steht jetzt: Die*der Benutzer*in zeichnet sie selbst mit dem Nordlinien-Raster von OOM. Bei Wald (ISOM) ist das 601.2 schwarz bzw. 601.4 blau, bei Sprint (ISSprOM) 601.1 bzw. 601.6. Vor dem Neuerzeugen habe ich geprüft, dass OOM keine der Karten offen hatte. Alle vier Testkarten sind ohne Nordlinien neu erzeugt.

**Schummerung und Ordnerstruktur** passen laut deinem Test. (Ich nehme an, du meintest, dass die Schummerung mit den *Höhen*linien übereinstimmt, so habe ich es festgehalten.)

**Dokumentation geprüft und bereinigt:**
- **`project.md`:** Veraltetes korrigiert: Nordlinien, alter Ordner `templates/`, „geplant: shapely“, Pipeline-Skizze. Alle Entscheidungen 1–15 stehen jetzt gesammelt bei den Entscheidungen. Neu ist der Abschnitt „Stand und nächste Schritte“ mit Übersicht, Testkarten und dem Plan für die Website.
- **`omap-format.md`:** Die zerrissene Tabelle der Koordinatensysteme ist repariert (jetzt mit M28 für Westösterreich). Die neuen Module und das Format der Zuordnungstabellen sind ergänzt.
- **`datenquellen.md`:** Ergänzt, dass die Quellen außerhalb Wiens für ganz Österreich gelten. Erledigte offene Punkte sind abgehakt, die Liste der Quellenangaben ist aktualisiert.
- **Automatische Prüfung:** Der ganze Code lässt sich fehlerfrei übersetzen, alle verwendeten Pakete stehen in `requirements.txt` (`numpy` ausdrücklich ergänzt), und alle Dateien, auf die die Doku verweist, existieren.

**Stand zum Pausieren:** Die Phasen 1–4 sind fertig und in OOM bestätigt. Das Kommandozeilenprogramm erzeugt für einen Bereich in ganz Österreich einen Kartenordner mit Georeferenzierung, Orthofoto, Höhenlinien, Schummerung und OSM-Objekten.

**Weiter geht es mit der Weboberfläche (Phase 5).** Vorher ist eine Frage zu klären: Soll die Website nur lokal auf dem eigenen Rechner laufen, oder öffentlich im Internet für viele Benutzer*innen? Davon hängen Technik, Aufwand und die Nutzung der Datendienste ab.

---

## 18 · 2026-11-10 · Welches Modell für die Architektur-Beratung?

### Prompt

> Ich würde gerne die Architektur des Programms mit dir durchdenken. Sowieso würden wir die Webseite (zur Darstellung und Interaktion) von der Logik trennen; aber vielleicht wollen wir die Logik auch noch weiter unterteilen? - Welches Modell kann uns bei dieser Fragestellung am besten beraten: Opus oder Fable?

### Ergebnis

**Kurz: Für diese Frage reicht Opus 5.5 gut aus.**

- **Fable 5.1** ist laut Anthropic das leistungsfähigste allgemein verfügbare Modell. Es ist gedacht für die anspruchsvollsten Denkaufgaben und für lange, selbstständige Arbeitsaufträge. Es kostet etwa das 2,5-Fache von Opus 5.5 (laut API-Preisliste 10/50 $ statt 4/20 $ je Million Tokens; in Claude Code verbraucht es entsprechend schneller das Nutzungskontingent) und antwortet bei schwierigen Aufgaben oft deutlich langsamer.
- **Opus 5.5** ist das Standardmodell. Beide verarbeiten gleich viel Kontext (1 Mio. Tokens).

**Warum Opus hier reicht:** Unser Programm ist überschaubar, ein Python-Paket mit acht Modulen. Bei der Architektur-Frage kommt es vor allem auf eure Anforderungen an: wer die Website benutzt, wo sie läuft, wie viele Karten gleichzeitig erzeugt werden. Das Modell muss dafür nicht besonders viel rechnen. Den Unterschied macht, dass wir die richtigen Fragen klären.

**Wann Fable sich lohnen könnte:** als zweite Meinung zu einem fertigen Architektur-Entwurf, bevor wir ihn umsetzen, oder später für eine große, zusammenhängende Umbauarbeit am Code. Messen kann ich den Unterschied für unseren Fall nicht. Das ist eine Einschätzung anhand der Beschreibungen von Anthropic.

**Vorschlag:** Wir besprechen die Architektur mit Opus. Wenn ein Entwurf steht, kannst du ihn mit `/model fable` noch einmal prüfen lassen.

---

## 19 · 2026-11-10 · Architektur: API, Schichten, ein oder mehrere Repositories?

### Prompt

> Ich würde auf jeden Fall gerne die Webseite von der Logik trennen - vielleicht mit einer API. Damit wir unterschiedliche Oberflächen dafür erstellen können.
>
> Würdest du auch die Bereiche "Daten beschaffen" und "Fachlich verarbeiten" und "Ausgeben" in separate Projekte geben?, verwenden diese Bereiche unterschiedliche Code-Stacks?, und vor allem: brauchen wir dafür ein oder mehrere Github Repositories?

### Ergebnis

**API: ja, gute Idee.** Damit können Website, Kommandozeile und später andere Oberflächen dieselbe Logik nutzen.

**Getrennte Projekte für die drei Bereiche: nein.** Ich würde sie als getrennte Teile *innerhalb* eines Python-Pakets anlegen, mit klaren Regeln, wer wen benutzen darf. Gründe:
- **Gleicher Stack:** Alle drei sind Python und teilen sich Bibliotheken (pyproj, numpy, shapely, rasterio). Getrennte Projekte hätten keinen technischen Vorteil.
- **Eng verzahnt:** Eine neue Funktion, z. B. Hangneigung, betrifft meist alle drei Bereiche. In getrennten Projekten wären das drei Änderungen mit drei Versionen, die zueinander passen müssen.
- **Kleines Team:** Getrennte Projekte lohnen sich, wenn verschiedene Teams unabhängig daran arbeiten oder ein Teil auch woanders verwendet wird. Beides trifft hier nicht zu.
- **Später trennbar:** Wenn die Teile im Code sauber getrennt sind, kann man einen davon später ohne großen Aufwand herauslösen.

**Code-Stacks:** Nur die Website unterscheidet sich wirklich.

| Teil | Stack |
|---|---|
| Daten beschaffen, verarbeiten, ausgeben | Python (requests, rasterio, pyproj, shapely, numpy, lxml) |
| API | Python, z. B. FastAPI |
| Website | HTML/JavaScript, z. B. Leaflet für die Karte |

**GitHub: ein Repository reicht.** Darin liegen das Python-Paket, die API, die Website, die Doku und die Tests in eigenen Ordnern. Eine Änderung, die API und Website betrifft, ist dann *ein* zusammenhängender Schritt.

**Vorschlag für die Struktur:**
```
src/olprep/
  quellen/        Daten beschaffen: Orthofoto, Geländemodell, OSM, Wien-Daten (+ Zwischenspeicher)
  verarbeitung/   Georeferenz, Höhenlinien, Schummerung, Symbolzuordnung
  ausgabe/        .omap schreiben, Kartenordner, ZIP
  auftrag.py      Steuerung: Kartenauftrag rein, Ergebnis raus, meldet Fortschritt
api/              FastAPI: Aufträge annehmen, Status, Download
web/              Website (HTML/JS)
scripts/          Kommandozeile (make_map.py)
tests/
documentation/
```
Regel: Die Abhängigkeiten zeigen nur in eine Richtung (web → api → auftrag → verarbeitung/ausgabe → quellen). Die Logik weiß nichts von der API.

**Wichtig für die API:** Eine Karte dauert 30 Sekunden bis einige Minuten. Die API sollte deshalb mit Aufträgen arbeiten: Auftrag abschicken, eine Nummer zurückbekommen, den Fortschritt abfragen und am Ende das ZIP herunterladen.

**Vor dem Umzug auf GitHub zu klären:**
- Das Projekt ist noch kein Git-Repository.
- Es liegt in OneDrive. Git und OneDrive vertragen sich schlecht, weil OneDrive Dateien im `.git`-Ordner gleichzeitig synchronisiert. Besser wäre ein Ordner außerhalb von OneDrive, mit GitHub als Sicherung und Austausch.
- Große Dateien gehören nicht ins Repository: die Spezifikations-PDFs (18 MB), das Test-Orthofoto (40 MB) sowie `output/`, `cache/` und `.venv`.
- Öffentliches oder privates Repository? Und unter welcher Lizenz?

---

## 20 · 2026-11-10 · Firebase als Plattform, GitHub-Repository anbinden

### Prompt

> Idealerweise will ich die Website öffentlich machen in Firebase. Auch die Logik könnte idealerweise in Firebase laufen. Ändert das den Softwarestack?
>
> Ausserdem habe ich ein github repository eingerichtet, um die Softwareentwicklung zu stabilisieren: https://github.com/retofritze/OL-Karten-prep
> was brauchst du, um dieses repository zu nutzen?

### Ergebnis

**Firebase ändert den Stack kaum.** Die Logik bleibt Python. Dazu kommen ein paar Firebase-Dienste, die bisher der lokale Rechner übernimmt:

| Aufgabe | Bisher (lokal) | In Firebase |
|---|---|---|
| Website | – | **Firebase Hosting** (HTML/JS) |
| API + Kartenerzeugung | Python-Skript | **Cloud Functions (Python)** oder **Cloud Run** (Python-Container), hinter Hosting eingebunden |
| Auftragsstatus, Fortschritt | Konsolenausgabe | **Firestore** (die Website sieht den Fortschritt live) |
| Fertiger Kartenordner (ZIP) | Ordner `output/` | **Cloud Storage for Firebase** (Download-Link) |
| Zwischenspeicher der Kacheln | Ordner `cache/` | Cloud Storage oder ganz weglassen |
| Anmeldung (optional) | – | **Firebase Authentication** |

Meine Empfehlung für die Logik ist **Cloud Run**, nicht Cloud Functions:
- Die Kartenerzeugung braucht schwere Geo-Bibliotheken (GDAL in rasterio), viel Speicher und läuft bis zu einigen Minuten.
- Ein Container ist dafür robuster, und genau derselbe Container läuft auch lokal zum Testen.
- Cloud Functions in Python ginge auch, hat aber engere Grenzen bei Laufzeit und Paketgröße.

Die genauen aktuellen Grenzen prüfe ich in der Firebase-Doku, bevor wir uns festlegen.

**Was das für den Code bedeutet:**
- Die Logik darf keine festen Ordner mehr voraussetzen. Wo das Ergebnis landet (lokaler Ordner oder Cloud Storage), entscheidet ein austauschbarer „Speicher“-Baustein. Das passt gut zur geplanten Trennung in Schichten.
- **OOM-Symbolsätze:** Bisher liest das Programm sie aus der lokalen OOM-Installation. In der Cloud gibt es die nicht. Wir müssen die nötigen Symbolsatz- und `.crt`-Dateien mitliefern. Sie stehen unter der GPL, deshalb sollte unser Projekt dann ebenfalls unter der GPL stehen. Für ein öffentliches Schulprojekt passt das gut.
- **OSM bei einer öffentlichen Website:** Der Ersatzweg über die OSM-Bearbeitungsschnittstelle ist für viele Benutzer*innen nicht erlaubt. Wir brauchen Overpass oder einen eigenen Datenauszug, und dazu eine Begrenzung der Kartengröße.
- **Kosten:** Für Cloud Functions bzw. Cloud Run braucht Firebase den Bezahltarif „Blaze“ (nutzungsabhängig, mit Freikontingent). Eine Kostengrenze (Budget-Warnung) sollte man gleich einrichten.

**Was ich für das GitHub-Repository brauche:**
1. **Git ist auf diesem Laptop nicht installiert**, die GitHub-Kommandozeile (`gh`) auch nicht. Beides kann ich mit `winget` installieren, wie bei Python.
2. **Anmeldung:** Das Repository ist von außen nicht sichtbar (GitHub antwortet mit 404), also vermutlich privat. Die Anmeldung musst du selbst machen, weil sie im Browser bestätigt wird: Nach der Installation tippst du in dieses Eingabefeld `! gh auth login` und folgst den Schritten. Danach kann ich pushen und pullen.
3. **Name und E-Mail für die Commits:** Welche sollen in der Versionsgeschichte stehen?
4. **Speicherort:** Git und OneDrive vertragen sich schlecht. Ich schlage vor, das Repository in einen Ordner außerhalb von OneDrive zu klonen, z. B. `C:\Users\<Benutzer>\dev\OL-Karten-prep`. GitHub übernimmt dann die Sicherung. Die Dokumentation könnte zusätzlich in OneDrive bleiben, wenn du das willst.
5. **Was ins Repository kommt:** Code, Doku, `requirements.txt` und die kleinen Referenzdateien. Nicht hinein kommen `.venv`, `cache/`, `output/`, die Spezifikations-PDFs (18 MB) und das Test-Orthofoto (40 MB).

---

## 21 · 2026-11-10 · Vorbereitung für den Umzug aus OneDrive

### Prompt

> Ich verschiebe jetzt den Ordner aus OneDrive raus. Bitte schau, ob alles gespeichert und die Dokumetationsdateien auf dem neuesten Stand sind, damit wir später am neuen Speicherort weitermachen können.

### Ergebnis

Alles ist gespeichert, der Ordner kann verschoben werden.

**Geprüft:** OOM und Python laufen nicht. Alle Code- und Doku-Dateien sind auf der Festplatte gespeichert. Der Code verwendet keine festen Pfade zum Projektordner (nur zur OOM-Installation), läuft also auch am neuen Ort.

**`project.md` aktualisiert:**
- Neuer Abschnitt **„Architektur“** mit den Entscheidungen 16–18: Trennung über eine API mit Auftragsmodell, ein Repository mit Schichten (samt geplanter Ordnerstruktur), Firebase als Zielplattform mit Cloud Run sowie die Folgen (OOM-Symbolsätze mitliefern, GPL, OSM-Nutzung).
- **„Wiedereinstieg“:** die Speicherorte (alt, OneDrive, neu) und was nach dem Umzug zu tun ist.
- **„Nächste Schritte“:** die Reihenfolge Umzug → Git installieren → Anmeldung → erster Commit → Umbau in Schichten → API → Website → Firebase.

**Neu: `CLAUDE.md` im Projektordner.** Meine Arbeitsregeln hatte ich mir bisher nur in meinem automatischen Gedächtnis gemerkt: auf Deutsch arbeiten, dieses Lab Notebook führen, vor dem Neuerzeugen prüfen, ob OOM eine Karte offen hat. Dieses Gedächtnis hängt aber am Ordnerpfad und wäre nach dem Umzug weg. In `CLAUDE.md` ziehen die Regeln mit um, und später kommen sie auch ins GitHub-Repository.

**Nach dem Umzug bitte:**
1. Claude Code im **neuen** Ordner öffnen (in VS Code: *Datei → Ordner öffnen*).
2. Mir den neuen Pfad sagen. Ich trage ihn in `project.md` ein und lege die `.venv` neu an. Eine verschobene `.venv` funktioniert oft nur halb.
3. Dann geht es weiter mit Git und GitHub (Entscheidungen offen: Name/E-Mail für die Commits, Lizenz).

---

## 22 · 2026-11-10 · Git und GitHub-CLI installiert

### Prompt

> Wir waren zuletzt an der Installation des github repositories und du hast festgestellt, dass die lokalen Installationen fehlen. Ich habe inzwischen den Ordner verschoben. Bitte installiere alles Nötige für git.

### Ergebnis

Git und die GitHub-Kommandozeile sind installiert, und das Projekt läuft am neuen Ort.

**Installiert (mit `winget`):**
- Git 2.56.0
- GitHub CLI (`gh`) 2.103.3

**Neuer Speicherort:** `C:\Users\<Benutzer>\Documents\OL-Karten-prep`. Ich habe geprüft, dass OneDrive den Ordner „Dokumente“ auf diesem Laptop nicht synchronisiert. Der Ort passt also für Git.

**`.venv` neu angelegt.** Die alte enthielt noch den OneDrive-Pfad. Alle Pakete sind in denselben Versionen wie vorher installiert. Der Testlauf (`make_testfile.py`) ergibt dieselben Werte wie bisher: Deklination 5,39°, Grivation 5,33°, Grid-Faktor 1,000005.

**`project.md` aktualisiert:** neuer Pfad unter „Wiedereinstieg“, Schritte 1 und 2 bei „Nächste Schritte“ abgehakt.

**Was ich jetzt von dir brauche:**
1. **Anmeldung bei GitHub:** Tippe in das Eingabefeld `! gh auth login` und wähle *GitHub.com → HTTPS → Login with a web browser*. Den angezeigten Code bestätigst du im Browser.
2. **Name und E-Mail für die Commits:** Diese Angaben stehen öffentlich in der Versionsgeschichte, sobald das Repository öffentlich wird. GitHub bietet dafür eine anonyme Adresse an (`…@users.noreply.github.com`).
3. **Lizenz:** Mein Vorschlag ist GPL-3.0, weil wir die OOM-Symbolsätze mitliefern wollen.

Danach erweitere ich `.gitignore`, mache den ersten Commit und pushe nach GitHub.

---

## 23 · 2026-11-14 · Erster Commit auf GitHub

### Prompt

> Ich habe mich in GitHub eingelogged. Bitte verwende eine anonyme Adresse von GitHub und lege ein Privates Repository an. Nimm die GPL3.0 Lizenz wie vorgeschlagen und mache weiter.

### Ergebnis

Das Projekt liegt jetzt auf GitHub: <https://github.com/retofritze/OL-Karten-prep>, Branch `main`.

**Repository:** Es gab es schon (privat und leer), deshalb habe ich kein neues angelegt.

**Anonyme Adresse:** `355008406+retofritze@users.noreply.github.com`, Name `retofritze`. Beides gilt nur für dieses Repository, nicht für Git insgesamt.

**Lizenz:** `LICENSE` mit dem Text der GPL-3.0.

**Im Repository:** Code (`src/`, `scripts/`), Doku, `CLAUDE.md`, `requirements.txt` und die kleinen Referenzdateien in `data/`.
**Nicht im Repository** (`.gitignore`): `.venv`, `cache/`, `output/`, die IOF-PDFs in `data/spec/` (18 MB) und das Test-Orthofoto (40 MB). Auf deinem Laptop bleiben sie natürlich liegen.

**Zwei kleine Ergänzungen:**
- `.gitattributes`: Alle Textdateien behalten Unix-Zeilenenden (LF). So meldet Git keine Scheinänderungen, wenn jemand auf einem anderen Rechner klont.
- `make_testfile.py`: Fehlt das Test-Orthofoto, zum Beispiel nach dem Klonen, erzeugt das Skript die Testkarte ohne Orthofoto-Vorlage und gibt einen Hinweis aus. Vorher brach es ab. Der Testlauf hier ergibt dieselben Werte wie vorher.

**`project.md` aktualisiert:** Angaben zum Repository und zur Lizenz, Projektstruktur, Schritte 2–4 abgehakt.

**Nächster Schritt:** den Code in die Schichten aus Entscheidung 17 umbauen (`quellen/`, `verarbeitung/`, `ausgabe/`). Das Verhalten bleibt dabei gleich. Vorher sichere ich es mit Tests ab, damit man nach dem Umbau vergleichen kann.

---

## 24 · 2026-11-14 · Projektübersicht als Webseite

### Prompt

> Bevor ich den nächsten von dir vorgeschlagenen Schritt machen, will ich eine Projektübersicht als Webseite erstellen:
> Auf der Webseite sind folgende Informationen zusammengetragen und verlinkt:
> 1. Titel ist "Orientierungslauf-Karten zeichnen automatisiert vorbereiten"
> 2. Ein Beschreibungstext: "Dieses Projekt läuft im Rahmen des Drehtür-Programms des GRG17 Geblergasse.
> Ziel des Projektes ist es, die Vorarbeiten vor dem Zeichnen einer Orientierungslauf-Karte (z.B. Importieren von Luftbild und Höhenschichtenmodell) zu automatisieren. Das Ergebnis ist eine Datei, die im Programm Open Orienteering Mapper (https://www.openorienteering.org/apps/mapper/) fertiggezeichnet und dann z.B. in Purple Pen (https://purple-pen.org/) zum Bahnlegen verwendet werden kann."
> 3. Infografik: (Beigefügt im Prompt)
> 4. Schnittstelle - eine openAPI-ähnliche Dokumentation der Schnittstelle
> 5. github-Repository (Link ins github) mit Dokumentationsdatei project.md
> 6. Dokumentation der Unterhaltung mit der KI in unterhaltung.md (direkten Link ins github einfügen)
> 7. Zwischenüberschrift: "Checkliste"
> * Aufsetzen der Arbeitsumgebung (grünes Hakerl zeigt an, dass das bereits erledigt ist)
> * Einlesen der Quellen (grünes Hakerl)
> * Schreiben des OMAP-Dateiformats (grünes Hakerl)
> * API zwischen Verarbeitung und Darstellung erstellen
> * Darstellung in Form einer HTML-Datei programmieren
> * Projekt online verfügbar machen
> * Feedback aus der OL-Community einholen
> * Feedback dokumentieren und ggf. einarbeiten
>
> (Beigefügt: Infografik mit den Schritten Eingabe Nutzer → Runterladen der Daten (OSM, Orthofoto, Höhenlinien BEV/Stadt Wien) → Drehung geografisch nach magnetisch Nord → Download der .omap-Datei; Schritte 2–3 als „Generierung .omap Datei“ zusammengefasst.)

### Ergebnis

Die Projektübersicht ist fertig: <https://claude.ai/artifact/56L5YXh8ZoCdgx77iHBMLB>. Die Datei liegt als `documentation/projektuebersicht.html` im Projekt.

**Aufbau:** Titel und Beschreibungstext wie vorgegeben, dann die Infografik, die Schnittstelle, die GitHub-Links und die Checkliste mit grünen Haken bei den ersten drei Punkten.

**Gestaltung:** Die Farben kommen aus der OL-Karte: Braun für die Höhenlinien im Kopf der Seite, Violett wie der Bahndruck und Grün für die erledigten Punkte. Die Seite funktioniert auch am Handy und im Dunkelmodus.

**Infografik:** Ich habe deine Grafik in HTML nachgebaut, statt das Bild einzufügen. Inhalt und Anordnung sind gleich: die Figur bei den Schritten der*des Nutzer*in, das überlappende Kästchen mit den Datenquellen und die Klammer „Generierung .omap Datei“ unter den Schritten 2 und 3. Dazu kommen die Schrittnummern 1–4 als Postenkreise.

**Schnittstelle:** Die API gibt es noch nicht. Deshalb ist der Abschnitt als **Entwurf** gekennzeichnet. Er folgt dem Auftragsmodell aus Entscheidung 16 und verwendet dieselben Parameter wie die Kommandozeile:
- `GET /symbolsaetze`: Symbolsätze und die passenden Maßstäbe
- `POST /auftraege`: Auftrag anlegen (Name, Bereich, Maßstab, optional Symbolsatz, Äquidistanz, Zählkurve, OSM)
- `GET /auftraege/{id}`: Status und Fortschritt
- `GET /auftraege/{id}/ergebnis`: Kartenordner als ZIP

**Hinweise:**
- Das Ergebnis ist ein ZIP mit der `.omap`, den Quellenhinweisen und dem Ordner `daten/`. In der Infografik steht wie vorgegeben „Download der .omap Datei“.
- Das GitHub-Repository und die Seite sind privat. Die Links funktionieren nur für Personen mit Zugang. Die Seite gibst du über „Teilen“ auf der Seite frei.
- Die Seite ist noch nicht committet.

---

## 25 · 2026-11-14 · Projektübersicht nur lokal, Ladezeit und Infografik korrigiert

### Prompt

> Das war ein Missverständnis:
> ich werde die HTML-Datei später auch in Firebase geben, so wie das ganze Programm. Die HTML-Datei kann dann auch in Firebase dargestellt werden. Ich brauche also den Upload auf die claude.ai-Webseite nicht.
> Korrigiere das und gib mir einen Link, wo ich die Übersichtsseite lokal darstellen kann. Beim Versuch die Datei file:///C:/Users/<Benutzer>/Documents/OL-Karten-prep/documentation/projektuebersicht.html direkt zu öffnen, hat der Browser sehr lange geladen - das sollte nicht sein.
>
> Noch ein Darstellungsfehler: In der Infografik überlappt die Auflistung der Quelldaten(2.5) mit dem nächsten Kästchen(3). Schiebe es etwas weiter nach links unter "Runterladen der Daten".

### Ergebnis

**Seite auf claude.ai gelöscht.** Der Link aus Eintrag 24 funktioniert nicht mehr. Die Seite gibt es jetzt nur noch als Datei im Projekt.

**Lokal öffnen:** <file:///C:/Users/<Benutzer>/Documents/OL-Karten-prep/documentation/projektuebersicht.html> (oder im Explorer doppelklicken).

**Ursache für das lange Laden:** Die Seite hat ihre Schriften bei Google Fonts nachgeladen. Jetzt verwendet sie Systemschriften und lädt nichts mehr aus dem Internet. Im Test war sie in unter 3 Sekunden fertig, inklusive Browserstart. Das hat zwei weitere Vorteile: Die Seite läuft auf Firebase ohne Änderung, und Google Fonts gilt in Österreich und Deutschland als datenschutzrechtlich heikel.

**HTML-Grundgerüst ergänzt:** `<!doctype html>`, Zeichensatz UTF-8 und `viewport`. Bisher hatte claude.ai das beim Veröffentlichen hinzugefügt. Ohne Zeichensatz kann der Browser die Umlaute falsch anzeigen.

**Infografik:** Das Kästchen mit den Datenquellen sitzt jetzt unter „Runterladen der Daten“ und reicht nicht mehr in Kästchen 3 hinein. Kästchen 3 hat wieder seine normale Höhe.

**Doku:** In `project.md` ist der claude.ai-Link entfernt. Dort steht jetzt, dass die Seite eigenständig ist und später auf Firebase kommt.

---

## 26 · 2026-11-15 · Upload und Plan für Schichten und API

### Prompt

> Ja, bitte lade sie hoch. Ich würde jetzt gerne mit der trennung des projektes  und der API weitermachen. was kommt da als nächstes?

### Ergebnis

**Hochgeladen** (Commit aus der Zeit vor dem Veröffentlichen, nicht mehr vorhanden): Projektübersicht, `project.md`, Lab Notebook und die Vorlage der Infografik (`Grafik_Uebersichtswebsite.pptx`).

**Plan für Schichten und API.** Jeder Schritt wird getestet und einzeln committet.

1. **Absicherung durch Tests** (pytest). Schnelle Tests ohne Internet: Georeferenz und Deklination für ein festes Datum, `.omap` schreiben, OSM-Symbolzuordnung, Prüfung der Eingaben. Dazu ein langsamer Vergleichstest mit Internet: Eine Referenzkarte (`stadion`) wird *vor* dem Umbau erzeugt und gezählt (Objekte je Symbol, Georeferenz, Dateien). Nach dem Umbau muss dasselbe herauskommen.
2. **Umbau in Schichten** (Verhalten unverändert). Drei heutige Module mischen Herunterladen und Verarbeiten und werden aufgeteilt:
   - `orthofoto.py`: Kacheln laden → `quellen/`, JPG + `.jgw` speichern → `ausgabe/`
   - `hoehenlinien.py`: WFS Wien und DGM lesen → `quellen/`, Linien berechnen und glätten → `verarbeitung/`
   - `osm.py`: Download → `quellen/`, Regeln und Symbolzuordnung → `verarbeitung/`
   - `georef.py` → `verarbeitung/`, `omap.py` → `ausgabe/`, `schummerung.py` → `verarbeitung/`

   Dabei werden zwei Abhängigkeiten in die falsche Richtung beseitigt: `osm.py` holt den Pfad der OOM-Symbolsätze aus `omap.py` (Verarbeitung → Ausgabe), und die Kennung `USER_AGENT` für Downloads liegt in `orthofoto.py`. Beides kommt in eigene Module (`ressourcen`, gemeinsamer HTTP-Teil in `quellen/`).
3. **`auftrag.py`**: Die Einstellungen (Bereich, Maßstab, Symbolsatz …) werden ein Objekt mit Prüfung, die bisher auf `build_map` und die Kommandozeile verteilt ist. Dazu kommt eine Fortschrittsmeldung (Schritt + Prozent), und ein austauschbarer Speicher gibt am Ende den Kartenordner als ZIP zurück. `make_map.py` nutzt dann nur noch den Auftrag.
4. **API mit FastAPI**, wie im Entwurf auf der Projektübersicht. Zunächst lokal: Aufträge laufen im Hintergrund, der Status liegt im Speicher, die ZIPs im lokalen Ordner. Tests laufen ohne Server (FastAPI-`TestClient`). Die automatische Doku von FastAPI (`/docs`, OpenAPI) ersetzt dann den Entwurf auf der Übersichtsseite. Firestore und Cloud Storage kommen erst mit Firebase dazu.

**Zu entscheiden:**
- Neue Pakete: `pytest` (nur zum Testen), `fastapi`, `uvicorn` (ab Schritt 4).
- Der langsame Vergleichstest braucht Internet und rund eine Minute. Er läuft nur auf Wunsch (`pytest -m netz`), nicht bei jedem Testlauf.

---

## 27 · 2026-11-15 · Tests als Absicherung für den Umbau

### Prompt

> Passt alles. Bitte mach den Test mit Internet nur nach einem größeren Umbauschritt.

### Ergebnis

Schritt 1 ist fertig. Der Code ist jetzt mit Tests abgesichert, und der Umbau kann beginnen.

**39 schnelle Tests ohne Internet** (ca. 10 Sekunden, `pytest`):
- **Georeferenz:** GK-Streifen an den Grenzen 11°50' und 14°50', Gitterkorrektur und Deklination im Vergleich mit den beiden Dateien, die OOM selbst gespeichert hat (`data/referenz_georef.omap`, `data/test_stadion_roundtrip.omap`), dazu die bekannten Werte 5,39° / 5,33° / 1,000005 und die Drehung auf dem Papier.
- **`.omap`:** Punkt, Linie, Fläche und Fläche mit Loch schreiben und wieder einlesen, dazu Georeferenz, Vorlagen (sichtbar/ausgeblendet) und Kartennotizen.
- **OSM:** die Sprache der Zuordnungsregeln (`=`, `!=`, `~=`, `AND`, `OR`, Klammern), „letzte passende Regel gewinnt“, weißer statt grüner Wald, Import einer kleinen Beispielantwort.
- **Eingaben:** Symbolsatz passend zum Maßstab, Zählkurven als Vielfaches der Äquidistanz.

**Referenzkarten-Test mit Internet** (ca. 1 Minute, `pytest -m netz`): Er erzeugt die Karte `stadion` in einem temporären Ordner und vergleicht sie mit einer gespeicherten Zusammenfassung (`tests/referenz/stadion.json`). Verglichen werden Dateien, Georeferenz, Vorlagen, Bildgrößen, Objekte je Symbol und Prüfsummen aller Koordinaten. Damit fällt jede Abweichung auf, auch eine Verschiebung um einen Tausendstel-Millimeter.
- Das **Datum ist im Test festgesetzt**, weil die Deklination täglich etwas wandert und damit alle Papierkoordinaten mitdreht.
- **OSM ändert sich laufend.** Der Test erkennt das an den Rohdaten. Dann vergleicht er die OSM-Objekte nicht und gibt eine Warnung aus.
- Zweimal hintereinander gelaufen: stabil.
- Deine Vorgabe steht jetzt in `CLAUDE.md`: Dieser Test läuft nur nach größeren Umbauschritten.

**Neu im Projekt:** `tests/`, `pytest.ini`, `requirements-dev.txt` (Programm + pytest). `project.md` erklärt die Tests unter „Wiedereinstieg“.

**Als Nächstes (Schritt 2):** die Module in `quellen/`, `verarbeitung/` und `ausgabe/` aufteilen. Danach laufen die schnellen Tests und der Referenzkarten-Test.

---

## 28 · 2026-11-15 · Module in Schichten aufgeteilt

### Prompt

> Ja, leg los mit dem Aufteilen in Module.

### Ergebnis

Der Code ist jetzt in Schichten aufgeteilt. Die erzeugte Karte ist exakt dieselbe wie vorher.

**Neue Struktur** (`src/olprep/`):

| Schicht | Dateien | Aufgabe |
|---|---|---|
| `quellen/` | `orthofoto.py`, `gelaende.py`, `wien.py`, `osm.py`, `netz.py` | Daten herunterladen (Kacheln, BEV-Geländemodell, Wiener WFS, OSM) |
| `verarbeitung/` | `georef.py`, `hoehenlinien.py`, `schummerung.py`, `osm.py` | Georeferenz, Höhenlinien berechnen, Schummerung, OSM-Symbolzuordnung |
| `ausgabe/` | `omap.py`, `bilder.py` | `.omap` und JPG + `.jgw` schreiben |
| – | `ressourcen.py` | Ort der OOM-Symbolsätze, Symbolsätze und Maßstäbe |
| – | `build.py` | setzt alles zusammen (wird im nächsten Schritt zu `auftrag.py`) |

**Aufgeteilt:** Drei Module haben bisher Herunterladen und Verarbeiten gemischt: Orthofoto, Höhenlinien und OSM. Der OSM-Download kennt die Zuordnungsregeln nicht mehr. Er bekommt nur die OSM-Schlüssel und eine Prüffunktion übergeben.

**Zwei Abhängigkeiten in die falsche Richtung beseitigt:** OSM holte den Pfad zu den Symbolsätzen aus dem `.omap`-Schreiber, und alle Downloads holten ihre Kennung aus dem Orthofoto-Modul. Ein neuer Test (`tests/test_schichten.py`) prüft jetzt, dass keine Schicht eine falsche andere importiert.

**Geprüft:**
- 43 schnelle Tests bestanden. `pyflakes` findet keine ungenutzten Importe, ein alter wurde entfernt.
- `make_map.py` und `make_testfile.py` laufen.
- **Referenzkarte:** Dabei kam ein Problem im Test selbst ans Licht. Overpass war heute zeitweise nicht erreichbar, dann lädt das Programm über die OSM-API. Die liefert dieselben Kartenobjekte, aber andere Rohdaten. Der Test meldete deshalb „OSM geändert“ und ließ ausgerechnet den umgebauten OSM-Teil ungeprüft. Lösung: Der Test verwendet jetzt einen gespeicherten OSM-Download (`tests/referenz/stadion_osm.json.gz`, 221 KB) und vergleicht OSM immer.
- Die neue Referenz habe ich mit dem **Code vor dem Umbau** erzeugt und den neuen Code dagegen laufen lassen. Ergebnis: identisch, alle Dateien, die Georeferenz, 1976 OSM-Objekte und die Prüfsummen aller Koordinaten. Zusätzlich habe ich die OSM-Verarbeitung von altem und neuem Code auf denselben API-Daten verglichen: Byte für Byte gleich.
- Mit den zwischengespeicherten Kacheln dauert der Referenztest jetzt etwa 15 Sekunden.

**Doku:** `project.md` (Struktur, Tests, Schritt 5b erledigt) und `omap-format.md` (Abschnitt „Umsetzung im Code“) auf die neuen Pfade gebracht.

**Als Nächstes (5c):** `auftrag.py`. Ein Auftrag hält die Einstellungen und prüft sie, meldet Schritt und Fortschritt und liefert den Kartenordner als ZIP. Er ersetzt `build.py`, und `make_map.py` verwendet ihn. Danach kommt die API.

---

## 29 · 2026-11-15 · Auftrag: Einstellungen prüfen, Fortschritt, ZIP

### Prompt

> Ja, bitte mach mit der Auftragsabfrage weiter.

### Ergebnis

`auftrag.py` ist fertig und ersetzt `build.py`. Die erzeugte Karte ist unverändert.

**Der Auftrag** hat dieselben Felder wie der API-Entwurf: `name`, `bbox`, `massstab`, `symbolsatz`, `aequidistanz`, `zaehlkurve`, `osm`. Bisher waren die Prüfungen auf das Kommandozeilenprogramm und `build_map` verteilt, jetzt prüft `geprueft()` alles an einer Stelle und setzt die Standardwerte ein:
- **Name:** 1–60 Zeichen, nur Buchstaben, Ziffern, `_` und `-`. Wichtig für die Website, damit niemand über den Namen Dateien außerhalb des Kartenordners schreiben kann (z. B. `../`).
- **Bereich:** vier Zahlen, West < Ost, Süd < Nord, innerhalb Österreichs (nur dafür gibt es die Daten).
- **Größe:** vorläufig höchstens **4 km²** (siehe unten).
- **Symbolsatz und Maßstab** passen zusammen, Äquidistanz > 0, Zählkurve ein Vielfaches der Äquidistanz.

Jede Fehlermeldung sagt, was zu ändern ist, z. B. „ISSprOM 2019 gibt es nur für 1:4000“.

**Fortschritt:** `ausfuehren()` meldet jeden Schritt mit Prozentangabe: Georeferenz (0 %), Orthofoto (5 %), Geländemodell und Schummerung (40 %), Höhenlinien (55 %), OpenStreetMap (70 %), Speichern (90 %), fertig (100 %). Die Kommandozeile zeigt das als `[ 40 %] Geländemodell laden, Schummerung berechnen`. Die API wird damit später den Status eines Auftrags füllen.

**ZIP:** Neben jedem Kartenordner entsteht `output/<name>.zip`. Entpackt ergibt es wieder den Ordner.

**Neu in `ausgabe/kartenordner.py`:** der Text für `QUELLEN.txt` mit den Lizenzhinweisen und das ZIP.

**Kleine Verbesserung im Kommandozeilenprogramm:** Bisher wurde *jeder* `ValueError` aus dem ganzen Ablauf als Eingabefehler angezeigt, auch interne Fehler. Jetzt nur noch echte Eingabefehler.

**Geprüft:**
- 60 schnelle Tests bestanden, 17 davon neu für die Prüfung der Eingaben, darunter Fehlerfälle wie `../stadion`, Berlin, ein Bereich von 7 × 11 km und Äquidistanz 0.
- Referenzkarte: identisch mit der Referenz vom ursprünglichen Code. Zusätzlich geprüft: Der Fortschritt steigt von 0 auf 100, und das ZIP enthält genau den Kartenordner.
- Ein Fehler in meinem ersten Test fiel dabei auf: Das Programm zählt 1960 importierte OSM-Objekte, in der Karte sind es 1976 Objekte. Eine OSM-Fläche aus mehreren Teilen wird zu mehreren Kartenobjekten. Der Test vergleicht jetzt mit der Zahl in `QUELLEN.txt`.

**Zu entscheiden – größte Kartenfläche:** Ich habe vorläufig 4 km² eingestellt (z. B. 2 × 2 km). Grund: 1 km² Orthofoto mit 10 cm braucht beim Verarbeiten etwa 300 MB Arbeitsspeicher. Die bisherigen Testkarten waren höchstens 2 km² groß. Für Waldkarten ist das eher knapp. Steht in `project.md` unter „Offene Fragen“.

**Als Nächstes (Schritt 6):** die API mit FastAPI, wie im Entwurf auf der Projektübersicht.

---

## 30 · 2026-11-15 · API mit FastAPI

### Prompt

> Ja, bitte mach mit der API weiter.

### Ergebnis

Die API läuft lokal. Ein echter Auftrag ging einmal komplett durch: Auftrag abschicken, Fortschritt abfragen, ZIP herunterladen.

**Adressen** (wie im Entwurf auf der Projektübersicht):

| Methode | Adresse | Ergebnis |
|---|---|---|
| GET | `/api/v1/symbolsaetze` | Symbolsätze mit ihren Maßstäben |
| POST | `/api/v1/auftraege` | 202 + Auftragsnummer; 422, wenn eine Eingabe nicht passt |
| GET | `/api/v1/auftraege/{id}` | Status (`wartend`, `laeuft`, `fertig`, `fehler`), Prozent, aktueller Schritt |
| GET | `/api/v1/auftraege/{id}/ergebnis` | Kartenordner als ZIP; 409, solange er nicht fertig ist |

Fehler kommen immer im selben Format zurück: `{"fehler": "…"}` mit einer verständlichen Meldung, auch wenn FastAPI selbst eine Eingabe ablehnt (z. B. nur drei Zahlen für den Bereich).

**Aufbau:** `api/main.py` enthält die Adressen und Datenmodelle. Daraus erzeugt FastAPI die Dokumentation zum Ausprobieren unter `/docs`. `api/auftraege.py` verwaltet die Aufträge. Sie laufen **nacheinander** im Hintergrund, die übrigen warten im Status `wartend`. Der Status liegt vorerst im Arbeitsspeicher, die Ergebnisse unter `output/api/<Auftragsnummer>/`. Mit Firebase kommt beides nach Firestore bzw. Cloud Storage.

**Echter Test über den Server** (Stadion, 1:4000):
- 0,5 s: Orthofoto laden (5 %)
- 9,8 s: Geländemodell und Schummerung (40 %)
- 12,9 s: OpenStreetMap (70 %)
- 61,1 s: Karte speichern (90 %)
- 62,1 s: fertig, ZIP mit `.omap`, `QUELLEN.txt`, Orthofoto, Schummerung und `osm.json`

Overpass war heute langsam (48 s).

**Dabei gefunden und behoben:** PowerShell zeigte die Umlaute falsch an („GelÃ¤ndemodell“). Die API schickte JSON ohne Angabe des Zeichensatzes, und Windows PowerShell 5.1 nimmt dann Latin-1 an. Jetzt steht `charset=utf-8` dabei, und ein Test prüft das.

**Tests:** 13 neue API-Tests, insgesamt 73 schnelle Tests. Sie ersetzen das Kartenbauen durch einen Ersatz-Ablauf, laufen deshalb ohne Internet in wenigen Sekunden und prüfen: Ablauf bis zum ZIP, Fortschritt und 409 während der Arbeit, Warteschlange, fehlgeschlagener Auftrag, ungültige Eingaben, unbekannte Auftragsnummer, OpenAPI-Dokumentation.

**Nicht gemacht:** Starlette meldet, dass der Testclient statt `httpx` künftig `httpx2` erwartet. Die Installation von `httpx2` hat die Sicherheitsprüfung von Claude Code blockiert, weil ich den Paketnamen nicht überprüft hatte. Es bleibt bei `httpx`, die Tests laufen. Steht unter „Offene Fragen“.

**Aktualisiert:**
- `requirements.txt`: neu `fastapi`, `uvicorn`.
- `requirements-dev.txt`: neu `httpx`.
- `project.md`: API starten und ausprobieren, Schritt 6 erledigt, offene Fragen (alte Aufträge löschen, `httpx2`).
- Projektübersicht: Schnittstelle als „lokal umgesetzt“ markiert, Beispiele entsprechen den echten Antworten, Checkliste „API … erstellen“ abgehakt.

**Als Nächstes:** die Website (Bereich auf einer Karte wählen, Einstellungen, Fortschritt, Download), die diese API verwendet.

---

## 31 · 2026-11-15 · Firebase: was Claude macht, was die*der Benutzer*in macht

### Prompt

> Ich möchte das programm jetzt in die Firebase schieben. Ich habe schon einen Firebase-Account. Was kannst du selbstständig machen und was brauchst du von mir?

### Ergebnis

Bestandsaufnahme: Node.js, Firebase-CLI, Google-Cloud-CLI (`gcloud`) und Docker sind auf dem Laptop nicht installiert. Docker ist nicht nötig, weil Google den Container in der Cloud baut.

**Was ich selbstständig mache:**
1. **Werkzeuge installieren** (winget): Node.js LTS, Firebase-CLI, Google-Cloud-CLI.
2. **Code cloudfähig machen**, getestet wie bisher:
   - **OOM-Symbolsätze und `.crt`-Tabellen mitliefern**, weil es in der Cloud kein OOM gibt (GPL, passt zur Projektlizenz).
   - **Auftragsstatus nach Firestore**, **ZIPs nach Cloud Storage** (mit automatischem Löschen nach z. B. 1 Tag). Lokal bleibt alles wie bisher.
   - **Ausführung der Aufträge anpassen:** Ein Hintergrund-Thread wie lokal funktioniert auf Cloud Run nicht zuverlässig, weil Cloud Run die Rechenzeit drosselt, sobald keine Anfrage mehr offen ist. Außerdem bricht Firebase Hosting weitergeleitete Anfragen nach 60 Sekunden ab. Wahrscheinliche Lösung: Cloud Tasks ruft für jeden Auftrag eine interne Adresse auf, die so lange offen bleibt, bis die Karte fertig ist. Die genauen Grenzen prüfe ich vorher in der aktuellen Google-Doku.
   - **Dateisystem:** Auf Cloud Run liegt `/tmp` im Arbeitsspeicher. Kachel-Zwischenspeicher und Kartenordner zählen also zum Speicher und werden nach jedem Auftrag gelöscht.
   - **OSM:** Der Ersatzweg über die OSM-API ist für eine öffentliche Seite nicht erlaubt. In der Cloud nur Overpass, bei Ausfall eine klare Fehlermeldung.
   - `Dockerfile` und Firebase-Konfiguration (`firebase.json`): Hosting zeigt die Projektübersicht (später die Website), `/api/**` geht an Cloud Run.
3. **Bereitstellen und testen**, sobald du die Schritte unten erledigt hast. Vor dem ersten Hochladen frage ich noch einmal nach.

**Was ich von dir brauche:**
1. **Firebase-Projekt:** ein bestehendes oder ein neues? Ich brauche die Projekt-ID.
2. **Tarif Blaze** aktivieren (Zahlungskonto). Das kann nur der Kontoinhaber. Dazu eine **Budget-Warnung**, z. B. 10 €/Monat. Bei wenigen Karten pro Tag bleiben die Kosten voraussichtlich im Gratiskontingent oder bei wenigen Cent.
3. **Anmelden** (im Browser bestätigen), nachdem ich die Werkzeuge installiert habe: `! firebase login` und `! gcloud auth login`.
4. **Region:** Vorschlag `europe-west1` (Belgien), weil Firebase Hosting dorthin weiterleiten kann. Gilt für Cloud Run und Firestore.
5. **Entscheidungen:**
   - **Wer darf die Seite benutzen?** Für den Anfang öffentlich, aber mit Begrenzung der Kartengröße und der Anzahl gleichzeitiger Aufträge? Oder zuerst nur mit Anmeldung (Firebase Authentication, z. B. Google-Konto) für dich und Testpersonen aus der OL-Community?
   - **Kennung für Downloads:** Overpass und OSM verlangen eine Kontaktmöglichkeit im User-Agent. Vorschlag: die Adresse des GitHub-Repositorys statt einer E-Mail-Adresse. Dafür müsste das Repository öffentlich sein, sonst brauche ich eine Kontaktadresse von dir.
   - **Größte Kartenfläche:** Bleibt es bei 4 km²? Davon hängt ab, wie viel Arbeitsspeicher Cloud Run bekommt (Vorschlag 4 GB).
6. **Erlaubnis**, die drei Werkzeuge zu installieren.

---

## 32 · 2026-11-15 · Repository öffentlich, Rechenzentrum, Kartengröße 8 × 8 km

### Prompt

> * Wer darf die Karte benützen - der Zugriff soll öffentlich sein. Ich gehe von lediglich einer Handvoll Nutzern aus.
> * Bzgl dem Rechenzentrum: die meisten, wenn nicht gar alle Anfragen werden aus Österreich kommen. Ändert das deine Empfehlung für europe-west1 ?
> * Als grösste Kartenfläche gehe von 8 x 8 km aus. Was hat das für Auswirkungen auf den Arbeitsspeicher in Cloud Run?, müssen wir die Verarbeitung in kleinere Schritte zerteilen?
>
> Wenn es diese Abhängigkeit zum GitHub-Link gibt, dann lass uns vor Firebase noch das Commit nach Github machen. Bitte prüfe, dass da keine Passwörter, Keys, oder sonstige persönliche Daten im Code versteckt sind. Dann starte das erste Commit nach Github und mache das Repository öffentlich.
>
> (Rückfrage zur Versionsgeschichte, Antwort: „Gib die Powepoint in gitignore und mache dann den force push (die empfohlene version).“)

### Ergebnis

**Prüfung vor dem Veröffentlichen** (aktueller Stand und alle 7 Commits):
- Keine Passwörter, Schlüssel oder Zugangsdaten. Alle Commits laufen über die anonyme GitHub-Adresse.
- Gefunden und entfernt: der Name des Autors in den Metadaten der PowerPoint-Datei, lokale Pfade mit Windows-Benutzernamen und der Name des OneDrive-Ordners der Schule (in `project.md`, im Lab Notebook und als Vorlagenpfad in den zwei Referenzdateien `.omap`).
- Die PowerPoint-Datei ist jetzt in `.gitignore`, zusammen mit `*.docx` und `*.xlsx`, und bleibt nur lokal.
- Die Versionsgeschichte wurde durch einen einzigen bereinigten Commit ersetzt (force push). Danach ist das Repository öffentlich.
- Neue Regel in `CLAUDE.md`: keine Benutzernamen, Namen, E-Mail-Adressen oder Zugangsdaten in Dateien des Repositorys.
- Übrig bleibt der GitHub-Benutzername in den Links zum Repository. Er ist Teil der Adresse und auf GitHub ohnehin öffentlich.

**Rechenzentrum:** Die Empfehlung bleibt `europe-west1` (Belgien), auch wenn alle Anfragen aus Österreich kommen.
- Ein Auftrag dauert eine Minute oder länger. Ob die Antwort 10 ms schneller kommt, etwa aus Frankfurt (`europe-west3`) oder Zürich (`europe-west6`), merkt dabei niemand.
- Die Daten (BEV, Stadt Wien, basemap.at, Overpass) lädt der Server selbst. Belgien und Frankfurt sind beide gut angebunden.
- `europe-west1` gehört bei Cloud Run zur günstigeren Preisstufe, Frankfurt und Zürich zur teureren.
- Firebase Hosting leitet sicher nach `europe-west1` weiter. Das prüfe ich beim Einrichten noch einmal in der aktuellen Doku.

**8 × 8 km = 64 km² statt 4 km²:**
- **Orthofoto:** Das ist das eigentliche Problem. Mit 10 cm/Pixel wären es 80 000 × 80 000 Pixel, also etwa 19 GB nur für das fertige Bild und rund doppelt so viel beim Umrechnen. Cloud Run hat höchstens 32 GB. Außerdem kann JPEG höchstens 65 535 Pixel pro Seite. Dazu kämen etwa 100 000 Kacheln zum Herunterladen.
- **Lösung:**
  1. Die Auflösung des Orthofotos richtet sich nach dem Maßstab: 10 cm beim Sprint (kleine Fläche), etwa 25–40 cm bei 1:10 000 und 1:15 000. Auf Papier ist bei 1:10 000 ein Zehntelmillimeter 1 m groß.
  2. Das Orthofoto wird in Stücke von z. B. 2 × 2 km geteilt. Jedes Stück wird einzeln berechnet und als eigene Vorlage in die Karte gelegt. So bleibt der Arbeitsspeicher unter etwa 1–2 GB, egal wie groß die Karte ist.
- **Geländemodell, Höhenlinien, Schummerung:** 8 × 8 km mit 1 m sind 64 Mio. Höhenwerte, etwa 256 MB, beim Glätten in der Spitze ca. 1–1,5 GB. Das geht ohne Aufteilen.
- **OSM:** Eine Overpass-Abfrage über 64 km² ist groß (in Wien einige zehn MB) und dauert länger. Geht, braucht aber eine längere Zeitgrenze.
- **Laufzeit:** geschätzt 5–20 Minuten, vor allem wegen der Downloads. Für Cloud Tasks ist das knapp (höchstens 30 Minuten pro Aufruf). Deshalb eher **Cloud Run Jobs** (ein Auftrag = ein Job-Lauf, Zeitgrenze bis zu Stunden). Prüfe ich in der aktuellen Doku.
- **Arbeitsspeicher:** Mit geteiltem Orthofoto reichen voraussichtlich 4 GB. Ich messe das vorher lokal mit einer großen Waldkarte.
- **Zum Format:** 8 × 8 km bei 1:10 000 ergibt 80 × 80 cm auf Papier, mehr als A1. Bei 1:15 000 sind es 53 × 53 cm. Übliche Waldkarten sind A4/A3 (bei 1:10 000 etwa 3 × 4 km). Als Obergrenze ist 8 × 8 km gut, die meisten Aufträge werden deutlich kleiner sein.

**Nachtrag zur Veröffentlichung:**
- Das Repository ist öffentlich, GitHub erkennt die Lizenz GPL-3.0, und die Seite ist ohne Anmeldung erreichbar.
- Einzige Version auf GitHub: ein Commit „Initial commit: OL-Karten-prep“. Eine alte Commit-Kennung im Lab Notebook (Eintrag 26) wurde vorher entfernt.
- Einschränkung: GitHub löscht die alten, nicht mehr verbundenen Commits nicht sofort. Wer ihre Kennung kennt, kann sie über die direkte Adresse noch abrufen (geprüft: HTTP 200). Die Kennungen stehen nirgends mehr im Repository. Endgültig entfernen kann sie nur der GitHub-Support (Formular „Remove data from a repository“, Stichwort „cached views / dangling commits“). Die betroffenen Angaben sind ein Autorenname in Office-Metadaten, Windows-Benutzernamen und der Name eines OneDrive-Ordners.
- Die alte Geschichte ist nur lokal als Sicherungsdatei (Git-Bundle) im Scratchpad dieser Sitzung vorhanden, nicht im Projekt.

---

## 33 · 2026-11-15 · Kartengröße A3 und Auflösung des Orthofotos

### Prompt

> Die Grösse der Karte können wir noch weiter einschränken, da wir maximal auf A3 drucken werden. Du kannst also nach dem Download die Auflösung entsprechend weiter reduzieren. Bei der Reduktion der Auflösung sollen aber möglichst keine wichtigen Merkmale in der Natur verloren gehen (z.B. Kulturgrenzen, menschengemachte Objekte, etc).
>
> Berechne noch für uns: nimm den kleinsten Kartenmassstab; wenn man diesen Masstab auf einem A3-Papier darstellen will, welche Kartengrösse in Kilometer in der Natur ergibt das dann?

### Ergebnis

**A3 bei 1:20 000** (kleinster angebotener Maßstab, MTBO): 420 × 297 mm entsprechen **8,4 × 5,94 km ≈ 50 km²**. Mit 1 cm Rand rundum bleiben 8,0 × 5,54 km ≈ 44 km².

| Maßstab | A3 in der Natur | km² |
|---|---|---|
| 1:4 000 | 1,68 × 1,19 km | 2,0 |
| 1:5 000 | 2,10 × 1,49 km | 3,1 |
| 1:7 500 | 3,15 × 2,23 km | 7,0 |
| 1:10 000 | 4,20 × 2,97 km | 12,5 |
| 1:12 500 | 5,25 × 3,71 km | 19,5 |
| 1:15 000 | 6,30 × 4,46 km | 28,1 |
| 1:20 000 | 8,40 × 5,94 km | 49,9 |

**Vorschlag 1:** Die größte Fläche hängt vom Maßstab ab. Der Bereich muss beim gewählten Maßstab auf ein A3-Blatt passen, hoch oder quer. Das ersetzt die feste Grenze von 4 km².

**Vorschlag 2:** Die Auflösung des Orthofotos richtet sich nach dem Maßstab: **1 Pixel = 0,025 mm auf dem Papier**.
- Das ergibt 10 cm bei 1:4 000 (wie heute, kein Verlust beim Sprint), 25 cm bei 1:10 000, 37,5 cm bei 1:15 000 und 50 cm bei 1:20 000.
- Ein volles A3-Blatt hat damit bei jedem Maßstab 16 800 × 11 880 Pixel: etwa 600 MB für das fertige Bild, in der Spitze rund 2 GB, Orthofoto-Datei ca. 40 MB, höchstens ca. 5 000 Kacheln.
- Cloud Run mit 4 GB reicht voraussichtlich. Ein Aufteilen in Stücke ist dann wohl nicht nötig, ich messe das vorher.

**Damit keine Merkmale verloren gehen:**
- Die nächstfeinere Zoomstufe des Kacheldienstes laden und erst danach verkleinern.
- Beim Verkleinern mitteln statt bilinear rechnen. Schmale Linien (Wege, Zäune, Kulturgrenzen) bleiben dann als blassere Linie erhalten, statt zu verschwinden.
- Nie gröber als 0,5 m pro Pixel.
- Gebäude, Wege, Zäune und Mauern kommen ohnehin als Vektoren aus OSM, die Höhenlinien aus dem Geländemodell. Beides hängt nicht vom Orthofoto ab.
- Vor der Festlegung: Vergleich 10 cm gegen 25 cm an einer Waldkarte 1:10 000 in OOM.

**Offen:** Zustimmung zu beiden Vorschlägen. Die Referenzkarte (1:4 000) bleibt dabei gleich. Außerdem die Erlaubnis, Node.js, die Firebase-CLI und die Google-Cloud-CLI zu installieren.

---

## 34 · 2026-11-15 · A3-Grenze, Auflösung nach Maßstab, Speicher gemessen

### Prompt

> Beide Vorschläge passen, du darfst das nötige instalieren.

### Ergebnis

**Umgesetzt** (Entscheidungen 19–23 in `project.md`):
- **A3-Grenze:** Der Bereich muss beim gewählten Maßstab auf ein A3-Blatt passen, hoch oder quer. Die Fehlermeldung nennt die Grenze, z. B. „passt bei 1:10000 nicht auf A3 (höchstens 4.20 × 2.97 km)“.
- **Auflösung des Orthofotos:** 0,025 mm pro Pixel auf dem Papier, nie gröber als 0,5 m. Die Kacheln werden auf der gröbsten Zoomstufe geladen, die fein genug ist, und mit Mittelwertbildung verkleinert. Beim Sprint (1:4 000) bleibt alles wie bisher. Der Referenztest bestätigt, dass die Karte unverändert ist.
- 15 neue Tests (A3 hoch/quer bei verschiedenen Maßstäben, Wahl der Zoomstufe je Maßstab), insgesamt 88.

**Gemessen mit vollem A3:**

| Karte | Kacheln | Zeit | Arbeitsspeicher (Spitze) | ZIP |
|---|---|---|---|---|
| 1:10 000, Waidhofen/Ybbs, 4,1 × 2,8 km | 5040 (Zoom 19 → 25 cm) | 2½–3 min | 1,7 GB | 44 MB |
| 1:20 000, 8,1 × 5,7 km (MTBO, ohne OSM) | 4920 (Zoom 18 → 50 cm) | 2¾ min | 1,7 GB | 49 MB |

Damit muss das Orthofoto nicht aufgeteilt werden. Für Cloud Run reichen **4 GB**.

**Gefunden:** Bei Waidhofen liefert basemap.at nur bis 20 cm, nicht 10 cm. Echte 10 cm gibt es nur im Wiener Orthofoto (in `datenquellen.md` ergänzt).

**Zum Vergleich in OOM** (gleicher Ausschnitt, 1:10 000, ohne OSM): Schwarzenbergpark in Wien, ca. 1 × 1 km.
- `output/vergleich_wien_10cm/vergleich_wien_10cm.omap` (10 cm, 1980 Kacheln)
- `output/vergleich_wien_25cm/vergleich_wien_25cm.omap` (25 cm nach der neuen Regel, 506 Kacheln)

Außerdem zum Ansehen: `output/wald_a3_10000/` und `output/mtbo_a3_20000/` (volles A3).

**Installation:** Node.js und die Google-Cloud-CLI werden mit winget installiert. Die Installation wartet auf die Bestätigung als Administrator (Fenster der Benutzerkontensteuerung). Danach folgt die Firebase-CLI über npm.

**Nachtrag Installation:** Nach der Bestätigung als Administrator sind installiert: Node.js 26.13.1, Google Cloud SDK 593.0.0 (beide mit winget) und die Firebase-CLI 15.36.0 (mit `npm install -g firebase-tools`). Als Nächstes meldet sich die*der Benutzer*in an (`firebase login`, `gcloud auth login`) und nennt die Projekt-ID.

---

## 35 · 2026-11-15 · Dokumentation auf den neuesten Stand gebracht

### Prompt

> Die Orthofotoauflösung passt so. Überprüfe nochmal, ob alle dokumentationsdateien auf dem neuesten stand sind. Ich starte VS Code jetzt neu.

### Ergebnis

Die Auflösung nach Maßstab ist damit bestätigt. Alle Dokumentationsdateien sind durchgesehen, veraltete Stellen korrigiert:

**`project.md`:**
- **Phasen:** Phase 5 „Umbau und API“ als erledigt eingetragen, Phase 6 „Betrieb in der Cloud“ als nächster Schritt, die Website danach (Phase 7). Hinweis, dass die Dateinamen in den Phasen 1–4 den Stand vor dem Umbau zeigen.
- **Entscheidung 9** (immer beste Auflösung) als abgelöst durch Entscheidung 20 markiert.
- **Stack** um FastAPI/uvicorn und die Entwicklungspakete ergänzt. „Geplante Struktur“ als umgesetzt markiert (nur `web/` fehlt).
- **„Stand und nächste Schritte“** auf den 2026-11-15 gebracht: Testkarten ergänzt, Schritt 7 „Firebase / Cloud Run“ mit allen offenen Punkten (von der*dem Benutzer*in: Anmeldung, Projekt-ID, Blaze; Code: Symbolsätze mitliefern, Firestore, Cloud Storage, Ausführung, Overpass, Dockerfile, firebase.json). Schritt 8 Website.
- **„Ablauf auf der Website“:** ZIP-Download erledigt. Die Website soll einen A3-Rahmen für den gewählten Maßstab zeigen.
- **Offene Fragen:** Statt der alten Angabe zur Orthofoto-Größe jetzt: Läuft OOM mit einem vollen A3-Orthofoto (ca. 40 MB) flüssig? Zu prüfen mit `output/wald_a3_10000`.

**`datenquellen.md`:** Zoomstufe nach Maßstab ergänzt. Korrigiert: Echte 10 cm gibt es verlässlich nur in Wien, sonst meist 20 cm. Vorher stand dort missverständlich „feiner als 10 cm“.

**`omap-format.md`:** Beschreibung des Orthofoto-Moduls um die Auflösung nach Maßstab ergänzt.

**Geprüft und aktuell:** `CLAUDE.md`, Projektübersicht (A3-Hinweis, API, Checkliste), Lab Notebook.

---

## 36 · 2026-11-15 · Programm läuft in Firebase / Cloud Run

### Prompt

> Die Projekt-ID ist ol-karten-prep. OOM läuft auch mit der großen Karte flüssig. Starte jetzt das deployment nach firebase.

### Ergebnis

Das Programm ist online: **<https://ol-karten-prep.web.app>**. Dort liegt die Projektübersicht, die API unter `/api/v1/…` und ihre Doku zum Ausprobieren unter `/api/docs`.

**Getestet über die öffentliche Adresse:** Ein echter Auftrag (Stadion, 1:4 000) lief in 72 Sekunden durch, mit Fortschrittsanzeige. Der Download leitet auf Cloud Storage weiter, das ZIP enthält die vollständige Karte mit derselben Orthofoto-Datei wie lokal. Eine ungültige Eingabe ergibt eine verständliche Fehlermeldung (422). Lab Notebook und PowerPoint-Datei sind nicht abrufbar.

**Aufbau** (vorher in der aktuellen Google-Doku geprüft):
- **Firebase Hosting** zeigt die Projektübersicht und leitet `/api/**` an Cloud Run weiter. Hosting bricht Anfragen nach 60 Sekunden ab, deshalb läuft die Kartenerstellung nicht in der Anfrage.
- **Cloud Run Service `olprep-api`**: nimmt Aufträge an, speichert sie in **Firestore**, startet je Auftrag einen **Cloud Run Job** und antwortet sofort. Höchstens 3 Aufträge gleichzeitig.
- **Cloud Run Job `olprep-auftrag`** (4 GB): baut die Karte, meldet den Fortschritt an Firestore und legt das ZIP in **Cloud Storage** ab. Dort wird es nach einem Tag gelöscht.
- Download über einen signierten Link, eine Stunde gültig. Die Daten bleiben privat.
- Ein eigenes Dienstkonto mit nur den nötigen Rechten. Browser haben keinen direkten Zugriff auf Firestore.

**Code-Änderungen:**
- Die OOM-Symbolsätze und Zuordnungstabellen werden mitgeliefert (2,9 MB, GPL-3.0).
- In der Cloud nur Overpass, ohne Ersatzweg über die OSM-API.
- Downloads weisen sich mit dem Link zum GitHub-Repository aus.
- Fehlermeldungen ohne interne Details.
- Container mit genau den lokal getesteten Versionen.
- 12 neue Tests mit Attrappen für die Google-Dienste, insgesamt 100.

**Hochladen:** `deploy\einrichten.ps1` (einmalig, erledigt) und `deploy\hochladen.ps1` (je neue Version, nach Tests und Commit).

**Zwei Fehler beim ersten Hochladen, beide behoben:**
1. Der Container startete nicht, weil die Systembibliothek `libexpat` für rasterio fehlte. Der Build prüft jetzt alle Importe, damit so etwas schon beim Bauen auffällt.
2. Der Job ließ sich nicht starten, weil mein Code die Job-Beschreibung lesen wollte, wofür das Dienstkonto kein Recht hat. Das Lesen war überflüssig und ist entfernt.

**Neue Regel in `CLAUDE.md`:** Firebase Hosting veröffentlicht den Ordner `documentation/`, außer Markdown- und Office-Dateien.

**Offen:** Budget-Warnung im Zahlungskonto (habe ich nicht geprüft). Als Nächstes die Website mit Kartenauswahl.

---

## 37 · 2026-11-15 · Projektübersicht: API-Beschreibung durch Link ersetzt, Checkliste ergänzt

### Prompt

> Die Buget-Warnung ist eingerichtet.
> Prüfe, ob das Überblicks-HTML am aktuellen Stand ist.
> Entferne die derzeit direkt im HTML liegende API Beschreibung; der Link nach https://ol-karten-prep.web.app/api/docs ist ausreichend.
>
> Ergänze folgende Schritte in die Checkliste:
> * Erstellen eines Service-Logs, in dem bei jedem Aufruf die Caller-ID (z.B. IP-Adresse), der Maßstab, und alle anderen Angaben aus dem API-Aufruf gespeichert werden. Log-Analyse überlegen wir uns dann später.
> * Ändern des Lizenz-Textes

### Ergebnis

**Projektübersicht** (lokal und online unter <https://ol-karten-prep.web.app>):
- Die ausführliche API-Beschreibung ist entfernt, ebenso die Stilregeln, die nur sie brauchte. Stattdessen gibt es eine kurze Erklärung und eine Karte mit dem Link zur API-Doku. Die API-Doku wird aus dem Programmcode erzeugt und ist deshalb immer aktuell.
- Veraltet war der Satz „Aufträge laufen nacheinander“, das gilt nur lokal. Jetzt steht dort: höchstens drei Aufträge gleichzeitig, fertige Karten werden nach einem Tag gelöscht.
- Checkliste: „Service-Log erstellen …“ und „Lizenztext ändern“ als offene Punkte nach „Projekt online verfügbar machen“.
- Der Rest war aktuell: Infografik, GitHub-Links, Stand-Datum und die übrigen Punkte der Checkliste.

**`project.md`:** Budget-Warnung als eingerichtet vermerkt. Die zwei neuen Aufgaben stehen als Schritte 9 und 10 unter „Nächste Schritte“.
- **Hinweis zum Service-Log:** Eine IP-Adresse ist nach DSGVO ein personenbezogenes Datum. Vor dem Einbau sollten Zweck, Aufbewahrungsdauer (z. B. 30 Tage) und ein Hinweis auf der Website festgelegt werden.
- **Rückfrage zum Lizenztext:** Gemeint ist entweder der Lizenzhinweis in `QUELLEN.txt` bzw. in den Kartennotizen, die Lizenz des Projekts (GPL-3.0) oder der Hinweis auf der Projektübersicht.

---

## 38 · 2026-11-16 · Neuer Quellen- und Lizenztext

### Prompt

> Tausche den Text in QUELLEN.txt und in OOM gegen den text in OL-Karten-prep/Lizenztext_QUELLEN.txt aus. den Ersten Absatz aus dem alten Text lässt du, aber schreibe bitte die Abkürzungen aus.

### Ergebnis

`QUELLEN.txt` und die Kartennotizen in OOM haben den neuen Text. Er ist lokal und online aktiv.

**Erster Absatz** (Angaben zur Karte) bleibt, alle Abkürzungen sind ausgeschrieben:
- WGS84 → World Geodetic System 1984
- EPSG:31256 → Gauß-Krüger Österreich Ost (Mittelmeridian 16°20′ östlich von Greenwich, Datum des Militärgeographischen Instituts; Code 31256 der European Petroleum Survey Group)
- WMM → World Magnetic Model
- BEV ALS → Geländemodell des Bundesamts für Eich- und Vermessungswesen (Airborne Laserscanning)
- EVRF2000 → European Vertical Reference Frame 2000
- OOM → OpenOrienteering Mapper
- Symbolsätze mit vollem Namen, z. B. „ISSprOM 2019 (International Specification for Sprint Orienteering Maps)“
- W/S/O/N → West/Süd/Ost/Nord, „ü. Adria“ → „über Adria“

**Danach dein neuer Text:** „Datenquellen:“, „Der Text muss auf der Karte stehen:“ mit den Zeilen „Datenquelle: …“ und zum Schluss „Keine Gewähr auf rechtliche Angaben!“.

**Den Hinweis zur Wien-Zeile** setzt das Programm um, statt ihn in die Datei zu schreiben. Es erscheinen nur die Quellen, die wirklich verwendet wurden. Die Wien-Zeile steht nur da, wenn Daten der Stadt Wien verwendet wurden, und auch dann nur einmal.

**Kleine Abweichungen von der Vorlage** (bitte prüfen, ich ändere sie gern zurück):
- Rechtschreibung: „vorplatzierte“, „Eich- und Vermessungswesen“, „OpenStreetMap“ in einem Wort, „OpenStreetMap-Mitwirkende“ mit Bindestrich.
- Bei „Höhenlinien in Wien“ fehlte die Quelle. Ergänzt: „Stadt Wien“.
- Neu: eine Zeile für das Orthofoto der Stadt Wien. In Wien und 1–2 km um Wien herum kommt das Orthofoto von der Stadt Wien, nicht von basemap.at, und die Vorlage hatte dafür keine Zeile.
- Die Klammer beim Geländemodell sagt jetzt, was wirklich daraus gerechnet wurde: „Höhenlinien und Schummerung“ oder nur „Schummerung“, wenn die Höhenlinien von der Stadt Wien kommen. In der Vorlage stand „Höhenlinien außerhalb von Wien daraus gerechnet“. Das stimmt nicht immer, denn bei 2,5 m Äquidistanz rechnet das Programm auch in Wien selbst.

**Code:** Der ganze Text steht jetzt an einer Stelle (`ausgabe/kartenordner.py`). Die alten, verstreuten Quellenangaben sind entfernt.

**Geprüft:**
- 3 neue Tests für den Text, insgesamt 103.
- Im Referenzkarten-Test unterscheidet sich nur der Quellentext. Karte, Objekte und Dateien sind gleich. Die Referenz ist deshalb neu geschrieben.
- Der Test prüft jetzt auch, dass der erste Absatz keine der alten Abkürzungen mehr enthält.

**Doku:** `project.md` (Entscheidung 24, Schritt 10 erledigt), `datenquellen.md` (Tabelle „Namensnennung“), Projektübersicht („Lizenztext ändern“ abgehakt).

Die Datei `Lizenztext_QUELLEN.txt` liegt weiter im Projektordner und ist nicht im Repository.

**Nachtrag Hochladen:** Container, Job und API-Service sind mit dem neuen Text in der Cloud. Ein Testauftrag über <https://ol-karten-prep.web.app> ergab den neuen Text in `QUELLEN.txt`. Die Projektübersicht ließ sich nicht hochladen, weil die Firebase-Anmeldung abgelaufen war. Nach `firebase login --reauth` durch die*den Benutzer*in: `firebase deploy --only hosting`. Außerdem ist der Firebase-Zwischenspeicher `.firebase/` jetzt in `.gitignore` und nicht mehr im Repository.

---

## 39 · 2026-11-26 · Website mit Auswahl in Schritten

### Prompt

> Ich würde jetzt mit der Website weitermachen. Die Website soll ungefähr so aussehen:
> Wenn man die Website öffnet, kommt man auf eine Startseite. Dort wirt kurz erklärt, was die website macht. den text dafür schreibe ich später, lasse einfach einen platzhalter. Dann drückt man auf einen Knopf und kommt zu einer nächsten Seite mit der Ersten auswahl. Wenn man diese auswahl gemacht hat, kommt man zur nächsten auswahl oder kann zurrückgehen und eine vorherige auswahl ändern. So klickt man sich durch alle auswahlen durch. Bei dem Maßstab werden nur die zum vorher ausgewählten Symbbolsatz passenden Maßstäbe angezeigt. Nach der auswahl kommt man zu einer Seite mit dem download. Danach kommt man zu einer abschlusseite, auf der erklärt wird, was man mit der Karte dann machen kann (schreibe ich später - Platzhalter). von dort aus gelangt man wieder auf die Startseite. designe im stil von der ÖFOL-Website (https://www.orienteeringaustria.at/)

### Ergebnis

Die Website ist fertig und lokal getestet: `web/index.html`, `style.css`, `app.js`. Sie ist noch nicht online, das entscheidet die*der Benutzer*in.

**Ablauf:**
1. Startseite (Platzhalter), Knopf „Karte vorbereiten“
2. Kartenart: Sprint, Wald, Mountainbike, Ski-OL (= Symbolsatz)
3. Maßstab: nur die passenden, mit der Größe eines A3-Blatts in der Natur
4. Bereich: Karte von basemap.at (Karte oder Luftbild) mit rotem Rahmen in der Mitte, Formate A4/A3 hoch/quer
5. Höhenlinien: Äquidistanz und Zählkurve
6. Name und OpenStreetMap
7. Übersicht, Knopf „Karte erstellen“
8. Download-Seite mit Fortschrittsbalken und Download-Knopf
9. Abschluss (Platzhalter), Knopf „Zur Startseite“

Auf jedem Schritt geht es zurück, auch mit dem Zurück-Knopf des Browsers. Ein späterer Schritt lässt sich nicht öffnen, solange ein früherer fehlt.

**Gestaltung im Stil der ÖFOL-Website** (per Bildschirmfoto untersucht): weißer Grund, Rot #e30613 als einzige Akzentfarbe, rechteckige rote Knöpfe, kurze rote Linie über den Überschriften, graues Titelbild mit Verlauf. Name, Zeichen und Bilder sind aber eigene, kein Logo oder Foto des ÖFOL. Das Titelbild ist ein Ausschnitt einer eigenen Schummerung (BEV-Geländemodell).

**Datenschutz:** Schrift (Manrope, SIL Open Font License) und Kartenbibliothek (Leaflet 1.9.4, BSD) liegen auf dem eigenen Server. Außer den Kartenkacheln von basemap.at gehen beim Laden keine Anfragen an fremde Server.

**Weitere Änderungen:**
- Die Projektübersicht liegt jetzt unter `web/projektuebersicht.html`. Firebase Hosting veröffentlicht künftig `web/` statt `documentation/`, das Lab Notebook und die Doku sind damit nicht mehr öffentlich abrufbar.
- Der lokale API-Server liefert die Website mit aus: <http://127.0.0.1:8000/>.
- Projektübersicht: Link zur Website, „Darstellung in Form einer HTML-Datei programmieren“ abgehakt.
- `CLAUDE.md`, `project.md` (Entscheidung 25, Struktur, Wiedereinstieg) nachgeführt. `firebase-debug.log` ist in `.gitignore`.

**Getestet** mit einem automatisch gesteuerten Chrome, alle Schritte bis zum echten Download:
- Wald bietet nur 1:10 000 und 1:15 000 an, Sprint nur 1:4 000 (gleich vorausgewählt).
- Ein ungültiger Name sperrt „Weiter“.
- Die Stadionkarte A3 quer 1:4 000 kam als ZIP mit 41 MB.
- Keine JavaScript-Fehler, am Handy kein waagrechtes Scrollen.
- 103 schnelle Tests bestehen.

---

## 40 · 2026-11-29 · Höhenlinien-Titelbild, Bereich markieren, Auftrag abholen, Gendern, online

### Prompt

> Ändere das Titelbild zu den Höhenlinien in braun von diesem gebiet: https://maps.bev.gv.at/#/center/12.9657,48.0792/zoom/14.6/basis/karte/compare/epo_1
> Baue die Möglichkeit ein, von der Startseite dierekt zu der Erklärungsseite am Schluss zu kommen.
> Schreibe bei der Warteseite die Auftragsnummer hin und baue die Möglichkeit ein, sich einen Auftrag mit der Auftragsnummer "abzuholen", sodass man nicht wieder alles eingeben muss, wenn man das Browserfenster unabsichtlich schließt.
> Gendere überall
> Mach die Auswahl der Kartenfläche so, dass man einen Bereich mit der Mauß markiert. Der Berreich kann nicht größer als A3 Gezogen werden (wie wenn man mit Snippingtool Screenshots macht).
> Stelle die Seite online.

### Ergebnis

Die Website ist online: **<https://ol-karten-prep.web.app>**. Die Projektübersicht liegt unter `/projektuebersicht.html`. Das Lab Notebook ist nicht mehr öffentlich abrufbar.

**Titelbild:** braune Höhenlinien des Gebiets aus dem BEV-Link (Innviertel, 12,97° O / 48,08° N, ca. 6,7 × 2,8 km), mit dem eigenen Programm aus dem BEV-Geländemodell berechnet: 5 m Abstand, dickere Zählkurve alle 25 m, wie auf einer OL-Karte. Als SVG gespeichert (140 KB), damit es auf jedem Bildschirm scharf bleibt. Die Schrift ist jetzt dunkel auf hellem Grund.

**Startseite:**
- Neuer Knopf „Was kann ich mit der Karte machen?“ führt direkt zur Erklärungsseite.
- Neuer Abschnitt „Auftrag abholen“ mit einem Feld für die Auftragsnummer.
- Der letzte Auftrag dieses Browsers wird gleich angezeigt (der Browser merkt ihn sich auch nach dem Schließen).

**Warteseite:**
- Zeigt die Auftragsnummer mit Knopf „Kopieren“.
- Hat eine eigene Adresse (`#auftrag-<Nummer>`), die man sich merken kann.
- Ist die Karte fertig, steht dort, bis wann sie mindestens abrufbar ist.
- Ist sie nach einem Tag gelöscht, kommt eine verständliche Meldung. Die API antwortet dafür mit 410 und liefert das neue Feld `abrufbar_bis`.

**Bereich markieren** (wie mit dem Snipping Tool):
- Mit „Karte verschieben“ das Gebiet suchen, dann mit „Bereich markieren“ einen Rahmen mit gedrückter Maustaste ziehen.
- Der Rahmen hält an der A3-Grenze des Maßstabs an, quer oder hoch je nach Zugrichtung.
- Funktioniert auch mit Finger und Stift.

**Gendern:** Website, Projektübersicht, `project.md`, `CLAUDE.md` und frühere Einträge im Lab Notebook mit Genderstern („Nutzer*innen“, „die*der Benutzer*in“). Zitate der Prompts und Fachbegriffe wie „Benutzername“ bleiben unverändert. Die Regel steht jetzt in `CLAUDE.md`.

**Getestet** mit automatisch gesteuertem Chrome, lokal und online:
- Startseite → Erklärung; Ziehen im Modus „verschieben“ markiert nichts.
- Ein kleiner Bereich wird genau übernommen. Ein zu großer Zug stoppt bei 1,60 × 1,13 km, das ist A3 bei 1:4 000. Ein Klick ändert nichts.
- Eine ungültige Nummer gibt einen Hinweis, eine unbekannte Nummer „Auftrag nicht gefunden“.
- Abholen nach dem „Schließen“ funktioniert. Lokal: Download 44 MB. Online ohne OSM: fertig nach 78 s, Download über Cloud Storage.
- Keine JavaScript-Fehler, am Handy kein waagrechtes Scrollen. 103 schnelle Tests bestehen.

**Online-Test mit OSM gescheitert:** Overpass, der OSM-Dienst, war heute ausgefallen (auch direkt nicht erreichbar). Die Aufträge endeten mit der vorgesehenen Meldung „OpenStreetMap (Overpass) ist gerade nicht erreichbar …“. Als offene Frage in `project.md`: weitere Overpass-Server als Ersatz oder ein eigener OSM-Auszug.

---

## 41 · 2026-11-29 · Overpass-Ersatzserver, „Ohne OpenStreetMap erstellen“, Fußzeile, Logo

### Prompt

> Schau dir die Ersatzserver an, insbesodere "https://overpass.private.coffee/", der Server steht in Österreich. Falls auch der nicht erreichbar ist, baue die Möglichkeit ein, bei der Meldung, dass Overpass nicht erreichbar ist, direkt (ohne alle Eingaben nocheinmal zu machen) ohne OpenStreetMap zu "bestellen".
> Mache den "Weiter" Knopf auf der Downloadseite rot
> Schreibe in die Fußzeile "Mithilfe von KI Programmiert"
> Ändere das Logo so um, dass das Rot links-unten ist.

### Ergebnis

**Ersatzserver geprüft** (Abfrage Gebäude am Stadion):

| Server | Ergebnis am 2026-11-29 |
|---|---|
| overpass.private.coffee | Startseite erreichbar, API antwortete nicht (auch nicht nach 90 s) |
| overpass-api.de | zuerst 502, eine Stunde später lieferte er wieder |
| overpass.kumi.systems | keine Antwort |
| maps.mail.ru | antwortete, lieferte aber keine Gebäude (unvollständige Daten), nicht verwendet |

private.coffee passt von den Bedingungen her gut: ein österreichischer gemeinnütziger Verein, kostenlos, ohne Anmeldung und ohne Ratenbegrenzung, für Projekte ausdrücklich erlaubt, keine personenbezogenen Daten.

**Umgesetzt:**
- Das Programm fragt die Server der Reihe nach ab: **private.coffee**, dann **overpass-api.de**, dann **kumi.systems**. Je Server höchstens 60 Sekunden, alle zusammen höchstens 3 Minuten, damit ein hängender Server die Karte nicht ewig aufhält. Die Liste lässt sich mit `OLPREP_OVERPASS` ändern.
- Sind alle gestört, zeigt die Fehlerseite den Knopf **„Ohne OpenStreetMap erstellen“**. Er legt denselben Auftrag ohne OSM neu an, ohne dass man etwas noch einmal eingeben muss. Das funktioniert auch bei abgeholten Aufträgen, weil die API jetzt die Einstellungen und einen Fehlercode mitliefert.
- „Weiter“ auf der Download-Seite ist rot.
- In der Fußzeile steht „Mithilfe von KI programmiert.“, auch auf der Projektübersicht.
- Im Logo ist das rote Dreieck jetzt links unten.

**Getestet (lokal, ohne den OSM-API-Ersatzweg wie in der Cloud):**
- Mit den echten Servern hing private.coffee, overpass-api.de lieferte, und die Karte wurde mit OSM fertig. Der hängende Server kostete dabei 2 Minuten, deshalb wurde die Grenze je Server auf 60 Sekunden gesenkt.
- Mit absichtlich nicht erreichbarem Server: nach 27 s die Meldung mit dem Knopf, der Klick legte einen neuen Auftrag ohne OSM an, und die Karte wurde fertig.
- „Weiter“ ist rot (rgb 227, 6, 19). Keine JavaScript-Fehler.
- 4 neue Tests (Server-Reihenfolge, Zeitgrenze, kein OSM-API-Ersatz online, Fehlercode und Einstellungen im Status), insgesamt 107.

**Nicht hochgeladen:** Das Hochladen hat die Sicherheitsprüfung von Claude Code gestoppt, weil in dieser Runde nicht ausdrücklich verlangt war, die Änderungen online zu stellen. Alles ist committet und auf GitHub. Online läuft noch die vorige Version.

---

## 42 · 2026-11-29 · Version online, Dokumentation geprüft

### Prompt

> Stelle die Version Online und prüfe, ob alle Dokumentationsdateien vollständig sind Ich mache Jetzt eine Pause.

### Ergebnis

**Online:** Die Version mit Overpass-Ersatzservern, dem Knopf „Ohne OpenStreetMap erstellen“, rotem „Weiter“-Knopf, KI-Hinweis in der Fußzeile und neuem Logo läuft auf <https://ol-karten-prep.web.app>.

**Online getestet:**
- Stadionkarte 1:4 000 **mit** OpenStreetMap, fertig nach 161 s.
- Laut Protokoll hing overpass.private.coffee nach 60 s noch, dann lieferte overpass-api.de. Der Ersatz greift also auch in der Cloud.
- Fußzeile, Logo, roter Knopf und der neue Knopf sind auf der öffentlichen Seite vorhanden.

**Dokumentation geprüft und ergänzt:**
- `project.md`: „Stand und nächste Schritte“ auf den 2026-11-29 gebracht, Schritt 11 (Website erweitert und online), „Als Nächstes offen“: Texte für Start- und Abschlussseite, Service-Log mit Datenschutz, Feedback aus der OL-Community. Unter „Betrieb in der Cloud“: neue Statusfelder (`abrufbar_bis`, `fehlercode`, `einstellungen`), 410 für gelöschte Karten, Overpass-Server, Test vom 2026-11-29.
- Projektübersicht: Stand-Datum 29. November.
- `datenquellen.md`, `omap-format.md`, `CLAUDE.md`: aktuell, keine Änderung nötig.

**Kleine Korrektur am Hochladen:** Das Image hieß diesmal `…-lokal`, weil das Skript die nicht versionierte Datei `Lizenztext_QUELLEN.txt` als Änderung gezählt hat. In den Container kam sie nicht. Das Skript zählt jetzt nur Änderungen an versionierten Dateien.

---

## 43 · 2026-12-04 · Texte der Website, Abschlussseite, Datenquellen, Handy-Ansichten

### Prompt

> Ich habe jetzt die Texte für die Website geschrieben. Sie liegen in web/Websitetexte.txt. Die Vorlage, wie du die Abschlusseite arrangieren sollst, liegt in web/Vorlage_Design_Abschlusseite.png. Das Bild kannst du nach dem anschauen Löschen. Baue die links in den klammern direkt in den Text ein, wie du es auch auf der Projektübersicht gemacht hast.
>
> aktualisiere die Tabelle, welche Quellen wir wo verwenden (In der Datei dokumentation/datenquellen.md) und gib sie auch auf die Website unter einen neuen Reiter "Datenquellen" oben neben Projekt, API und GitHub.
>
> Baue eine Umleitung von "https://ol-karten-prep.web.app/" auf "https://ol-karten-prep.web.app/#start" ein.
>
> Auf dem Handy werden Auswahl von Äquidistanz und Zählkurve nebeneinander angezeigt – Das geht sich nicht aus. Bitte ordne sie untereinander an.
>
> Bei der Bezeichnung der Disziplinauswahl steht bei Ski "Ski-OL". Bei allen anderen nicht. Lösche das "-OL" weg.
>
> Auf der Projektübersichtsseite bei der Grafik auf dem Handy liegt die Kachel 2,5 über 2 drüber und man kann 2 nicht lesen. Ändere das. Außerdem ist der Strich mit "Generierung .omap Datei" unter Kachel 3. Lege ihn seitwerts neben 2, 2.5 und 3 und drehe die Schrift um 90°.

### Ergebnis

Alles ist umgesetzt und lokal getestet. Hochgeladen wird erst nach Freigabe.

**Texte:** Start- und Abschlussseite haben die Texte des*der Benutzer*in, die Links stehen direkt im Text. Korrigiert wurden nur Tippfehler und Grammatik:
- „damit du schneller beginnen kannst zu zeichnen“ → „damit du schneller mit dem Zeichnen beginnen kannst“
- „Du bekommst ein ZIP, in dem eine .omap-Datei, die Rohdaten und ein QUELLEN.txt, in dem steht …“ → „Du bekommst ein ZIP mit einer .omap-Datei, den Rohdaten und einer Datei QUELLEN.txt. Darin steht …“
- „Openorienteeing Mapper“ → „OpenOrienteering Mapper“
- „Mit dem Kartenzeichnen“ → „mit dem Kartenzeichnen“

Die Textdatei liegt jetzt in `documentation/websitetexte.txt`, weil `web/` öffentlich ausgeliefert wird. Die Skizze ist gelöscht.

**Abschlussseite nach Skizze:** links „Wie geht es weiter?“ und das Video, rechts der Text, darunter „Zur Startseite“.
- Das YouTube-Video lädt erst, wenn man auf „Video laden“ klickt. Vorher geht keine Anfrage an YouTube, das ist geprüft. Wegen der DSGVO lädt es über `youtube-nocookie.com`.
- Die Links „Minute 25:30 bis 49:00“ und „Minute 08:10 bis 21:25“ spielen genau diesen Abschnitt im Video auf der Seite ab.

**Datenquellen:** Die Tabelle in `datenquellen.md` ist neu, mit den Spalten Wofür, Wien, übriges Österreich und Lizenz. Ergänzt sind OpenStreetMap mit den drei Overpass-Servern, Stadtgrenze Wien, OOM-Symbolsätze, Erdmagnetfeld-Modell, Koordinatensystem, Hintergrundkarten und Titelbild. Dieselbe Tabelle steht auf der Website unter dem neuen Reiter „Datenquellen“ (auch in der Fußzeile), mit Links zu den Lizenzen.

**Umleitung:** Wer `https://ol-karten-prep.web.app/` aufruft, hat sofort `#start` in der Adresse. Das macht die Seite selbst. Ein Redirect auf dem Server ginge nicht, weil der Teil nach `#` nie an den Server geschickt wird: Die Weiterleitung würde endlos auf sich selbst zeigen.

**Kleinigkeiten:**
- „Ski“ statt „Ski-OL“, in der API und auf der Website.
- Am Handy stehen Äquidistanz und Zählkurve untereinander. Die Kopfzeile mit vier Reitern bricht dort bei Bedarf um.
- Projektübersicht am Handy: Kachel 2.5 sitzt in Kachel 2 unter deren Titel, ohne Überlappung. Die Klammer „Generierung .omap Datei“ steht senkrecht rechts neben 2, 2.5 und 3, mit um 90° gedrehter Schrift.

**Getestet** mit automatisch gesteuertem Chrome:
- `/` wird `/#start`, keine Platzhalter mehr, vier Reiter, 9 Zeilen in der Datenquellen-Tabelle.
- Abschlussseite: 0 Anfragen an YouTube vor dem Klick; nach Klick auf „Minute 25:30“ startet das Video bei 25:30 und endet bei 49:00.
- Kartenarten: Sprint, Wald, Mountainbike, Ski.
- Am Handy: Felder untereinander, kein waagrechtes Scrollen, Infografik ohne Überlappung.
- Keine JavaScript-Fehler, 107 schnelle Tests.

---

## 44 · 2026-12-04 · Version online

### Prompt

> Ja, stelle die Version online.

### Ergebnis

Die Version ist online unter <https://ol-karten-prep.web.app> (Image `eacccc9`).

**Online getestet** mit automatisch gesteuertem Chrome:
- Der Aufruf von `/` ergibt `/#start`. Die Texte stehen da, keine Platzhalter mehr.
- Reiter: Projekt, Datenquellen, API, GitHub. Die Datenquellen-Tabelle hat 9 Zeilen.
- Abschlussseite: keine Anfrage an YouTube vor dem Klick, „Minute 25:30“ startet das Video an der richtigen Stelle.
- Kartenarten auf der Website und in der API: Sprint, Wald, Mountainbike, Ski.
- Am Handy: Äquidistanz und Zählkurve untereinander, kein waagrechtes Scrollen, Infografik der Projektübersicht ohne Überlappung und mit senkrechter Klammer.
- Keine JavaScript-Fehler. `websitetexte.txt` ist online nicht abrufbar.

---

## 45 · 2026-12-04 · Feedback aus der OL-Community: Einschätzung

### Prompt

> Ich habe feedbach aus der OL-Community erhalten:
>
> - Mir ist aufgefallen, dass einige Farben/Symbole nicht richtig definiert sind. Ich habe dir die Vergleiche als Textdatei angehängt. In den xlsx sind die genauen Symboldefinitionen (allerdings von OCAD, es kann sein dass die Definitionslogik vom OOMapper leicht anders ist, das Erscheinungsbild sollte aber gleich sein)
>
> - für Wien gibt es die MZK https://www.wien.gv.at/ma41datenviewer/public/ , die vor allem für Sprintkarten eine um einiges bessere und genauere Grundlage bietet, als die OSM.
>
> - Außerhalb von Wien verwende ich den Kataster, der als shp downloadbar ist. Dieser enthält Grundstücke und Gebäude inkl. ihrer Widmungen.  https://kataster.bev.gv.at/
> Ist pro Bundesland herunterzuladen,  weiß nicht obs dafür eine API gibt.
>
> - für mich persönlich wäre eine Auswahlmöglichkeit zwischen ocd und omap File super. Beim Transfer von omap zu ocd gehen nämlich einige Informationen verloren, die Dateiformate sind nicht zu 100% kompatibel. Ich  weiß aber nicht, ob man ohne direkten ocad zugriff in ein ocd File schreiben kann.
>
> Die Definationstabellen von OCAD (Quasi OOM nur kostenpflichtig) aus Punkt 1 liegen in dem neuen ordner "dokumentationstabellen_OCAD". Du kannst sie gerne verschieben, wenn du einen besseren ort findest.
>
> Können wir das alles umsetzen?

### Ergebnis

Ja, alle vier Punkte sind machbar. Der Aufwand ist aber sehr verschieden. Geprüft wurden die Unterlagen, die Wiener Schnittstelle, die BEV-Angaben und der Stand zum OCD-Format.

1. **Farben/Symbole** (Aufwand mittel): Die OCAD-Vergleiche zeigen über 300 Unterschiede je Karte. Ein Teil davon sind Folgen der Umwandlung von `.omap` nach `.ocd`, etwa eine Strichlänge von 6 mm bei durchgezogenen Linien, eine andere Reihenfolge der Farben oder „Registration black“ als Füllfarbe bei Mustern. Ein anderer Teil sind Unterschiede zwischen den Symbolsätzen von OOM und OCAD. Manches kann ein echter Fehler sein, z. B. 104 Böschung mit 0,27 statt 0,38 mm Strichbreite. Vorschlag: Ein Skript vergleicht die OOM-Symbolsätze mit den OCAD-Tabellen. Sichtbare Unterschiede werden gegen die IOF-Norm geprüft und in den mitgelieferten Symbolsätzen korrigiert.
2. **Mehrzweckkarte Wien** (Aufwand mittel bis groß): Die Flächen-Mehrzweckkarte gibt es über dieselbe Schnittstelle, die das Programm schon für die Wiener Höhenlinien nutzt, in acht Ebenen: Gebäude, Bauwerke, Mauern, Verkehr, Grün, Gewässer. Heute lieferten alle diese Ebenen einen Fehler am Server der Stadt (eine Datenbankansicht ist defekt). Vorschlag: eine neue Quelle für Wien, OSM nur noch für das, was in der Mehrzweckkarte fehlt.
3. **Kataster** (Aufwand offen): Laut BEV unter CC BY 4.0. Es gibt Downloads je Bundesland und dazu einen INSPIRE-Downloaddienst. Zu prüfen ist, ob der Dienst Gebäude und Nutzungen für einen Ausschnitt liefert. Hinweis: Der Kataster enthält Benützungsarten wie Gebäude, Wald oder Acker, aber keine Flächenwidmungen.
4. **`.ocd`** (größter Aufwand): Ohne OCAD möglich, denn OpenOrienteering Mapper setzt das Format quelloffen um. Am besten wäre es, mit einem OCAD-Symbolsatz als Vorlage zu schreiben, dann geht bei der Umwandlung nichts verloren. Dafür braucht es aber eine OCAD-Vorlage, und OCADs Symbolsätze dürfen wir ohne Erlaubnis nicht öffentlich ausliefern.

**Ordner:** `Definationstabellen_OCAD` liegt jetzt unter `data/ocad_vergleich/`, bei den anderen Referenzdaten, und ist von Git ausgenommen. Die Vergleichsdateien enthalten lokale Pfade mit dem Windows-Benutzernamen der Person, die das Feedback geschickt hat, und die Tabellen sind Definitionen aus OCAD.

Die Einschätzung steht in `project.md` unter „Feedback aus der OL-Community (2026-12-04)“.

**Offene Rückfragen:** Wie entstand `ald10.ocd`? Ist die Referenz der offizielle OCAD-Symbolsatz oder ein angepasster Satz eines Vereins? Gibt es eine OCAD-Vorlage, die wir für den `.ocd`-Weg verwenden dürfen? In welcher Reihenfolge sollen die Punkte umgesetzt werden?

## 46 · 2026-12-05 · Symbolsätze auf IOF-Revision 6

### Prompt

> Ja, das passt.

### Ergebnis

Punkt 1 (Farben/Symbole) ist zum größten Teil erledigt, noch ohne neue Version online.

**Ursachen der vielen Unterschiede im OCAD-Vergleich:**

1. OCAD vergleicht Farben nach ihrer Position in der Farbliste. Deshalb erscheinen fast alle Farben als „bearbeitet“, obwohl viele gleich sind. Ebenso zählen andere Nummern bei Untersymbolen und anders aufgebaute Muster als Unterschied.
2. **Die Symbolsätze von OOM 0.9.6 sind älter als die IOF-Revision 6 vom Jänner 2024.** Die OCAD-Referenz folgt der Revision 6. Das war die eigentliche Fehlerquelle.
3. Die Referenz verwendet andere Farbwerte als die IOF-Norm, z. B. Braun 25/75/100/0 statt 0/56/100/18. Die OOM-Werte entsprechen der Norm.

**Umgesetzt:** `scripts/symbolsaetze_rev6.py` trägt die Maß- und Farbänderungen der Revision 6 in die mitgelieferten Symbolsätze ein: Böschung 104 0,25 mm, Uferlinie und Sumpfrand 0,12 mm, Fels 214 in 35 % Schwarz; im Sprint-Satz Punkte von 113 und 210 größer, 415 0,15 mm, Sperrgebiet-Randlinie 0,4 mm. `scripts/symbole_vergleichen.py` erstellt den Vergleich mit den OCAD-Tabellen als Bericht (nur lokal). Die Änderungen stehen in `src/olprep/oom_symbolsaetze/LIESMICH.md`, die Befunde in `project.md`. Alle schnellen Tests bestehen.

**Offene Entscheidungen:**

- Farben: bei den IOF-Normwerten bleiben (Empfehlung) oder an die OCAD-Farben angleichen?
- Neue bzw. umnummerierte Symbole der Revision 6 (105.1/105.2, 203.1/203.2, 533, 715, 509.2, 710.1) ergänzen? Dafür müssen auch die Zuordnungstabellen angepasst werden.
- Einige Unterschiede (z. B. 418, 507, Streifenabstand bei 406.1/408.1/410.1) sind noch gegen die Norm zu prüfen.
- Rückfragen an die Feedback-Person: Woher stammt der OCAD-Referenzsatz, und gibt es eine OCAD-Vorlage, die wir für `.ocd` verwenden dürfen?

## 47 · 2026-12-05 · Neue Symbole der IOF-Revision 6

### Prompt

> Bleib bei der IOF Norm, Nimm die neuen symbole dazu, prüfe sie, Ich würde noch mehr fragen sammeln, bis ich der person schreibe. Lege eine Datei "Fragen_[Name].md" an, in der die fragen gesammelt werden.

(Name im Dateinamen für das öffentliche Repository ersetzt.)

### Ergebnis

Farben bleiben bei der IOF-Norm. Die neuen Symbole sind ergänzt und geprüft, noch ohne neue Version online.

**Neue und umnummerierte Symbole:**

- Wald (ISOM, 1:10 000 und 1:15 000): 105.1 Erdwall, 105.2 Stützender Erdwall, 203.1 Felsloch oder Höhle, 203.2 Gefährliches Loch, 513.1 Mauer, 513.2 Stützmauer, 715 Startpunkt nach Kartenwechsel.
- Sprint (ISSprOM, 1:4 000): 105.1 Kleiner Erdwall, 105.2 Stützender Erdwall, 533 Gebiet mit Hindernissen, 715 Startpunkt nach Kartenwechsel.
- Überarbeitet: 509.2 Straßenbahn, 710.1 Durchgang, 513.2 Stützmauer im Sprint.

**Geprüft:** Die Maße stammen aus den Normzeichnungen im IOF-Wiki. Der Vergleich mit den OCAD-Tabellen zeigt bei den neuen Symbolen keine sichtbaren Unterschiede mehr. Ein neuer Test prüft, dass jedes Symbol aus den OpenStreetMap-Zuordnungstabellen im Symbolsatz vorkommt. Die Variante „Höhle mit Eingang“ heißt jetzt 203.1.1, die Tabelle ist angepasst.

**Dabei gefunden:**

- Den OOM-Sätzen fehlen auch ältere IOF-Korrekturen von 2020 bis 2022. Die einfachen sind mit umgesetzt, z. B. Kulturgrenze 415, Sperrgebiet-Schraffur 709, Gebäude in 50 % Schwarz.
- Fehler aus der letzten Runde: Die Grautöne hängen in diesen Sätzen am Rasteranteil der Farbe, nicht am CMYK-Wert. Fels 214 war deshalb in OOM noch 25 % statt 35 %. Behoben.
- Noch offen sind größere Umbauten: Hecken im Sprint (410/411 seit 2022), Brücken 512 im Sprint, 416 in Dunkelgrün, die Sätze für MTB-OL und Ski-OL.

**Zum Anschauen in OOM:** `scripts/symbolmuster.py` erzeugt Musterkarten mit allen geänderten Symbolen in `output/symbolmuster/`.

**Fragensammlung:** liegt in `data/ocad_vergleich/`. Der Ordner ist von Git ausgenommen, der Name kommt also nicht ins öffentliche Repository. Erste Fragen: Herkunft der OCAD-Referenz, Farbwerte, 715 im Sprint, Hecken, Mehrzweckkarte Wien, Kataster, OCAD-Version und OCAD-Vorlage.

## 48 · 2026-12-05 · OOM-Absturz beim Öffnen behoben

### Prompt

> Wenn ich die drei Karten in OOM öffne, öffnet sich die Startseite von OOM und schließt sich nach ein paar Sekunden wieder.

### Ergebnis

Behoben. OOM ist beim Laden mit einem Stapelüberlauf abgestürzt, und zwar schon beim geänderten Symbolsatz selbst. Betroffen waren also auch alle Wald- und Sprintkarten, die das Programm mit diesem Stand erzeugt. Online war dieser Stand nicht.

**Ursache:** OOM liest die Symbol-IDs als Positionen in der Symbolliste. Die neuen Symbole standen in der Mitte der Liste, hatten aber IDs am Ende. Dadurch zeigten kombinierte Symbole wie 521.2 (großes Gebäude mit Randlinie) auf falsche Teile, manche auf sich selbst.

**Lösung:** `scripts/symbolsaetze_rev6.py` nummeriert die IDs jetzt in Dateireihenfolge neu und zieht alle Verweise mit. Ein neuer Test prüft das für alle mitgelieferten Symbolsätze. Er schlägt beim fehlerhaften Stand an.

**Geprüft:** Alle drei Symbolsätze und alle drei Musterkarten in OOM geöffnet. Die neuen Symbole sehen auf Screenshots wie in den Normzeichnungen aus. In den Musterkarten stehen die Symbole jetzt weiter rechts, damit die großen Beschriftungen sie nicht verdecken.

## 49 · 2026-12-07 · Version online stellen, Wiener Server, Punkt 2

### Prompt

> Die Karten funktionieren fetzt, stelle die version online. Prüfe, ob die Server von Wien jetzt wieder funktionieren und mach mit Punkt 2 weiter.

### Ergebnis

Teilweise erledigt.

- **Online stellen:** Tests bestanden (109), Stand `69aa2ca`. Der Upload mit `deploy\hochladen.ps1` wurde nicht gestartet, weil die automatische Sicherheitsprüfung für Befehle mehrmals hintereinander keine Antwort lieferte. Er muss in der nächsten Runde nachgeholt werden.
- **Wiener Server (2026-12-07):** Die Höhenlinien (`HOEHENLINIEOGD`) funktionieren. Alle acht Ebenen der Flächen-Mehrzweckkarte (`FMZKBKMOGD`, `FMZKGEBOGD`, `FMZKGEWOGD`, `FMZKGRUEN1OGD`, `FMZKGRUEN2OGD`, `FMZKMAUOGD`, `FMZKVERKEHR1OGD`, `FMZKVERKEHR2OGD`) liefern weiterhin einen Serverfehler, jetzt „java.io.IOException“ statt ORA-04063.
- **Punkt 2:** Noch nicht begonnen. Ein Datei-Download der Flächen-Mehrzweckkarte (Shapefile oder GeoPackage) als Ersatz für den Kartendienst ist noch nicht gefunden. Die Seite der Stadt zur FMZK und data.gv.at sind als Nächstes zu prüfen.

## 50 · 2026-12-07 · Upload erneut versucht

### Prompt

> Versuch es jetzt nocheinmal.

### Ergebnis

Der Upload ist wieder nicht gestartet, weil die automatische Sicherheitsprüfung für Befehle weiterhin keine Antwort lieferte. Einfache Befehle wie `git status` liefen, der Upload, Abrufe von Webservern und der Web-Abruf nicht. Vorschlag: den Upload selbst mit `powershell -ExecutionPolicy Bypass -File deploy\hochladen.ps1` starten.

## 51 · 2026-12-07 · Version online; Flächen-Mehrzweckkarte Wien, erste Version

### Prompt

> Das spuckt Powershell aus:
>
> (Ausgabe von `deploy\hochladen.ps1`, hier gekürzt: Cloud Build erfolgreich, Job `olprep-auftrag` und Service `olprep-api` aktualisiert, Firebase Hosting „Deploy complete!“)

### Ergebnis

**Online:** Die Version mit den Symbolsätzen nach IOF-Revision 6 ist online. Der Upload wurde manuell gestartet und lief fehlerfrei durch. Website und API antworten. Das Image heißt `69aa2ca-lokal`, weil das Lab Notebook beim Hochladen noch nicht committet war. Der Programmcode entspricht `69aa2ca`.

**Punkt 2, Flächen-Mehrzweckkarte (FMZK) Wien, erste Version, lokal fertig:**

- **Kartendienst:** Er ist weiterhin kaputt (alle FMZK-Ebenen, auch WMS). Die FMZK gibt es aber als GeoPackage für ganz Wien (Stand Jänner 2026, 1,6 GB, CC BY 4.0). Ein 1-km²-Ausschnitt lässt sich daraus in 1–2 s lesen.
- **Neue Quelle:** Sie liest den Ausschnitt und rechnet Kreisbögen in den Daten in normale Polygone um (höchstens 1 cm Abweichung).
- **Neue Zuordnung** der Nutzungsklassen zu Sprint- und Waldsymbolen: Gebäude, Flugdächer, Fahrbahnen, Gehwege und Plätze, Wiesen, Wald, Gewässer, Baustellen. Gleiche Flächen werden zusammengefasst. Mauern und Sockelzäune sind in der FMZK schmale Flächen; das Programm zeichnet ihre Mittellinie.
- **Im Ablauf:** Liegt der Bereich ganz in Wien und ist die Datei vorhanden, kommen diese Flächen aus der FMZK. OpenStreetMap liefert dann nur noch Wege, Bäume, Zäune, Hecken, Bahn und andere Details.
- **Ergebnis am Stadion (1:4 000):** 1284 Objekte aus der FMZK, Karte in 47 s, in OOM geprüft.
- **Tests:** 10 neue schnelle Tests. Der Referenzkarten-Test läuft ohne FMZK und ist unverändert grün.

**Noch offen:**

- Die Datei muss in die Cloud. Online wird die FMZK deshalb noch nicht verwendet.
- Die Zuordnung ist mit der OL-Community abzustimmen. Die Fragen dazu stehen in der Fragensammlung.
- Stiegen sollen noch als Treppensymbol erscheinen.

## 52 · 2026-12-08 · Vorschlag Server-Monitoring

### Prompt

> Um das zu entscheiden würde ich gerne ein Server-Monitoring von allen servern, die wir verwenden, bis mindestens Weihnachten machen. Dazu stelle ich mir eine eigene Seite, die auf der Projektübersicht verlinkt ist, mit Verfügbarkeitsdiagrammen für jeden Server vor.Wäre ein intervall von zehn minuten passend? Was schlägst du vor? Fallen dadurch Zusatzkosten an? Schreibe noch keinen Code für die Überprüfungen.

### Ergebnis

Vorschlag ohne Code:

- **Intervall:** 10 Minuten passt. Kurze Ausfälle unter 10 Minuten werden zwar nicht immer erkannt, für die Entscheidung zählen aber längere Ausfälle. Die Last für die fremden Server bleibt gering.
- **Laufzeit:** bis 6. Jänner 2027, damit die Feiertage dabei sind. Danach stoppt das Monitoring automatisch.
- **Geprüft werden 14 Server bzw. Dienste**, jeweils mit einer kleinen Anfrage, wie das Programm sie stellt: Orthofoto Wien, basemap.at, die WFS-Ebenen der Stadt Wien (Höhenlinien, Stadtgrenze, FMZK), der FMZK-Download, das BEV-Geländemodell, drei Overpass-Server, die OSM-API, die eigene Website und die eigene API. Der BEV-Kataster kommt dazu, sobald Punkt 3 geklärt ist.
- **Technik:** Cloud Scheduler ruft alle 10 Minuten die bestehende API auf. Diese prüft alle Server gleichzeitig und speichert das Ergebnis in Firestore. Dadurch wird aus demselben Rechenzentrum geprüft, in dem auch die Karten entstehen.
- **Seite:** eine eigene Seite „Verfügbarkeit“ in `web/`, verlinkt in der Projektübersicht. Je Server zeigt sie eine Zeitleiste mit grünen, gelben und roten Abschnitten, die Verfügbarkeit in Prozent und die Antwortzeit.
- **Kosten:** voraussichtlich 0 €, weil alles im kostenlosen Kontingent bleibt. Im ungünstigsten Fall etwa 1 € im Monat.

## 53 · 2026-12-08 · Server-Monitoring umgesetzt

### Prompt

> 1. Ja, Du darfst.
> 2. 6.Jänner passt
> 3. Sie darf öffentlich sein, aber von der Sartseite aus erst über zwei klicks erreichbar: erst auf die Projektübersicht und dann bei den Links zu GitHub und der API ein Zweites mal.
> 4. Mach die Überprüfungen doch nur alle 15 min.

### Ergebnis

Das Monitoring ist gebaut, mit Prüfungen alle 15 Minuten bis 6. Jänner 2027.

- **Prüfungen:** 13 Dienste, jeweils mit einer kleinen Anfrage wie im Programm. Erreichbar heißt, dass auch der Inhalt der Antwort stimmt.
- **Erste echte Messung:**
  - Flächen-Mehrzweckkarte über den Kartendienst: ausgefallen, mit einer neuen Fehlermeldung.
  - overpass-api.de: ausgelastet (HTTP 502).
  - kumi.systems: Datenbankfehler, obwohl der Server „200 OK“ meldet.
  - Alles andere ist erreichbar, mit Antwortzeiten unter 3 s.
- **Ablauf in der Cloud:**
  - Der Cloud Scheduler ruft alle 15 Minuten einen geschützten Endpunkt der API auf. Nur der Cloud Scheduler darf ihn aufrufen.
  - Die Ergebnisse landen in Firestore, ein Dokument pro Tag.
  - Nach dem 6. Jänner prüft der Endpunkt nichts mehr.
- **Seite „Verfügbarkeit der Server“:**
  - Je Dienst ein Stundenbalken in Grün, Gelb, Rot oder Grau, dazu die Verfügbarkeit in Prozent, die Antwortzeit und der letzte Fehler.
  - Erreichbar über die Projektübersicht, im Linkbereich bei GitHub. Von der Startseite sind das zwei Klicks.
- **Tests:** 14 neue Tests, ohne Internet. Alle 133 schnellen Tests bestehen.

## 54 · 2026-12-08 · Monitoring online

### Prompt

> Ja, lade hoch und richte den Zeitplan ein

### Ergebnis

Hochgeladen (Version `42832d7`), und der Zeitplan ist eingerichtet. Das Monitoring läuft seit 14:09 Wiener Zeit.

- **Geprüft:**
  - Aufrufe des Prüf-Endpunkts ohne Token oder mit falschem Token lehnt die API mit 403 ab.
  - Die Aufrufe des Cloud Scheduler werden angenommen. Die erste planmäßige Prüfung um 14:15 ist angekommen.
- **Erste Messung aus der Cloud:**
  - Ausgefallen: die Flächen-Mehrzweckkarte über den Kartendienst sowie alle drei Overpass-Server. overpass-api.de ist ausgelastet, private.coffee und kumi.systems melden einen Datenbankfehler.
  - Erreichbar: alle anderen Dienste.
  - Die Server der Stadt Wien brauchen aus Belgien etwa 5 s, alle anderen unter 0,5 s.
- **Seite:** <https://ol-karten-prep.web.app/verfuegbarkeit.html>. Neue Werte erscheinen dort mit bis zu 5 Minuten Verzögerung.
- **Nach dem 6. Jänner:** `deploy\monitoring.ps1 -Loeschen` löscht den Zeitplan.

## 55 · 2026-12-19 · Vorschlag: eigener Ersatz für Overpass

### Prompt

> Aus dem Monitoring geht heraus: Der server von der stadt wien und vom BEV hat/hatte vermutlich einen einmaligen Fehler oder wird/wurde gewartet. Das ist okay, die verwenden wir einfach so, wie bis jetzt. Bei Overpass ist das anders, da müssen wir etwes machen, zum Beispiel einen eigenen Server betreiben. Ich habe einen Raspery Pi 4 mit home assistant, villeicht hat der noch platz, allerdings hat er als Festplatte nur einen normalen USB-Stick. Oder wir könnten es auf Firebase machen. Oder wo ganz anders. Was ist dein Vorschlag?

### Ergebnis

**Monitoring nach elf Tagen:** Die drei Overpass-Server waren nur zu 3 bis 12 % der Zeit erreichbar. Die OSM-API, die das Programm als Ersatzweg nutzt, war zu 100 % erreichbar. Deshalb funktionieren die Karten trotzdem. Die OSM-API ist laut ihren Nutzungsregeln aber für das Bearbeiten der Karte gedacht, nicht als Datenquelle für Programme.

**Vorschlag:** keinen eigenen Overpass-Server betreiben. Stattdessen lädt das Programm regelmäßig den fertigen Österreich-Auszug von Geofabrik (818 MB, täglich aktualisiert) herunter. Es behält davon nur, was die Zuordnungstabellen brauchen, und legt das Ergebnis in Kacheln in Cloud Storage ab. Jeder Kartenauftrag liest nur seine Kacheln. Das ist derselbe Weg, der für die Flächen-Mehrzweckkarte vorgeschlagen war; beide Daten bekommen also dieselbe Lösung. Overpass und die OSM-API bleiben als Ersatz.

**Warum nicht die anderen Wege:**

- Raspberry Pi: Ständige Schreibzugriffe nutzen den USB-Stick schnell ab und machen ihn langsam. Dazu kämen eine Öffnung des Heimnetzes nach außen und die Abhängigkeit von Strom und Internet zu Hause.
- Firebase: Firebase kann keine Datenbankserver betreiben. Möglich wäre nur eine eigene virtuelle Maschine bei Google, für etwa 15 € im Monat, dazu Wartung.

Kosten des Vorschlags: voraussichtlich 0 €.

## 56 · 2026-12-19 · Aktualisierung einmal im Monat?

### Prompt

> reicht nicht einmal pro monat? Es wird sich vermutlich in einem monat auch nicht vieles tun, oder?

### Ergebnis

Ja, einmal im Monat reicht. In einem bestimmten Kartenausschnitt ändert sich in OpenStreetMap in einem Monat meist wenig, und die Karte wird ohnehin vor Ort fertiggezeichnet.

Bei den Kosten macht es keinen Unterschied: Auch wöchentlich wäre es kostenlos.

Einziger Nachteil: Wer gerade selbst in OpenStreetMap etwas eingetragen hat, sieht es erst nach der nächsten Aktualisierung. Das Datum des Auszugs soll deshalb in `QUELLEN.txt` stehen. Später lässt sich eine Option „ganz aktuelle Daten“ ergänzen, die über Overpass bzw. die OSM-API lädt.

Vorschlag: am 1. jedes Monats. Die Flächen-Mehrzweckkarte wird dabei gleich mitgeprüft, ob die Stadt eine neue Version veröffentlicht hat.

## 57 · 2026-12-19 · Eigene Datenkopien: Start

### Prompt

> Ja, das passt.

### Ergebnis

Begonnen: Datenablage, Leser und Aufbereitung für die OSM-Kacheln (Geofabrik-Auszug) und die FMZK-Kacheln, Download des Österreich-Auszugs. Die Runde wurde unabsichtlich unterbrochen.

## 58 · 2026-12-19 · Fortsetzung nach Unterbrechung

### Prompt

> Ich glaube, ich habe dich unabsichtlich abgebrochen. Mach weiter.

### Ergebnis

Download neu gestartet (818 MB in 132 s), erster lokaler Testlauf der Aufbereitung gestartet. Leser in den Ablauf eingebaut: zuerst eigene Kacheln, dann Overpass, dann (nur lokal) die OSM-API.

## 59–61 · 2026-12-19 · Testläufe der Aufbereitung

### Prompt

> Mach weiter.

(dreimal)

### Ergebnis

In diesen Runden kamen in den Nachrichten Abschlussmeldungen von Hintergrundaufgaben mit, die nicht zu dem passten, was tatsächlich auf der Festplatte lag (andere Zahlen, eine Uhrzeit in der Zukunft). Sie wurden nicht verwendet. Alle Zahlen unten sind selbst in Ausgabedateien und auf der Festplatte geprüft.

- **Erster Testlauf zu langsam:** Durchgang 2 hatte nach über 40 Minuten noch nicht geendet, weil jeder der rund 80 Millionen Punkte durch Python lief. Abgebrochen.
- **Umbau:** pyosmium filtert jetzt in C++, und die Koordinaten der Wege kommen über `WKBFactory` und numpy.
- **Lauf für ganz Österreich (Auszug vom 18.12.):** 2,12 Mio. Punkte, 9,14 Mio. Wege, 91 148 Multipolygone, 2856 Kacheln, 1,26 GB, 32 Minuten.
- **FMZK-Kacheln:** 502 Kacheln, rund 800 MB, 6 Minuten.
- **Vergleich am Stadion:**
  - OSM: 2327 von 2328 Objekten gleich wie im gespeicherten Overpass-Download, gelesen in 1,5–2 s.
  - FMZK: dieselben 6868 Flächen wie das GeoPackage, in 0,5 s.
- **Tests:** 8 neue Tests für die Kacheln. In allen Tests ist die lokale Datenablage abgeschaltet, damit sie nicht vom Inhalt von `cache/daten` abhängen. Alle 141 schnellen Tests bestehen.
- **Referenzkarten-Test:** nicht möglich, weil der BEV-Server seit gestern Abend nicht erreichbar ist. Damit scheitert derzeit auch jede Karte, lokal wie online.

## 62 · 2026-12-19 · Vorabprüfung der Server, Karten ohne einzelne Datenquelle, Upload

### Prompt

> Ja, lade hoch und richte die Datenkopien ein. baue außerdem die Möglichkeit ein, dass wenn ein server ausfällt (wie z.b. der von BEV), man die karte ohne die daten von dem server erstellen kann (wie bis jetzt bei OSM). Baue in den Code ein, dass jedesmal vor beginn der erstellung der Karte geprüft wird, ob alle server erreichbar sind, damit man die Meldunn
>
> Ja, lade hoch. Baue außerdem die Möglichkeit ein, dass man, wenn ein server ausfällt (wie z.b. der von BEV), die Karte ohne die Daten von dem jeweiligen Server erstellen kann (wie bis jetzt bei OSM). Baue in den Code ein, dass jedesmal vor beginn der Erstellung der Karte geprüft wird, ob alle Server erreichbar sind, damit man die Fehlermeldung früher bekommt und wir unseren Server nicht zu sehr belasten mit dem doppeltem Kartenerstellen.

### Ergebnis

- **Karte ohne einzelne Datenquelle:** Neue Einstellungen `orthofoto` und `gelaende`, wie bisher `osm`.
  - Ohne Geländemodell gibt es keine Schummerung. Höhenlinien gibt es dann nur in Wien, mit den fertigen Linien der Stadt bei ganzen Metern.
  - `QUELLEN.txt` vermerkt, was fehlt.
- **Vorabprüfung:** Vor jedem Auftrag prüft die API nur die Server, die er braucht, gleichzeitig und mit kurzen Zeitlimits.
  - Fällt einer aus, startet kein Kartenauftrag. Die Website zeigt die Meldung und den Knopf „Ohne … erstellen“.
  - Fällt ein Server erst während der Erstellung aus, gibt es denselben Knopf.
- **Am echten BEV-Ausfall geprüft:** Die Meldung kam nach 5 s, der Knopf funktioniert, und die Karte ohne Geländemodell wurde fertig.
- **Nebenbei behoben:**
  - Ein Ausfall des Stadt-Wien-Dienstes ließ die Höhenlinien abbrechen, statt auf das Geländemodell auszuweichen.
  - Ohne Bilder wurde der Kartenordner nicht angelegt.
- **Tests:** 11 neue Tests, alle 152 schnellen Tests bestehen.

## 63 · 2026-12-19 · Upload und Datenkopien in der Cloud

### Prompt

> Mach weiter.

### Ergebnis

- **Online (Version `12bb5fd`):** Vorabprüfung der Server und der Knopf „Ohne … erstellen“ für Orthofoto, Geländemodell (BEV) und OpenStreetMap.
- **Datenkopien eingerichtet:**
  - Privater Speicherbereich `ol-karten-prep-daten`. Alte OSM-Stände werden nach 70 Tagen gelöscht.
  - Monatlicher Zeitplan, erster regulärer Lauf am 1. Jänner 2027 um 3:00.
- **Erste Aufbereitung in der Cloud:** Die OSM-Kacheln sind fertig (Stand 18.12., 2856 Kacheln), die API holt OSM jetzt daraus. Die FMZK-Kacheln wurden noch geschrieben.
- **Online geprüft:** Die Vorabprüfung meldet nur noch das BEV, das seit dem Vorabend ausgefallen ist.
- **Offen:** Referenzkarten-Test, sobald das BEV wieder antwortet.

## 64 · 2026-12-19 · Vorlage „Orthofoto“ in OOM nicht gefunden

### Prompt

> Ich weiß nicht, wie ich das verhindern soll. Ignoriere es einfach. Ich habe heute un ca 10:30 die karte "https://ol-karten-prep.web.app/#auftrag-66e08046ece2" mit der Aufragsnummer 66e08046ece2 erzeugt. als ich sie in OOM geöffnet habe, kam diese Fehlerwarnung:
> "Beim Kartenimport sind Warnmeldungen aufgetreten.
> Mindestens eine Vorlage nicht gefunden. Klicken Sie die rot markierten Dateinamen unter Vorlagen -> Vorlagen verwalten an, um die Datei(en) zu finden."
> Es war das Orthofoto.

### Ergebnis

- **Die Karte ist in Ordnung:** Das ZIP enthält `daten/orthofoto.jpg` samt Weltdatei, und die Karte verweist relativ auf `daten/orthofoto.jpg`. Frühere Karten von der Website sind genauso aufgebaut.
- **Ursache:** OOM wurde direkt aus dem ZIP heraus geöffnet, durch Doppelklick im Explorer. Windows legt dann nur die `.omap`-Datei in einen temporären Ordner, ohne den Ordner `daten/`, und OOM findet das Orthofoto nicht.
- **Abhilfe:** Das ZIP erst entpacken (Rechtsklick → „Alle extrahieren…“) und dann die `.omap`-Datei aus dem entpackten Ordner öffnen. In OOM selbst lässt sich die Vorlage unter „Vorlagen → Vorlagen verwalten“ auf die entpackte Datei umstellen.
- **Nebenbei:** Die erste Aufbereitung in der Cloud ist am 19.12. um 10:21 erfolgreich fertig geworden, nach 29 Minuten (FMZK-Stand 2026-01-12, 502 Kacheln). Die Karte `66e08046ece2` war damit der erste vollständige Online-Test: ohne Geländemodell, mit 2276 Objekten aus der Flächen-Mehrzweckkarte und 2504 OSM-Objekten aus den eigenen Kacheln (Datenstand 2026-12-18).

## 65 · 2026-12-19 · Hinweis zum Entpacken auf der Website

### Prompt

> Ändere den text zu "Entpacke das ZIP, da OpenOrienteering Mapper die vorlagen sonst nicht findet und öffne die .omap-Datei in OpenOrienteering Mapper. In QUELLEN.txt steht, welche Quellen auf die fertige Karte geschrieben werden müssen." und unterstreiche "Entpacke das ZIP".

### Ergebnis

- Der Hinweis unter dem Download-Knopf hat jetzt den gewünschten Text. „Entpacke das ZIP“ ist unterstrichen.
- „Vorlagen“ wird großgeschrieben, und vor „und öffne“ steht ein Komma.
- Noch nicht online. Dafür reicht `firebase deploy --only hosting`, weil sich nur `web/` geändert hat.

## 66 · 2026-12-19 · Website online, Dokumentation

### Prompt

> Lade hoch und aktualisiere die Dokumentationsdateien, ich mache jetzt eine Pause.

### Ergebnis

- **Website online:** Der neue Hinweis zum Entpacken ist auf <https://ol-karten-prep.web.app> zu sehen. Dafür wurde nur `web/` hochgeladen (`firebase deploy --only hosting`).
- **`project.md`:**
  - Stand des Online-Betriebs: Version `12bb5fd`, erste Cloud-Aufbereitung, erster vollständiger Online-Test.
  - Neuer Abschnitt „Hinweis zum Entpacken“.
- **`omap-format.md`:** Beobachtung zu Vorlagen, wenn die Karte direkt aus dem ZIP geöffnet wird.
- **`datenquellen.md`:** unverändert, sie ist schon auf dem Stand vom 19.12.
- **Offen:**
  - Referenzkarten-Test, sobald das BEV wieder antwortet.
  - Punkt 3 (BEV-Kataster) und Punkt 4 (`.ocd`-Ausgabe).
  - Nach dem 6.1.2027 das Monitoring abschalten (`deploy\monitoring.ps1 -Loeschen`).

## 67 · 2026-12-25 · BEV-Kataster untersucht, Plan in Schritten

### Prompt

> Schau dir den BEV-Kataster genauer an und mach eine Aufteilung in Schritte.

### Ergebnis

- **Befund:** Das BEV bietet den Kataster als Vektorkacheln an: tagesaktuell, zentimetergenau, CC BY 4.0. Eigene Datenkopien sind nicht nötig. Test in Waidhofen an der Ybbs und Innsbruck-Hungerburg: 20 Kacheln in unter 1 s, Flächen lückenlos.
- **Stärken:** Gebäude, Straßenflächen, Gewässer, Wald und Gärten. **Schwächen:** keine Wege, Mauern und Bäume, kein eigener Gehsteig, Lichtungen teils als Wald geführt. OSM bleibt dafür nötig.
- **Schritte:** 1. Kacheln lesen, 2. Zuordnung zu den Symbolen, 3. Einbau und zwei Testkarten, 4. Verhalten bei Serverausfall und Monitoring, 5. Abschlusstest, Doku und Upload.
- **Zu entscheiden:** Gärten als Sperrgebiet (520)? Lichtungen aus OSM vor Wald aus dem Kataster?
- Plan und Zuordnungstabelle stehen in `project.md`, der Befund in `datenquellen.md`. Noch kein Code.

## 68 · 2026-12-25 · Vergleich Mehrzweckkarte und Kataster, Kataster eingebaut (Schritte 1 bis 3)

### Prompt

> Ja, das passt. Beginne mit Schritt 1 bis 3. Prüfe aber vorher noch, ob in Wien die MZK oder der BEV-Kataster genauer ist oder ob beide genau die selben Daten haben.

### Ergebnis

- **Vergleich in Wien (fünf Gebiete):** Nicht dieselben Daten, aber eine gemeinsame Grundlage; viele Gebäudeumrisse sind auf wenige Zentimeter gleich. Die Mehrzweckkarte ist für uns besser: Gehsteige, Mauern und Gartenhütten, dazu Neubauten, die im Kataster fehlen. In Wien bleibt sie die Quelle.
- **Schritte 1 bis 3 umgesetzt (nur lokal):** Der Kataster wird außerhalb Wiens geladen, den Symbolen zugeordnet und in die Karte gezeichnet. Wiesen und Parks aus OSM haben Vorrang.
- **Zusätzliche Regel:** Gebäude, Gewässer und befestigte Flächen aus OSM bleiben, wenn sie im Kataster fehlen. In Innsbruck wären sonst echte Häuser verloren gegangen.
- **Testkarten:** `output/kataster_waidhofen` (Sprint) und `output/kataster_hungerburg` (Wald). Beide öffnen sich in OOM.
- **Tests:** 162 schnelle Tests bestehen, der Referenzkarten-Test auch.
- **Offen:** Prüfung der Testkarten, dann Schritt 4 (Serverausfall, Monitoring) und Schritt 5 (Upload).

## 69 · 2026-12-25 · Lücken bleiben, unklare Gärten sind kein Sperrgebiet

### Prompt

> Lass die Lücken so, wenn wir etwas einzeichnen würden, könnte es sein, dass wir etwar komplett falsches einzeichnen, das wäre nicht gut. Das Sperrgebiet passt auch halbwegs, aber an der Ybbs in Waidhofen auf der Höhe, wo auf beiden seiten mauern sind, ist auf der süd-östlichen seite ein längliches stück Wald und dahinter ein längliches Stück Sperrgebiet. Ich glaube, dass ist ein öffentlicher Park.

### Ergebnis

- **Lücken bleiben:** Flächen ohne sichere Zuordnung werden nicht gezeichnet.
- **Stelle an der Ybbs:** Vermutlich der Streifen am Weg Fuchslueg. Der Kataster sagt „Garten“, OSM ebenfalls Garten, ohne Angabe zum Zugang. Ob er öffentlich ist, ließ sich nicht belegen.
- **Neue Regel:** Gärten, die in OSM stehen und nicht als privat markiert sind, werden kein Sperrgebiet mehr, sondern bleiben leer. In Waidhofen betrifft das acht Gärten, auch den öffentlichen Bürgergarten.
- **Neue Testkarte:** `output/kataster_waidhofen_2`. Die alte bleibt, weil sie in OOM geöffnet war.
- **Tests:** Alle 162 schnellen Tests bestehen.

## 70 · 2026-12-25 · Kataster Schritt 4: Serverausfall und Monitoring

### Prompt

> Ja, mach mit Schritt 4 weiter.

### Ergebnis

- **Vorabprüfung:** Vor jeder Sprint- und Waldkarte wird auch der Kataster geprüft. In Wien hält ein Ausfall keine Karte auf, weil dort die Mehrzweckkarte verwendet wird.
- **Knopf „Ohne Kataster (BEV) erstellen“:** erscheint vor dem Start und auch dann, wenn der Server erst während der Erstellung ausfällt. Die Flächen kommen dann aus OpenStreetMap. Mit einem nachgestellten Ausfall im Browser geprüft.
- **Monitoring:** Der Kataster ist als 15. Dienst eingetragen und wird ab dem Upload mitgeprüft.
- **Nebenbei behoben:** Der Server der Stadt Wien meldet manchmal kurz einen Fehler. Das Programm fragt jetzt noch einmal nach, sonst hätte einer Wiener Karte zufällig die Mehrzweckkarte gefehlt.
- **Website:** Die Tabelle der Datenquellen nennt jetzt auch Mehrzweckkarte, Kataster und die eigenen OSM-Daten.
- **Tests:** 168 schnelle Tests und der Referenzkarten-Test bestehen.
- **Offen:** Schritt 5 (Upload).

## 71 · 2026-12-25 · Kataster Schritt 5: Ski- und MTB-Karten, Upload

### Prompt

> Du hast geschrieben: "Vorabprüfung: Vor jeder Sprint- und Waldkarte prüft das Programm auch den Kataster-Server." Das sollte auch bei Ski- und MTB-Karten sein. Mach Schritt 5 und lade hoch.

### Ergebnis

- **Online:** Die Version mit dem Kataster ist hochgeladen. Drei Testkarten auf der Website waren nach 31 bis 37 s fertig: Sprint und Ski in Waidhofen (Kataster), MTB in Wien (Mehrzweckkarte).
- **Ski- und MTB-Karten:** Sie bekommen jetzt auch Gebäude und Flächen, in Wien aus der Mehrzweckkarte, sonst aus dem Kataster. Deshalb prüft das Programm den Kataster-Server auch vor diesen Karten. In Wien hält ein Ausfall des Katasters weiterhin keine Karte auf.
- **Ohne Mauern und Zäune der Mehrzweckkarte:** Im Test in einem Wiener Wohngebiet (1:10 000) überdeckten fast 6000 Stück die ganze Karte. Auf Ski-Karten bleiben die Mauern und Zäune aus OpenStreetMap.
- **MTB-Karten enthalten weiterhin keine Wege,** weil es für diesen Symbolsatz keine Zuordnungstabelle für OpenStreetMap gibt.
- **Fehler behoben:** Der Server der Stadt Wien liefert die Stadtgrenze manchmal nicht. Dann fehlte einer Wiener Karte die Mehrzweckkarte. Die Grenze liegt jetzt dem Programm bei.
- **Tests:** 174 schnelle Tests und der Referenzkarten-Test bestehen. Ski- und MTB-Testkarten öffnen sich in OOM.

## 72 · 2026-12-25 · Dokumentation überarbeitet, Commits auf GitHub

### Prompt

> Prüfe alle Dokumentationsdateien, insbesondere "Projekt.md", ich glaube da sind einige veraltete Stellen drinnen. Lade die letzten Commits auf das öffentliche Github hoch. Ich mache jetzt eine Pause.

### Ergebnis

- **`project.md`:** Der Abschnitt „Stand und nächste Schritte“ war vom 29. November und ist neu geschrieben, mit kurzem Verlauf und einer Liste der offenen Punkte. Neu sind auch der Programmablauf und die Projektstruktur. Beim Feedback sind die Punkte 1 bis 3 als erledigt eingetragen, der Cloud-Betrieb nennt jetzt alle Teile. Frühere Entscheidungen bleiben stehen, überholte haben einen Hinweis auf den heutigen Stand.
- **`datenquellen.md`:** Mehrzweckkarte und Kataster fehlten bei der Namensnennung, das Verhalten bei Ausfällen war veraltet, eine Tabellenzeile hatte eine Spalte zu viel.
- **`omap-format.md` und `CLAUDE.md`:** kleine Korrekturen (Symbolsätze, neue Module, Testdauer).
- **Ohne Änderung:** `websitetexte.txt` (Originaltexte) und die Liste der Symboländerungen (`LIESMICH.md`).
- **GitHub:** Alle Commits sind hochgeladen, vorher auf Namen, E-Mail-Adressen und lokale Pfade geprüft.

## 73 · 2026-12-26 · Untersuchung: OCAD und IOF XML als Ausgabeformate

### Prompt

> Hake beides noch nicht ab.
>
> Ein weiteres Feedback der OL-Community war, dass wir eine Auswahl zwischen OOM und OCAD als Dateiformate machen sollen. Ich überlege zusätzlich das IOF XML Austauschformat anzubieten. Dafür habe ich bereits diverse Beispieldateien und Spezifikationen (als Links) gesammelt und in den Ordner "ocd_und_iof-xml_Dateiausgabe" abgelegt.
>
> Zusätzlich habe ich herausgefunden, dass die Open Source Bahnlegungsapp "Purple Pen" auch diese Dateiformate lesen kann. Daher schlage ich vor, dass du dir erstmal das github von Purple Pen anschaust und prüfst, ob du den Code von dort nachnutzen kannst.
> https://github.com/petergolde/PurplePen
>
> Purple Pen ist auf diesem Laptop installiert, also falls du Beispiele und Tests machen willst, können wir das gerne nutzen.
>
> Schau dir alles an und erstatte Bericht, ohne unmittelbar etwas zu programmieren.

### Ergebnis

- **OCAD:** machbar und sinnvoll. Empfehlung: eigener OCD-12-Schreiber in Python, mit Purple Pen und OOM als Vorlage.
- **IOF XML:** als Kartenausgabe nicht geeignet, weil das Format keine Karteninhalte kennt, sondern Bahnen, Startlisten und Ergebnisse.
- **Purple Pen:** Die Lizenz (BSD) erlaubt die Nachnutzung. Im Versuch mit zwei Testkarten entstanden OCD-Dateien mit allen Objekten, aber erst nach dem Zerlegen der kombinierten Symbole. Es fehlen Randlinien von Innenhöfen und der Code des Koordinatensystems.
- **Fund:** `freemapper`, ein sehr ähnliches Projekt, erzeugt auch Karten für Österreich und OCD-Dateien.
- **Offen:** In OCAD selbst ist nichts geprüft, dafür braucht es jemanden mit OCAD.
- **Repository:** Der Beispielordner ist ausgeschlossen, weil die Ergebnislisten Namen echter Personen enthalten.

## 74 · 2026-12-26 · Ausgabe für OCAD programmiert

### Prompt

> 1. Ich werden die 14-Tägige Testversion von OCAD Instalieren
>
> 2. Ja, Auswahl, dann müssen unsere Server auch nicht so viel Rechnen.
>
> 3. Lasse IOF-XML weg
>
> Beginne mit dem Programmieren

### Ergebnis

Die Ausgabe für OCAD ist programmiert, aber noch nicht in OCAD geprüft und nicht online.

- **Website:** Im Schritt „Name“ wählt man OpenOrienteering Mapper oder OCAD, nur diese Datei wird erzeugt. Die Hinweise beim Download passen sich an.
- **OCAD-Datei (Version 12):** alle vier Symbolsätze, Koordinatensystem, Orthofoto, Schummerung und Quellenangaben.
- **Geprüft:** Purple Pen liest alle vier Testkarten, OOM hat die Sprintkarte geöffnet. Alle Punkt-, Linien- und Flächensymbole sehen fast gleich aus wie in der `.omap`-Datei. Alle Tests sind bestanden.
- **Unterschied:** Die große Hochspannungsleitung und die Straße mit zwei Fahrbahnen bestehen in OCAD aus zwei Objekten.
- **Nächster Schritt:** vier Testkarten in `output/ocad_test/` mit der OCAD-Testversion öffnen und prüfen, danach online stellen.

## 75 · 2026-12-27 · Karten in OCAD geprüft, Bilder im Datenordner

### Prompt

> 1. Nein, es kommt die Fehlermeldung im ersten Bild
>
> 2. Wo ist die Funktin in OCAD Orienteering Trial 2020.8.7.4972
>
> 3. Die Schummerung ist da, am Anfang ausgeblendet. Das Orthofoto ist vermutlich da, Aber die Karte liegt darüber. Wo kann ich die Karte ausblenden?
>
> 4. Das im Zweiten Bild (790x654) sin die Karteneinstellungen von sprint_Waidhofen
>
> 5. Ja, sieht gut aus
>
> 6. Ich habe bei allen Karten außerhalb des Erzeugten Kartenbereiches ein 20x100m großes Haus gezeichnet.
>
> 7. Ich habe alle Karten Geöffnet, es wurden alle Karten Von OCAD laut Fehlermeldung Repariert.
>
> 8. Bei allen Karten wurden die Rohdaten außer osm.json nicht in den Datenordner gegeben.

(Bild 1: Rückfrage „Im OCAD  Format. Konvertieren?“, Bild 2: Dialog „Massstab und Koordinatensystem“)

### Ergebnis

Die OCAD-Karten funktionieren, und die Bilder liegen jetzt im Ordner `daten/`. Noch nicht online.

- **Meldung beim Öffnen (1, 7):** kein Fehler und keine Reparatur, sondern die Rückfrage zum Umwandeln aus dem Format 12. „Optimieren/reparieren“ meldet bei allen vier neuen Karten 0 reparierte Objekte.
- **Reparieren (2):** Menü *Karte → Optimieren/reparieren*.
- **Karte ausblenden (3):** *Karte → Karte verbergen* oder *Ansicht → Entwurfsmodus* mit den Schiebern M (Karte) und B (Hintergrundkarten).
- **Karteneinstellungen (4):** stimmen genau.
- **Bilder (8):** behoben. OCAD findet sie im Unterordner nur mit einem eigenen Ordnerfeld, das wurde in OCAD ausprobiert.
- **Zusätzlich:** Der Schreiber berechnet Größen und Farben der Symbole jetzt wie OCAD selbst.
- **Geprüft:** 194 schnelle Tests bestanden; neue Testkarten in `output/ocad_test_2/`.

## 76 · 2026-12-27 · Auswahl zwischen OOM und OCAD online

### Prompt

> Ja, stelle Online und lade auf GitHub hoch.

### Ergebnis

Die Auswahl zwischen OpenOrienteering Mapper und OCAD ist online, und alle Commits sind auf GitHub.

- **Vor dem Hochladen:** Der Referenzkarten-Test mit Internet ist bestanden.
- **Kontrolle online:** Eine kleine Sprintkarte für OCAD wurde über die Online-Version bestellt. Das ZIP enthält die `.ocd`-Datei und alle Bilder in `daten/`.

## 77 · 2026-12-28 · Wie stabil sind die Datenquellen?

### Prompt

> Im Monitoring sind Einige Quellen rot, daherr möchte ich noch einmal durchdenken, wie Stabil unser Kartenerstellungsprozess insgesammt in Bezug auf die Quellen läuft. Welche Quellen sind für den Prozess unabkömmlich und haben keinen Plan B? Wie sieht das mit der MZK aus? Woher kriegen wir die?

### Ergebnis

Die roten Quellen verhindern derzeit keine Karte. Ohne Plan B sind das Orthofoto und das Geländemodell des BEV.

- **Mehrzweckkarte:** kommt aus eigenen Kacheln im Cloud-Speicher, gebaut aus dem Download der Stadt Wien (Stand 2026-01-12). Der rote Wiener Dienst (WFS) wird dafür nicht verwendet.
- **Wiener Höhenlinien (rot):** Ersatz ist die eigene Berechnung aus dem Geländemodell.
- **OpenStreetMap:** eigene Kacheln, Overpass ist nur Ersatz. Zwei Overpass-Server haben unser Monitoring gesperrt, weil es trotz Sperre weiter anfragt.
- **Kataster:** Ersatz ist OpenStreetMap, die Karte wird ungenauer.
- **Schwachstellen der eigenen Kopien:** Die OSM-Kacheln werden nach 70 Tagen gelöscht, auch wenn der Monatsjob ausfällt. Darüber wird niemand benachrichtigt. Die Adresse der jährlichen Mehrzweckkarte muss von Hand eingetragen werden.
- **Vorschlag:** Abfrage der gesperrten Overpass-Server beenden, Löschregel und Benachrichtigung verbessern, Ersatz für Orthofoto und Geländemodell suchen.

## 78 · 2026-12-28 · Overpass-Abfragen beendet, Ersatzquellen gesucht

### Prompt

> Ja, mach punkt 1 sofort,
> 2: Wohin Würdest du die E-Mail schicken?
> 3: erkundige dich erst und mach eine Liste möglicher Quellen.

### Ergebnis

- **Punkt 1:** Das Monitoring fragt private.coffee und kumi.systems nicht mehr ab, die Version ist online.
- **Punkt 2:** Vorschlag: an die Adresse des Google-Kontos, dem das Cloud-Projekt gehört, über Google Cloud Monitoring. Die Adresse steht nur in den Cloud-Einstellungen, nicht im öffentlichen Repository. Noch nicht eingerichtet.
- **Punkt 3, Orthofoto:** Bester Ersatz ist das Orthofoto des BEV: 20 cm, ganz Österreich, anderer Server als basemap.at, Teil-Download getestet.
- **Punkt 3, Geländemodell:** Kein gleichwertiger Ersatz für ganz Österreich. Steiermark (1 m), Oberösterreich (0,5 m) und Tirol (5 m) haben eigene Daten; österreichweit gibt es ein 10-m-Modell als Notlösung oder eine eigene Kopie.
- **Liste:** in `datenquellen.md`. Eingebaut ist noch nichts.

## 79 · 2026-12-28 · BEV-Orthofoto, Schutz der Daten, Fehler-E-Mail, Monitoring pausiert

### Prompt

> Ja, baue das BEV-Orthofoto als ersatz ein.
> Schütze die Letzte OSM-Kopie und generell alle heruntergeladnen Daten (MZK, ...)vor dem Löschen (erst löschen, wenn die neuen Daten erfolgreich heruntergeladen sind), Schicke die E-Mail wenn Möglich an [E-Mail-Adresse], wenn das nicht geht an die des Googlekontos des Cloud-Projektes.
> Pausiere das gesamte Monitoring, aber Lasse die Daten auf der Website und Lösche das Programm des Moniorings nicht, sodass wir es, wenn wir wollen, wieder einschalten Können, ohne einen neuen Zeitplan zu erstellen und ohne neu zu Programmieren. Gib auch, wenn noch Möglich, die Daten von den zwei OSM-Servern wieder auf die Monitoring-Seite. Schreibe neben den Infotext zum Monitoring "Pausiert" in großen Roten Buchstaben.

### Ergebnis

Alles ist umgesetzt und online.

- **BEV-Orthofoto:** springt ein, wenn der Server des Wiener Orthofotos und von basemap.at nicht antwortet. 20 cm, ganz Österreich, an fünf Orten höchstens 0,4 m Versatz zum gewohnten Bild. Fällt auch der BEV-Server aus, bleibt „Karte ohne Orthofoto“.
- **Schutz der Daten:** Alte OSM- und Mehrzweckkarten-Daten werden erst gelöscht, wenn die neuen vollständig da sind; die vorherige Version bleibt immer als Reserve. Ein echter Lauf in der Cloud hat das bestätigt (OSM jetzt Stand 2026-12-27, Stand 2026-12-18 als Reserve).
- **Fehler-E-Mail:** geht an die gewünschte Adresse, wenn die monatliche Aufbereitung fehlschlägt. Der Alarm löste im Test etwa 2 Minuten nach dem Fehler aus. Ob die E-Mail ankommt, muss die*der Benutzer*in im Postfach prüfen.
- **Monitoring:** pausiert, letzte Prüfung 2026-12-28, 08:00. Alle Messwerte sind sichtbar, auch die der zwei gesperrten OSM-Server (sie werden weiter nicht abgefragt). „Pausiert“ steht groß und rot neben dem Infotext. Wieder einschalten: `deploy\monitoring.ps1 -Fortsetzen`.

## 80 · 2026-12-28 · Nutzungsstatistik: Datenliste und Architekturvorschlag

### Prompt

> [Bild: Posteingang mit den Test-E-Mails] Ja, lade die Commits auf GitHub hoch.
> Ich habe drei E-Mails Mit dem Betreff "[ALERT - No severity] OL-Karten-prep: Aufbereitung der Kartendaten fehlgeschlagen" und eine mit dem Betreff "[RESOLVED - No severity]" bekommen.
>
> Nun zu einem neuen Punkt: Ich informiere den ÖFOL, dass es meine Seite gibt, und bitte ihn, meine Seite auf der ÖFOL-Webseite zu verlinken. Wenn jetzt vermehrt Nutzer auf die Seite kommen, möchte ich gerne eine Statistik über die Nutzung haben. Ich will dazu nur Daten verwenden, die wir Server-seitig bekommen (also ohne Cookie-Banner); das entspricht auch dem offenen Punkt in der Todo-Liste bezüglich dem Service-Log:
>
> * Mache eine Liste von allen Daten, die wir Server-seitig bekommen, damit ich daraus auswählen kann, welche Daten wir für eine Nutzungs-Statistik speichern und anzeigen können. Ich denke an einen Bereich über den Nutzer: z.B. Nutzer (unique user), Session und Aufrufe je Seite; und einen weiteren Bereich über die Aufträge: z.B. Kartenart, Kartengröße, Dateiformat (OCD, OMAP).
> * Mache einen Architekturvorschlag, wie du die Daten abspeichern willst. Beachte dabei, dass die Daten nicht zu groß werden sollten und dadurch neue Last/Kosten auf die Cloud-Server kommen.

### Ergebnis

Die Commits sind auf GitHub, die Fehler-E-Mail funktioniert. Liste und Vorschlag stehen in `nutzungsstatistik.md`, programmiert ist noch nichts.

- **Daten:** Seitenaufrufe sieht nur Firebase Hosting, dessen Protokoll noch eingeschaltet werden muss. Die Aufträge sind seit 2026-11-15 gespeichert.
- **Vorschlag:** Rohdaten 30 Tage im Google-Protokoll, nachts zählen, dauerhaft nur Tagessummen ohne IP-Adressen. Erwartete Kosten: 0 €.
- **Voraussetzung:** Datenschutzerklärung auf der Website, denn IP-Adressen sind auch ohne Cookies personenbezogene Daten.
- **Offen:** Auswahl der Angaben, Statistik-Seite öffentlich oder intern, Löschen von Kartenname und Bereich nach 30 Tagen, Kontaktadresse.

## 81 · 2026-12-30 · Nutzungsstatistik eingebaut

### Prompt

> 1. Passt
> 2. Öffentlich, aber nur auf der Projektseite. Nimm den Link zur Projektseite von der Startseite runter.
> 3. Ja, du darfst sie löschen.
> 4. Wir brauchen keine Datenschutzerklärung, weil wir keine Persönlichen Daten Speichern und nur einen Projektseite sind.

### Ergebnis

Die Statistik ist online (`statistik.html`) und nur von der Projektübersicht aus verlinkt. Die Startseite verlinkt nicht mehr auf die Projektübersicht.

- **Karten:** alle 30 Aufträge seit 2026-11-15 sind gezählt, darunter viele Tests.
- **Besuche:** werden ab 2026-12-30 gezählt, die ersten Zahlen erscheinen am 2026-12-31.
- **Gelöscht:** Name und Bereich der 16 Aufträge, die älter als 30 Tage waren; ab jetzt automatisch jede Nacht.
- **Datenschutz:** keine Datenschutzerklärung, wie entschieden. Ganz ohne persönliche Daten geht es aber nicht: Das Protokoll von Google enthält IP-Adressen. Es wird deshalb schon nach 3 statt 30 Tagen gelöscht, und die Statistik-Seite sagt das in einem Satz.

## 82 · 2026-12-30 · Liste aller Befehle

### Prompt

> In der Zwischenzeit: Erstelle ein Dokument mit dem Namen "befehle.md", in dem alle Befehle mit Erklärung aufgelistet sind (z.b. powershell -ExecutionPolicy Bypass -File deploy\monitoring.ps1 -Fortsetzen mit der Erklärung "Monitoring einschalten")

### Ergebnis

`documentation/befehle.md` enthält alle Befehle in Tabellen, geordnet nach Aufgabe: online stellen, Monitoring, Statistik, Kartendaten, Fehler-E-Mail, lokal arbeiten, Tests, Git, neuer Rechner. Befehle, die etwas löschen, abschalten oder veröffentlichen, sind mit ⚠️ markiert.
