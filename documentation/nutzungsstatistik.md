# Nutzungsstatistik

**Umgesetzt am 2026-12-30** nach der Auswahl der*des Benutzer*in (alle Angaben mit „ja“ aus den Listen unten). Seite:
<https://ol-karten-prep.web.app/statistik.html>, öffentlich, aber nur von der Projektübersicht aus verlinkt. Die Projektübersicht
selbst ist seither nicht mehr von der Startseite aus verlinkt.

Grundsatz: nur Daten, die der Server ohnehin bekommt; keine Cookies, kein Zählskript im Browser.

## Was wo gespeichert wird

| Daten | Ort | Wie lange |
|---|---|---|
| Zugriffsprotokoll mit IP-Adresse und Browserkennung (nur Seitenaufrufe, Aufträge, Fehler) | Cloud Logging, eigener Speicher `nutzung` | 3 Tage, dann löscht Google es |
| Tagessummen | Firestore `statistik`, ein Dokument pro Tag | dauerhaft |
| Zählkarte für „Nutzer*innen der letzten 30 Tage“ (2 KB je Tag, ohne IP-Adressen) | im Tagesdokument | 30 Tage |
| Name und Bereich der Aufträge | Firestore `auftraege` | 30 Tage, danach bleiben nur die übrigen Einstellungen |

- **Abweichung vom Vorschlag unten:** 3 statt 30 Tage Protokoll. Dafür gibt es die Zählkarte: Jede*r Nutzer*in setzt über einen
  Schlüssel eines von 16 384 Feldern. Viele verschiedene Personen teilen sich ein Feld, es verrät also niemanden, aber die Anzahl
  der belegten Felder über 30 Tage ergibt eine gute Schätzung (im Test unter 3 % Abweichung bis 7500 Nutzer*innen).
- **Datenschutzerklärung:** Entscheidung der*des Benutzer*in 2026-12-30: keine. Zu beachten: Drei Tage lang werden mit den
  IP-Adressen doch personenbezogene Daten gespeichert; die Statistik-Seite sagt das in einem Satz.

## Technik

- `api/statistik.py`: Job `olprep-statistik`, jede Nacht um 02:30 (Zeitplan `olprep-statistik-taeglich`). Zählt fehlende Tage nach,
  Besuche höchstens zwei Tage zurück. Erst wenn die Summen gespeichert sind, werden Name und Bereich alter Aufträge gelöscht.
  Die letzten drei Tage der Aufträge werden neu gezählt, weil Karten auch später heruntergeladen werden.
- `GET /api/v1/statistik`: Summen für die Seite, höchstens stündlich neu gelesen.
- `deploy/statistik.ps1` richtet alles ein, `-Aus` schaltet Protokoll und Zählung ab (die Summen bleiben).
- Schlägt der Job fehl, kommt die Fehler-E-Mail (`deploy/fehlermail.ps1`).
- Bundesland: Grenzen der NUTS-2-Regionen von Statistik Austria (CC BY 4.0), auf 100 m vereinfacht, `api/bundeslaender.json.gz`.
- „Heruntergeladen“ und „bestellt über“ werden seit 2026-12-30 vermerkt, für ältere Aufträge fehlen sie.

---

# Ursprünglicher Vorschlag (2026-12-28)

## Woher die Daten kommen

| Quelle | Was sie sieht | Stand |
|---|---|---|
| **Firebase Hosting** (liefert die Seiten aus) | jeden Abruf einer Seite, eines Bildes und der API, mit IP-Adresse, Browser, Herkunftsseite, Land und Stadt | Protokoll **noch nicht eingeschaltet** (ein Klick in der Firebase-Konsole, „Cloud Logging“ verknüpfen); gilt erst ab dem Einschalten |
| **Cloud Run** (API) | nur API-Aufrufe, keine Seitenaufrufe | Protokoll läuft (30 Tage). Seine IP-Adresse ist die eines Zwischenservers, **nicht** die der Besucher*innen (geprüft: 5 eigene Aufrufe, 5 fremde Adressen) |
| **Firestore** `auftraege` | jeden Kartenauftrag mit allen Einstellungen | 30 Aufträge seit 2026-11-15, werden derzeit nie gelöscht (viele davon Tests) |

## Liste der Daten

Empfehlung: **ja** = in die Statistik, **nein** = nicht auswerten, **intern** = nur zum Zählen, wird nicht dauerhaft gespeichert.

### A. Besucher*innen und Seiten

| Nr. | Angabe | Empfehlung | Anmerkung |
|---|---|---|---|
| A1 | Aufrufe je Seite (Startseite, Projektübersicht, Verfügbarkeit) | ja | Die Schritte innerhalb der Startseite sieht der Server nicht |
| A2 | Nutzer*innen (unique user) pro Tag und in den letzten 30 Tagen | ja | geschätzt aus IP-Adresse + Browser, siehe „Genauigkeit“ |
| A3 | Sessions | ja | gleiche*r Nutzer*in, Pause unter 30 Minuten |
| A4 | Herkunftsseite (Referer), nur die Domain | ja | zeigt, wie viele über die ÖFOL-Seite kommen; fehlt manchmal |
| A5 | Uhrzeit und Wochentag | ja | Stoßzeiten |
| A6 | Geräteart (Computer, Handy), Browser, Betriebssystem | ja, grob | aus der Browserkennung |
| A7 | Land | ja | aus der IP-Adresse geschätzt |
| A8 | Stadt | nein | ungenau, bei wenigen Besucher*innen zu persönlich |
| A9 | IP-Adresse | intern | personenbezogen |
| A10 | vollständige Browserkennung (User-Agent) | intern | auch, um Suchmaschinen und Bots auszusortieren |
| A11 | Fehler (Statuscode, z. B. „nicht gefunden“) | ja | Anzahl |
| A12 | Datenmenge | ja | wichtig für die Kosten |
| A13 | Antwortzeit | nein | nur bei Problemen interessant |
| A14 | bevorzugte Sprache | nein | steht nicht im Hosting-Protokoll |

### B. Aufträge

| Nr. | Angabe | Empfehlung | Anmerkung |
|---|---|---|---|
| B1 | Anzahl, fertig oder fehlgeschlagen, Fehlerart | ja | |
| B2 | Kartenart (Sprint, Wald, Ski, Mountainbike) | ja | |
| B3 | Maßstab | ja | |
| B4 | Kartengröße (km² und Papiergröße: bis A5, A4, A3) | ja | aus dem Bereich berechnet |
| B5 | Dateiformat (OMAP, OCD) | ja | seit 2026-12-27 |
| B6 | Äquidistanz und Zählkurven | ja | |
| B7 | weggelassene Datenquellen (OSM, Orthofoto, Gelände, Kataster) | ja | |
| B8 | Dauer vom Auftrag bis zur fertigen Karte | ja | Mittelwert |
| B9 | heruntergeladen oder nicht | ja | aus dem Aufruf des Downloads |
| B10 | Ort, vergröbert auf das Bundesland | ja | Bundesland wird aus der Kartenmitte bestimmt |
| B11 | genauer Kartenbereich (Koordinaten) | nein | verrät geplante Karten bzw. Wettkampfgebiete |
| B12 | Kartenname | nein | kann Personen-, Vereins- oder Wettkampfnamen enthalten |
| B13 | abgelehnte Aufträge (zu viele gleichzeitig, Server ausgefallen, Eingabe ungültig) | ja | zeigt, ob drei gleichzeitige Aufträge reichen; Grund nur zum Teil aus dem Statuscode ablesbar |
| B14 | Auftrag über die Website oder direkt über die API | ja, ungefähr | aus Herkunftsseite und Browserkennung |
| B15 | Nutzer*in zu Auftrag (z. B. Aufträge je Nutzer*in) | nur Anzahl | nur über IP-Adresse möglich; keine dauerhafte Verknüpfung |

## Architekturvorschlag

**Rohdaten kurz behalten, einmal pro Nacht zählen, nur Summen dauerhaft speichern.**

```
Firebase Hosting ──► Cloud Logging (Rohdaten, 30 Tage, dann automatisch gelöscht) ─┐
                                                                                  ├─► Job „Statistik“ (nachts, ~1 min)
Firestore „auftraege“ (Einstellungen der Aufträge) ───────────────────────────────┘             │
                                                                                               ▼
                                 Statistik-Seite ◄── API (zwischengespeichert) ◄── Firestore „statistik“
                                                                                   1 Dokument pro Tag, nur Summen
```

1. **Sammeln:** Hosting-Protokoll einschalten, mit einem Filter: Bilder, Schriften, Skripte und die Fortschrittsabfragen
   (alle paar Sekunden) werden gar nicht gespeichert. Beim Seitenaufruf entsteht keine zusätzliche Arbeit für unseren Server.
2. **Zählen:** Ein Cloud Run Job liest nachts die Einträge des Vortags, sortiert Bots und unsere eigenen Programme aus, bildet
   aus IP-Adresse + Browserkennung vorübergehend im Arbeitsspeicher eine Kennung und zählt Nutzer*innen, Sessions und Aufrufe.
3. **Speichern:** ein Dokument pro Tag mit Summen (wenige kB). IP-Adressen und Kennungen kommen nicht hinein. „Letzte 30 Tage“
   wird jede Nacht aus den Rohdaten gezählt, weil sich Tageswerte bei Nutzer*innen nicht addieren lassen.
4. **Anzeigen:** Seite wie die Verfügbarkeits-Seite, höchstens alle paar Stunden neu gerechnet.
5. **Aufträge:** Kartenname und genauer Bereich werden nach 30 Tagen gelöscht, die Summen bleiben. Die Auftragsstatistik kann
   rückwirkend mit 2026-11-15 beginnen, die Besuchsstatistik erst mit dem Einschalten.

### Größe und Kosten

Annahme: 1000 Besuche am Tag (vermutlich weit mehr als zu erwarten), etwa 1 kB je Protokolleintrag.

| Teil | Menge | Kostenlos bis |
|---|---|---|
| Cloud Logging | ohne Filter etwa 0,9 GB im Monat (30 Einträge je Besuch), mit Filter unter 0,2 GB | 50 GiB im Monat, 30 Tage Aufbewahrung |
| Firestore schreiben | 1 Dokument pro Tag | 20 000 pro Tag |
| Firestore lesen | 365 Dokumente je Neuberechnung einer Jahresansicht | 50 000 pro Tag |
| Firestore Speicher | etwa 1–2 MB pro Jahr | 1 GiB |
| Zeitplan | der dritte (neben Monitoring und Aufbereitung) | 3 je Rechnungskonto |

Erwartet: 0 €. Teurer als die Statistik wären bei vielen Besucher*innen die Karten selbst (Rechenzeit, Downloads).

### Verworfen

- **Jeden Aufruf in Firestore schreiben:** Last und Kosten bei jedem Aufruf, personenbezogene Daten in der Datenbank, und die API
  sieht die Seitenaufrufe gar nicht.
- **BigQuery:** für große Datenmengen, hier ein zusätzliches System ohne Nutzen. Später nachrüstbar.
- **Google Analytics:** braucht Cookies und ein Banner.

### Genauigkeit

Ohne Cookies sind Nutzer*innen und Sessions Schätzwerte. Mehrere Personen im selben WLAN mit gleichem Browser zählen als eine
(Schule, Verein); wer zwischen WLAN und Mobilfunk wechselt, zählt doppelt. Aufrufe und Aufträge sind genau, bis auf nicht erkannte
Bots und selten verlorene Protokolleinträge.
