/* OL-Karten-prep website: step-by-step selection, then a job via the API (/api/v1).
   Views are switched by the URL hash (#start, #kartenart … #uebersicht, #auftrag-<id>, #abschluss),
   so the browser's back button works and the waiting page has its own address.
   No build step, no framework. */
"use strict";

const API = "/api/v1";
const SCHRITTE = ["kartenart", "massstab", "bereich", "hoehenlinien", "details", "uebersicht"];
const A3_MM = [420, 297];                 // long side, short side
const NUTZBAR = 0.95;                     // largest area = 95 % of A3: room for legend and projection effects
const MIN_SEITE_M = 100;                  // smaller frames are taken as a click, not as an area
const GEBIET = [9.4, 46.3, 17.2, 49.1];   // Austria (W, S, E, N), as checked by the API
const NAME_MUSTER = /^[\p{L}\p{N}_-]{1,60}$/u;   // like the API: letters, digits, _ and -
const NUMMER_MUSTER = /^[0-9a-f]{12}$/;   // job numbers of the API
const M_PRO_GRAD = 111320;

// Fallback if the API cannot be reached for the list (same content as GET /symbolsaetze)
let SYMBOLSAETZE = [
  { name: "ISSprOM 2019", art: "Sprint", massstaebe: [4000] },
  { name: "ISOM 2017-2", art: "Wald", massstaebe: [10000, 15000] },
  { name: "ISMTBOM", art: "Mountainbike", massstaebe: [5000, 7500, 10000, 15000, 20000] },
  { name: "ISSkiOM 2019", art: "Ski", massstaebe: [5000, 7500, 10000, 12500, 15000] },
];
const BESCHREIBUNG = {
  "ISSprOM 2019": "Sprint-OL in Stadt, Park und Schulgelände",
  "ISOM 2017-2": "Klassischer Orientierungslauf im Wald",
  "ISMTBOM": "Mountainbike-Orientierung auf Wegen",
  "ISSkiOM 2019": "Ski-Orientierung auf Loipen",
};
// map file formats, as checked by the API
const FORMATE = {
  omap: { programm: "OpenOrienteering Mapper", zeilen: ["Datei .omap", "Kostenloses Programm"],
          url: "https://www.openorienteering.org/apps/mapper/" },
  ocd: { programm: "OCAD", zeilen: ["Datei .ocd", "Kostenpflichtiges Programm, ab Version 12"],
         url: "https://www.ocad.com/" },
};
const OHNE_OSM = new Set(["ISMTBOM"]);     // no OSM cross-reference table in OOM

const zustand = {
  symbolsatz: null, massstab: null,
  bereich: null,                            // [west, south, east, north] in degrees
  werkzeug: "verschieben", hintergrund: "karte", zentrum: null, zoom: null,
  aequidistanz: null, zaehlfaktor: 5, name: "", osm: true, dateiformat: "omap",
  orthofoto: true, gelaende: true, kataster: true,   // set to false only when their server is down
};

// data sources that can be left out when their server is down (API fields of the same name)
const QUELLEN_NAMEN = { orthofoto: "Orthofoto", gelaende: "Geländemodell (BEV)", kataster: "Kataster (BEV)", osm: "OpenStreetMap" };
const aufzaehlung = (namen) => namen.length < 2 ? namen.join("") : namen.slice(0, -1).join(", ") + " und " + namen.at(-1);

const $ = (sel) => document.querySelector(sel);
const zahl = (n, stellen = 0) => n.toLocaleString("de-AT", { minimumFractionDigits: stellen, maximumFractionDigits: stellen });
const meter = (m) => (Number.isInteger(m) ? zahl(m) : zahl(m, 1)) + " m";
const km = (m) => zahl(m / 1000, 2) + " km";

/* ---------------- navigation ---------------- */

function gehe(ziel) { location.hash = ziel; }
function aktuellerSchritt() { return (location.hash || "").slice(1); }

function ersterOffenerSchritt() {
  if (!zustand.symbolsatz) return "kartenart";
  if (!zustand.massstab) return "massstab";
  if (!bereichGueltig()) return "bereich";
  if (!NAME_MUSTER.test(zustand.name)) return "details";
  return null;
}

function zeige() {
  // "/" shows the start page with "#start" in the address (a server redirect to "/#start" would
  // loop: the part after "#" never reaches the server)
  if (!location.hash) history.replaceState(null, "", "#start");
  const ziel = aktuellerSchritt() || "start";
  document.querySelectorAll(".ansicht").forEach((v) => (v.hidden = true));
  stoppeAbfrage();

  if (SCHRITTE.includes(ziel)) {
    const offen = ersterOffenerSchritt();       // a later step needs the earlier choices
    if (offen && SCHRITTE.indexOf(ziel) > SCHRITTE.indexOf(offen)) return gehe(offen);
    $('[data-ansicht="schritte"]').hidden = false;
    zeigeSchritt(ziel);
  } else if (ziel.startsWith("auftrag-")) {
    $('[data-ansicht="download"]').hidden = false;
    starteWarteseite(ziel.slice("auftrag-".length));
  } else if (ziel === "abschluss" || ziel === "datenquellen") {
    $(`[data-ansicht="${ziel}"]`).hidden = false;
  } else {
    $('[data-ansicht="start"]').hidden = false;
    zeigeStart();
  }
  window.scrollTo(0, 0);
}

function zeigeSchritt(schritt) {
  const i = SCHRITTE.indexOf(schritt);
  document.querySelectorAll("[data-schritt-inhalt]").forEach((el) => (el.hidden = el.dataset.schrittInhalt !== schritt));
  document.querySelectorAll(".fortschritt li").forEach((li, j) => {
    li.classList.toggle("aktiv", j === i);
    li.classList.toggle("erledigt", j < i);
    if (j === i) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current");
  });
  setzeTexte();
  ({ kartenart: baueKartenarten, massstab: baueMassstaebe, bereich: zeigeKarte,
     hoehenlinien: baueHoehenlinien, details: baueDetails, uebersicht: baueUebersicht })[schritt]();
  $("#weiter").textContent = schritt === "uebersicht" ? "Karte erstellen" : "Weiter";
  $("#anlegen-fehler").hidden = true;
  pruefeWeiter();
}

function setzeTexte() {
  const text = { symbolsatz: zustand.symbolsatz || "", massstab: zustand.massstab ? "1:" + zahl(zustand.massstab) : "" };
  if (zustand.massstab) { const [l, s] = maxMeter(); text.a3 = `höchstens ${km(l)} × ${km(s)}`; }
  document.querySelectorAll("[data-text]").forEach((el) => (el.textContent = text[el.dataset.text] ?? ""));
}

function pruefeWeiter() {
  const s = aktuellerSchritt();
  const ok = { kartenart: !!zustand.symbolsatz, massstab: !!zustand.massstab, bereich: bereichGueltig(),
               hoehenlinien: true, details: NAME_MUSTER.test(zustand.name), uebersicht: true }[s];
  $("#weiter").disabled = !ok;
}

$("#weiter").addEventListener("click", () => {
  const s = aktuellerSchritt();
  if (s === "uebersicht") return erstelleAuftrag();
  gehe(SCHRITTE[SCHRITTE.indexOf(s) + 1]);
});
$("#zurueck").addEventListener("click", () => {
  const i = SCHRITTE.indexOf(aktuellerSchritt());
  gehe(i > 0 ? SCHRITTE[i - 1] : "start");
});
document.querySelectorAll("[data-gehe]").forEach((b) => b.addEventListener("click", () => {
  const ziel = b.dataset.gehe;
  if (ziel === "start" || (ziel === "kartenart" && b.closest('[data-ansicht="download"]'))) zuruecksetzen();
  gehe(ziel);
}));

/* ---------------- start page: fetch an existing job ---------------- */

function zeigeStart() {
  const letzter = gespeicherterAuftrag();
  $("#letzter-auftrag").hidden = !letzter;
  if (letzter) {
    const link = $("#letzter-auftrag-link");
    link.href = "#auftrag-" + letzter.id;
    link.textContent = `${letzter.name} (Nummer ${letzter.id})`;
  }
  $("#abholen-fehler").hidden = true;
}

$("#abholen-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const nummer = $("#abholen-nummer").value.trim().toLowerCase().replace(/^#?auftrag-/, "");
  if (!NUMMER_MUSTER.test(nummer)) {
    $("#abholen-fehler").textContent = "Eine Auftragsnummer hat 12 Zeichen, nur Ziffern 0–9 und Buchstaben a–f.";
    $("#abholen-fehler").hidden = false;
    return;
  }
  gehe("auftrag-" + nummer);
});

/* ---------------- tiles and switches (radio groups) ---------------- */

function kachel(titel, zeilen, gewaehlt, beiWahl) {
  const b = document.createElement("button");
  b.type = "button"; b.className = "kachel"; b.setAttribute("role", "radio");
  b.setAttribute("aria-checked", String(gewaehlt));
  const t = document.createElement("span"); t.className = "kachel-titel"; t.textContent = titel; b.append(t);
  zeilen.forEach((z) => { const s = document.createElement("span"); s.className = "kachel-zeile"; s.textContent = z; b.append(s); });
  b.addEventListener("click", beiWahl);
  return b;
}

function umschalter(container, optionen, aktuell, beiWahl) {
  container.replaceChildren(...optionen.map(([wert, text]) => {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = text; b.setAttribute("role", "radio");
    b.setAttribute("aria-checked", String(wert === aktuell));
    b.addEventListener("click", () => beiWahl(wert));
    return b;
  }));
}

/* ---------------- step 1: kind of map ---------------- */

function baueKartenarten() {
  $("#kartenarten").replaceChildren(...SYMBOLSAETZE.map((s) => kachel(
    s.art, [s.name, BESCHREIBUNG[s.name] || "", "Maßstab " + s.massstaebe.map((m) => "1:" + zahl(m)).join(", ")],
    zustand.symbolsatz === s.name,
    () => {
      if (zustand.symbolsatz !== s.name) {
        zustand.symbolsatz = s.name;
        if (!s.massstaebe.includes(zustand.massstab)) zustand.massstab = s.massstaebe.length === 1 ? s.massstaebe[0] : null;
        zustand.aequidistanz = null;                      // defaults depend on the kind of map
        zustand.osm = !OHNE_OSM.has(s.name);
      }
      baueKartenarten(); pruefeWeiter();
    })));
}

/* ---------------- step 2: scale ---------------- */

function a3Text(massstab) {
  const [l, s] = A3_MM.map((mm) => (mm * massstab) / 1000);
  return `A3: ${km(l)} × ${km(s)}`;
}

function baueMassstaebe() {
  const s = SYMBOLSAETZE.find((x) => x.name === zustand.symbolsatz);
  $("#massstaebe").replaceChildren(...s.massstaebe.map((m) => kachel(
    "1:" + zahl(m), [a3Text(m)], zustand.massstab === m,
    () => { zustand.massstab = m; baueMassstaebe(); pruefeWeiter(); })));
}

/* ---------------- step 3: mark the area with the mouse ---------------- */

let karte = null, rahmen = null, ebenen = null, ziehen = null;

function maxMeter() {                      // [long side, short side] of the largest frame in metres
  const f = (zustand.massstab / 1000) * NUTZBAR;
  return [A3_MM[0] * f, A3_MM[1] * f];
}

function groesseMeter(b) {                 // [width, height] of a bbox in metres
  const breite = (b[1] + b[3]) / 2;
  return [(b[2] - b[0]) * M_PRO_GRAD * Math.cos((breite * Math.PI) / 180), (b[3] - b[1]) * M_PRO_GRAD];
}

function passtAufA3(b) {
  const [w, h] = groesseMeter(b), [l, s] = maxMeter(), toleranz = 1.001;
  return Math.max(w, h) <= l * toleranz && Math.min(w, h) <= s * toleranz;
}

function inOesterreich(b) {
  return b[0] >= GEBIET[0] && b[1] >= GEBIET[1] && b[2] <= GEBIET[2] && b[3] <= GEBIET[3];
}

function bereichGueltig() {
  const b = zustand.bereich;
  return !!b && !!zustand.massstab && inOesterreich(b) && passtAufA3(b);
}

function zeigeKarte() {
  umschalter($("#werkzeuge"), [["verschieben", "Karte verschieben"], ["markieren", "Bereich markieren"]],
    zustand.werkzeug, (wert) => { zustand.werkzeug = wert; zeigeKarte(); });
  umschalter($("#hintergruende"), [["karte", "Karte"], ["luftbild", "Luftbild"]], zustand.hintergrund,
    (wert) => { zustand.hintergrund = wert; zeigeKarte(); });

  if (!karte) {
    const quelle = 'Datenquelle: <a href="https://basemap.at">basemap.at</a>';
    ebenen = {
      karte: L.tileLayer("https://mapsneu.wien.gv.at/basemap/geolandbasemap/normal/google3857/{z}/{y}/{x}.png",
        { maxZoom: 19, attribution: quelle }),
      luftbild: L.tileLayer("https://mapsneu.wien.gv.at/basemap/bmaporthofoto30cm/normal/google3857/{z}/{y}/{x}.jpeg",
        { maxZoom: 20, maxNativeZoom: 19, attribution: quelle }),
    };
    karte = L.map("karte", { minZoom: 7, maxBounds: [[45.8, 8.6], [49.6, 18.0]], zoomSnap: 0.5, boxZoom: false });
    karte.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');
    rahmen = L.rectangle([[0, 0], [0, 0]], { color: "#e30613", weight: 3, fillOpacity: 0.1, interactive: false });
    karte.on("moveend", () => { zustand.zentrum = karte.getCenter(); zustand.zoom = karte.getZoom(); });
    richteMarkierenEin(karte.getContainer());
    karte.setView([48.2082, 16.3738], 13);              // start in Vienna, a typical first area
  }
  Object.entries(ebenen).forEach(([n, e]) => (n === zustand.hintergrund ? e.addTo(karte) : e.remove()));
  const markieren = zustand.werkzeug === "markieren";
  karte.getContainer().classList.toggle("markieren", markieren);
  markieren ? karte.dragging.disable() : karte.dragging.enable();
  karte.invalidateSize();
  if (zustand.zoom !== null) karte.setView(zustand.zentrum, zustand.zoom, { animate: false });
  else if (zustand.bereich) karte.fitBounds(grenzen(zustand.bereich).pad(0.4));
  zeichneBereich(zustand.bereich, false);
}

function grenzen(b) { return L.latLngBounds([b[1], b[0]], [b[3], b[2]]); }

function zeichneBereich(b, amLimit) {
  if (!b) { rahmen.remove(); zeigeBereichInfo(null, false); return; }
  rahmen.setBounds(grenzen(b)).addTo(karte);
  zeigeBereichInfo(b, amLimit);
}

function zeigeBereichInfo(b, amLimit) {
  const info = $("#bereich-info");
  info.classList.remove("warnung");
  if (!b) {
    info.textContent = "Noch kein Bereich markiert.";
  } else if (!inOesterreich(b)) {
    info.textContent = "Der Bereich muss ganz in Österreich liegen. Nur dafür gibt es die Daten.";
    info.classList.add("warnung");
  } else if (!passtAufA3(b)) {
    info.textContent = `Der markierte Bereich ist für 1:${zahl(zustand.massstab)} zu groß. Bitte neu markieren.`;
    info.classList.add("warnung");
  } else {
    const [w, h] = groesseMeter(b);
    info.textContent = `Bereich: ${km(w)} × ${km(h)} in der Natur` + (amLimit ? " – größter möglicher Bereich (A3)." : ".");
  }
  pruefeWeiter();
}

function richteMarkierenEin(container) {
  // "Snipping tool": press, drag, release. The frame grows from the start corner and stops at A3.
  const punkt = (e) => karte.mouseEventToLatLng(e);
  container.addEventListener("pointerdown", (e) => {
    if (zustand.werkzeug !== "markieren" || e.button !== 0 || e.target.closest(".leaflet-control")) return;
    e.preventDefault(); e.stopPropagation();
    container.setPointerCapture(e.pointerId);
    ziehen = { start: punkt(e), bereich: null, amLimit: false };
  });
  container.addEventListener("pointermove", (e) => {
    if (!ziehen) return;
    const { bereich, amLimit } = begrenzterRahmen(ziehen.start, punkt(e));
    Object.assign(ziehen, { bereich, amLimit });
    zeichneBereich(bereich, amLimit);
  });
  const ende = () => {
    if (!ziehen) return;
    const z = ziehen; ziehen = null;
    const [w, h] = z.bereich ? groesseMeter(z.bereich) : [0, 0];
    if (Math.min(w, h) < MIN_SEITE_M) { zeichneBereich(zustand.bereich, false); return; }   // just a click
    zustand.bereich = z.bereich.map((v) => Math.round(v * 1e5) / 1e5);
    zeichneBereich(zustand.bereich, z.amLimit);
  };
  container.addEventListener("pointerup", ende);
  container.addEventListener("pointercancel", ende);
}

function begrenzterRahmen(a, b) {
  const kos = Math.cos((a.lat * Math.PI) / 180);
  let dx = (b.lng - a.lng) * M_PRO_GRAD * kos, dy = (b.lat - a.lat) * M_PRO_GRAD;   // metres
  const [lang, kurz] = maxMeter();
  const [maxX, maxY] = Math.abs(dx) >= Math.abs(dy) ? [lang, kurz] : [kurz, lang];  // landscape or portrait
  const amLimit = Math.abs(dx) > maxX || Math.abs(dy) > maxY;
  dx = Math.sign(dx) * Math.min(Math.abs(dx), maxX);
  dy = Math.sign(dy) * Math.min(Math.abs(dy), maxY);
  const lng2 = a.lng + dx / (M_PRO_GRAD * kos), lat2 = a.lat + dy / M_PRO_GRAD;
  return { bereich: [Math.min(a.lng, lng2), Math.min(a.lat, lat2), Math.max(a.lng, lng2), Math.max(a.lat, lat2)], amLimit };
}

/* ---------------- step 4: contours ---------------- */

function baueHoehenlinien() {
  const sprint = zustand.symbolsatz.startsWith("ISSprOM");
  const optionen = sprint ? [2, 2.5, 5] : [2.5, 5, 10];
  if (zustand.aequidistanz === null) zustand.aequidistanz = sprint ? 2.5 : 5;
  $("#aequidistanz").replaceChildren(...optionen.map((m) => new Option(meter(m), m, false, m === zustand.aequidistanz)));
  $("#zaehlkurve").replaceChildren(...[4, 5, 10].map((f) =>
    new Option(`jede ${f}. Linie (alle ${meter(f * zustand.aequidistanz)})`, f, false, f === zustand.zaehlfaktor)));
  $("#hoehenlinien-info").textContent =
    "In Wien verwendet das Programm die fertigen Höhenlinien der Stadt, wenn Äquidistanz und Zählkurve ganze Meter sind. " +
    "Sonst berechnet es die Linien aus dem Geländemodell des Bundesamts für Eich- und Vermessungswesen.";
}
$("#aequidistanz").addEventListener("change", (e) => { zustand.aequidistanz = Number(e.target.value); baueHoehenlinien(); });
$("#zaehlkurve").addEventListener("change", (e) => { zustand.zaehlfaktor = Number(e.target.value); });

/* ---------------- step 5: name, file format, OSM ---------------- */

function baueFormate() {
  $("#formate").replaceChildren(...Object.entries(FORMATE).map(([format, f]) => kachel(
    f.programm, f.zeilen, zustand.dateiformat === format,
    () => { zustand.dateiformat = format; baueFormate(); })));
}

function baueDetails() {
  baueFormate();
  $("#name").value = zustand.name;
  const ohne = OHNE_OSM.has(zustand.symbolsatz);
  $("#osm").checked = zustand.osm && !ohne;
  $("#osm").disabled = ohne;
  $("#osm-hinweis").hidden = !ohne;
  pruefeName();
}
function pruefeName() {
  $("#name").setAttribute("aria-invalid", String(zustand.name !== "" && !NAME_MUSTER.test(zustand.name)));
  pruefeWeiter();
}
$("#name").addEventListener("input", (e) => { zustand.name = e.target.value.trim(); pruefeName(); });
$("#name").addEventListener("keydown", (e) => { if (e.key === "Enter" && !$("#weiter").disabled) $("#weiter").click(); });
$("#osm").addEventListener("change", (e) => { zustand.osm = e.target.checked; });

/* ---------------- step 6: summary, create the job ---------------- */

function auftragsDaten() {
  return {
    name: zustand.name, bbox: zustand.bereich, massstab: zustand.massstab, symbolsatz: zustand.symbolsatz,
    aequidistanz: zustand.aequidistanz, zaehlkurve: zustand.aequidistanz * zustand.zaehlfaktor,
    osm: zustand.osm && !OHNE_OSM.has(zustand.symbolsatz),
    orthofoto: zustand.orthofoto, gelaende: zustand.gelaende, kataster: zustand.kataster,
    dateiformat: zustand.dateiformat,
  };
}

function baueUebersicht() {
  const d = auftragsDaten();
  const art = SYMBOLSAETZE.find((s) => s.name === d.symbolsatz).art;
  const [w, h] = groesseMeter(d.bbox);
  const zeilen = [
    ["Kartenart", `${art} (${d.symbolsatz})`],
    ["Maßstab", "1:" + zahl(d.massstab)],
    ["Bereich", `${km(w)} × ${km(h)}`],
    ["Höhenlinien", `${meter(d.aequidistanz)}, Zählkurve alle ${meter(d.zaehlkurve)}`],
    ["OpenStreetMap", d.osm ? "ja" : "nein"],
    ...(d.orthofoto ? [] : [["Orthofoto", "nein (Server nicht erreichbar)"]]),
    ...(d.gelaende ? [] : [["Geländemodell", "nein (keine Schummerung; Höhenlinien nur in Wien bei ganzen Metern)"]]),
    ...(d.kataster ? [] : [["Kataster", "nein (Server nicht erreichbar)"]]),
    ["Kartenprogramm", `${FORMATE[d.dateiformat].programm} (.${d.dateiformat})`],
    ["Name", d.name],
  ];
  $("#uebersicht").replaceChildren(...zeilen.flatMap(([k, v]) => {
    const dt = document.createElement("dt"), dd = document.createElement("dd");
    dt.textContent = k; dd.textContent = v; return [dt, dd];
  }));
}

async function bestelle(daten) {          // POST a job; returns its id or throws a readable Error
  let r;
  try {
    r = await fetch(`${API}/auftraege`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(daten),
    });
  } catch {
    throw new Error("Keine Verbindung zum Server. Bitte später noch einmal versuchen.");
  }
  const antwort = await r.json().catch(() => ({}));
  if (!r.ok) {
    const fehler = new Error(antwort.fehler || `Der Server hat mit ${r.status} geantwortet.`);
    // checked before the start: these servers are down, the map can be built without them
    if (antwort.fehlercode === "quellen_nicht_erreichbar") fehler.ohne = Object.keys(antwort.nicht_erreichbar || {});
    throw fehler;
  }
  speicherAuftrag({ id: antwort.id, name: antwort.name });
  return antwort.id;
}

async function erstelleAuftrag() {
  const knopf = $("#weiter"), fehler = $("#anlegen-fehler");
  knopf.disabled = true; fehler.hidden = true; $("#anlegen-ohne-reihe").hidden = true;
  try {
    gehe("auftrag-" + await bestelle(auftragsDaten()));
  } catch (e) {
    fehler.textContent = e.message; fehler.hidden = false;
    knopf.disabled = false;
    if (e.ohne?.length) {
      anlegenOhne = e.ohne;
      $("#anlegen-ohne").textContent = `Ohne ${aufzaehlung(e.ohne.map((k) => QUELLEN_NAMEN[k]))} erstellen`;
      $("#anlegen-ohne-reihe").hidden = false;
    }
  }
}

let anlegenOhne = [];                       // sources found down by the check before the start
$("#anlegen-ohne").addEventListener("click", () => {
  for (const k of anlegenOhne) zustand[k] = false;
  baueUebersicht();
  erstelleAuftrag();
});

/* ---------------- waiting page and download ---------------- */

let abfrage = null;
function stoppeAbfrage() { if (abfrage) clearTimeout(abfrage); abfrage = null; }

function starteWarteseite(id) {
  $("#auftragsnummer").textContent = id;
  $("#download-titel").textContent = "Deine Karte wird erstellt";
  $("#download-name").textContent = "";
  $("#fertig").hidden = true; $("#misslungen").hidden = true; $("#ohne-osm").hidden = true;
  setzeBalken(0, "Wird abgefragt …");
  const url = `${API}/auftraege/${encodeURIComponent(id)}`;

  const frage = async () => {
    try {
      const r = await fetch(url, { cache: "no-store" });
      const s = await r.json();
      if (r.status === 404) return zeigeMisserfolg("Auftrag nicht gefunden", "Zu dieser Auftragsnummer gibt es keinen Auftrag. Bitte die Nummer prüfen.");
      if (!r.ok) throw new Error(s.fehler);
      $("#download-name").textContent = `Karte „${s.name}“`;
      speicherAuftrag({ id, name: s.name });
      if (s.status === "fertig") return zeigeFertig(id, s);
      if (s.status === "fehler") {
        zeigeMisserfolg("Das hat leider nicht geklappt", s.fehler, s.fortschritt);
        // a data server was down: offer the same map without its data, no need to enter everything again
        const quelle = /^(osm|gelaende|orthofoto|kataster)_nicht_erreichbar$/.exec(s.fehlercode || "")?.[1];
        if (quelle && s.einstellungen?.[quelle]) {
          ohneOsm = { ...s.einstellungen, [quelle]: false };
          $("#ohne-osm").textContent = `Ohne ${QUELLEN_NAMEN[quelle]} erstellen`;
          $("#ohne-osm").hidden = false;
        }
        return;
      }
      setzeBalken(s.fortschritt, s.status === "wartend" ? "Wartet auf den Start …" : s.schritt + " …");
    } catch (e) {
      $("#status").textContent = "Verbindung unterbrochen, versuche es weiter …";
    }
    abfrage = setTimeout(frage, 2000);
  };
  frage();
}

function zeigeFertig(id, s) {
  setzeBalken(100, "Fertig.");
  const bis = s.abrufbar_bis ? new Date(s.abrufbar_bis) : null;
  if (bis && bis < new Date()) {
    return zeigeMisserfolg("Diese Karte ist abgelaufen", "Fertige Karten werden nach einem Tag gelöscht. Bitte neu erstellen.", 100);
  }
  $("#download-titel").textContent = "Deine Karte ist fertig";
  $("#download-link").href = `${API}/auftraege/${encodeURIComponent(id)}/ergebnis`;
  zeigeFormat(s.einstellungen?.dateiformat);
  $("#abrufbar").textContent = bis
    ? `Abrufbar mindestens bis ${bis.toLocaleString("de-AT", { dateStyle: "long", timeStyle: "short" })} Uhr.`
    : "";
  $("#fertig").hidden = false;
}

function zeigeFormat(format) {               // name of the program on the download and closing page
  const [endung, f] = FORMATE[format] ? [format, FORMATE[format]] : ["omap", FORMATE.omap];
  document.querySelectorAll("[data-programm]").forEach((el) => {
    el.textContent = f.programm;
    if (el.tagName === "A") el.href = f.url;
  });
  document.querySelectorAll("[data-endung]").forEach((el) => (el.textContent = "." + endung));
  document.querySelectorAll("[data-nur-format]").forEach((el) => (el.hidden = el.dataset.nurFormat !== endung));
}

let ohneOsm = null;                        // settings for "build it without <the source that was down>"

$("#ohne-osm").addEventListener("click", async () => {
  const knopf = $("#ohne-osm");
  knopf.disabled = true;
  try {
    gehe("auftrag-" + await bestelle(ohneOsm));
  } catch (e) {
    $("#fehlertext").textContent = e.message;
  } finally {
    knopf.disabled = false;
  }
});

function zeigeMisserfolg(titel, text, prozent = 0) {
  $("#ohne-osm").hidden = true;
  setzeBalken(prozent, "");
  $("#download-titel").textContent = titel;
  $("#fehlertext").textContent = text;
  $("#misslungen").hidden = false;
  $("#fertig").hidden = true;
}

// the download link redirects to Cloud Storage; check first, so that an expired file gives a message
$("#download-link").addEventListener("click", async (e) => {
  e.preventDefault();
  const url = e.currentTarget.href;
  try {
    const r = await fetch(url, { redirect: "manual", cache: "no-store" });
    if (r.type === "opaqueredirect" || r.ok) { location.href = url; return; }
    const s = await r.json().catch(() => ({}));
    zeigeMisserfolg(r.status === 410 ? "Diese Karte ist abgelaufen" : "Download nicht möglich", s.fehler || `Fehler ${r.status}`, 100);
  } catch {
    location.href = url;
  }
});

$("#nummer-kopieren").addEventListener("click", async () => {
  const nummer = $("#auftragsnummer").textContent, knopf = $("#nummer-kopieren");
  try {
    await navigator.clipboard.writeText(nummer);
    knopf.textContent = "Kopiert";
  } catch {
    const bereich = document.createRange(); bereich.selectNodeContents($("#auftragsnummer"));
    getSelection().removeAllRanges(); getSelection().addRange(bereich);
    knopf.textContent = "Markiert – mit Strg+C kopieren";
  }
  setTimeout(() => (knopf.textContent = "Kopieren"), 2500);
});

function setzeBalken(prozent, text) {
  $("#balken-fuellung").style.width = prozent + "%";
  $("#balken").setAttribute("aria-valuenow", String(prozent));
  $("#status").textContent = text;
}

/* ---------------- closing page: video, loaded only on request ---------------- */

const VIDEO_ID = "igycyNkwa_w";

function ladeVideo(start = 0, ende = 0) {
  // youtube-nocookie.com: no YouTube cookies before playing; nothing is loaded before this click
  const parameter = new URLSearchParams({ rel: "0", start: String(start) });
  if (ende) parameter.set("end", String(ende));
  if (start) parameter.set("autoplay", "1");
  const rahmen = document.createElement("iframe");
  rahmen.src = `https://www.youtube-nocookie.com/embed/${VIDEO_ID}?${parameter}`;
  rahmen.title = "Video: Orientierungslauf-Karten zeichnen und Bahnen legen";
  rahmen.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
  rahmen.referrerPolicy = "strict-origin-when-cross-origin";
  $("#video").replaceChildren(rahmen);
}

$("#video-laden").addEventListener("click", () => ladeVideo());
document.querySelectorAll("[data-video-start]").forEach((a) => a.addEventListener("click", (e) => {
  e.preventDefault();             // play the part in the video on this page instead of opening YouTube
  ladeVideo(Number(a.dataset.videoStart), Number(a.dataset.videoEnde));
  $("#video").scrollIntoView({ behavior: "smooth", block: "center" });
}));

/* ---------------- helpers ---------------- */

// last job of this browser, kept after closing the window (localStorage; may be unavailable)
function speicherAuftrag(a) { try { localStorage.setItem("olprep-auftrag", JSON.stringify(a)); } catch { /* private mode */ } }
function gespeicherterAuftrag() { try { return JSON.parse(localStorage.getItem("olprep-auftrag")); } catch { return null; } }

function zuruecksetzen() {
  Object.assign(zustand, { symbolsatz: null, massstab: null, bereich: null, aequidistanz: null,
                           zaehlfaktor: 5, name: "", osm: true, dateiformat: "omap", orthofoto: true, gelaende: true, kataster: true,
                           werkzeug: "verschieben" });
}

async function ladeSymbolsaetze() {
  try {
    const r = await fetch(`${API}/symbolsaetze`);
    if (r.ok) SYMBOLSAETZE = await r.json();
  } catch { /* keep the built-in list */ }
}

window.addEventListener("hashchange", zeige);
ladeSymbolsaetze().finally(zeige);
