/* OL-Karten-prep website: step-by-step selection, then job via the API (/api/v1).
   Views are switched by the URL hash (#start, #kartenart … #uebersicht, #download, #abschluss),
   so the browser's back button works. No build step, no framework. */
"use strict";

const API = "/api/v1";
const SCHRITTE = ["kartenart", "massstab", "bereich", "hoehenlinien", "details", "uebersicht"];
const PAPIER_MM = { A4: [297, 210], A3: [420, 297] };       // long side, short side
const NUTZBAR = 0.95;        // frame = 95 % of the sheet: room for legend and projection effects
const GEBIET = [9.4, 46.3, 17.2, 49.1];                     // Austria (W, S, E, N), as checked by the API
const NAME_MUSTER = /^[\p{L}\p{N}_-]{1,60}$/u;              // like the API: letters, digits, _ and -

// Fallback if the API cannot be reached for the list (same content as GET /symbolsaetze)
let SYMBOLSAETZE = [
  { name: "ISSprOM 2019", art: "Sprint", massstaebe: [4000] },
  { name: "ISOM 2017-2", art: "Wald", massstaebe: [10000, 15000] },
  { name: "ISMTBOM", art: "Mountainbike", massstaebe: [5000, 7500, 10000, 15000, 20000] },
  { name: "ISSkiOM 2019", art: "Ski-OL", massstaebe: [5000, 7500, 10000, 12500, 15000] },
];
const BESCHREIBUNG = {
  "ISSprOM 2019": "Sprint-OL in Stadt, Park und Schulgelände",
  "ISOM 2017-2": "Klassischer Orientierungslauf im Wald",
  "ISMTBOM": "Mountainbike-Orientierung auf Wegen",
  "ISSkiOM 2019": "Ski-Orientierung auf Loipen",
};
const OHNE_OSM = new Set(["ISMTBOM"]);     // no OSM cross-reference table in OOM

const zustand = {
  symbolsatz: null, massstab: null,
  format: "A3", ausrichtung: "quer", hintergrund: "karte", zentrum: null, zoom: null,
  aequidistanz: null, zaehlfaktor: 5, name: "", osm: true,
};

const $ = (sel) => document.querySelector(sel);
const zahl = (n, stellen = 0) => n.toLocaleString("de-AT", { minimumFractionDigits: stellen, maximumFractionDigits: stellen });
const meter = (m) => (Number.isInteger(m) ? zahl(m) : zahl(m, 1)) + " m";

/* ---------------- navigation ---------------- */

function gehe(ziel) { location.hash = ziel; }

function ersterOffenerSchritt() {
  if (!zustand.symbolsatz) return "kartenart";
  if (!zustand.massstab) return "massstab";
  if (!zustand.zentrum || !bereichGueltig()) return "bereich";
  if (!NAME_MUSTER.test(zustand.name)) return "details";
  return null;
}

function zeige() {
  const ziel = (location.hash || "#start").slice(1);
  document.querySelectorAll(".ansicht").forEach((v) => (v.hidden = true));
  stoppeAbfrage();

  if (SCHRITTE.includes(ziel)) {
    // a later step needs the earlier choices
    const offen = ersterOffenerSchritt();
    if (offen && SCHRITTE.indexOf(ziel) > SCHRITTE.indexOf(offen)) return gehe(offen);
    $('[data-ansicht="schritte"]').hidden = false;
    zeigeSchritt(ziel);
  } else if (ziel === "download") {
    $('[data-ansicht="download"]').hidden = false;
    starteDownloadSeite();
  } else if (ziel === "abschluss") {
    $('[data-ansicht="abschluss"]').hidden = false;
  } else {
    $('[data-ansicht="start"]').hidden = false;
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
  ({ kartenart: baueKartenarten, massstab: baueMassstaebe, bereich: zeigeKarte,
     hoehenlinien: baueHoehenlinien, details: baueDetails, uebersicht: baueUebersicht })[schritt]();
  document.querySelectorAll('[data-text="symbolsatz"]').forEach((el) => (el.textContent = zustand.symbolsatz || ""));
  document.querySelectorAll('[data-text="massstab"]').forEach((el) => (el.textContent = zustand.massstab ? "1:" + zahl(zustand.massstab) : ""));
  $("#weiter").textContent = schritt === "uebersicht" ? "Karte erstellen" : "Weiter";
  $("#anlegen-fehler").hidden = true;
  pruefeWeiter();
}

function aktuellerSchritt() { return (location.hash || "").slice(1); }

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
  if (b.dataset.gehe === "start") zuruecksetzen();
  gehe(b.dataset.gehe);
}));

/* ---------------- tiles (radio groups) ---------------- */

function kachel(titel, zeilen, gewaehlt, beiWahl) {
  const b = document.createElement("button");
  b.type = "button"; b.className = "kachel"; b.setAttribute("role", "radio");
  b.setAttribute("aria-checked", String(gewaehlt));
  b.innerHTML = `<span class="kachel-titel"></span>` + zeilen.map(() => `<span class="kachel-zeile"></span>`).join("");
  b.querySelector(".kachel-titel").textContent = titel;
  b.querySelectorAll(".kachel-zeile").forEach((el, i) => (el.textContent = zeilen[i]));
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

function a3km(massstab) {
  const [l, k] = PAPIER_MM.A3.map((mm) => (mm * massstab) / 1e6);
  return `A3: ${zahl(l, 2)} × ${zahl(k, 2)} km`;
}

function baueMassstaebe() {
  const s = SYMBOLSAETZE.find((x) => x.name === zustand.symbolsatz);
  $("#massstaebe").replaceChildren(...s.massstaebe.map((m) => kachel(
    "1:" + zahl(m), [a3km(m)], zustand.massstab === m,
    () => { zustand.massstab = m; baueMassstaebe(); pruefeWeiter(); })));
}

/* ---------------- step 3: area on the map ---------------- */

let karte = null, rahmen = null, ebenen = null;

function rahmenMeter() {
  const [lang, kurz] = PAPIER_MM[zustand.format];
  const [b, h] = zustand.ausrichtung === "quer" ? [lang, kurz] : [kurz, lang];
  const f = (zustand.massstab / 1000) * NUTZBAR;          // mm on paper -> m in nature
  return [b * f, h * f];
}

function bbox() {
  if (!zustand.zentrum) return null;
  const [b, h] = rahmenMeter();
  const { lat, lng } = zustand.zentrum;
  const dLat = h / 2 / 111320, dLon = b / 2 / (111320 * Math.cos((lat * Math.PI) / 180));
  return [lng - dLon, lat - dLat, lng + dLon, lat + dLat].map((v) => Math.round(v * 1e5) / 1e5);
}

function bereichGueltig() {
  const b = bbox();
  return !!b && b[0] >= GEBIET[0] && b[1] >= GEBIET[1] && b[2] <= GEBIET[2] && b[3] <= GEBIET[3];
}

function zeigeKarte() {
  umschalter($("#formate"), [["A4|hoch", "A4 hoch"], ["A4|quer", "A4 quer"], ["A3|hoch", "A3 hoch"], ["A3|quer", "A3 quer"]],
    `${zustand.format}|${zustand.ausrichtung}`, (wert) => {
      [zustand.format, zustand.ausrichtung] = wert.split("|"); zeigeKarte();
    });
  umschalter($("#hintergruende"), [["karte", "Karte"], ["luftbild", "Luftbild"]], zustand.hintergrund, (wert) => {
    zustand.hintergrund = wert; zeigeKarte();
  });

  if (!karte) {
    const quelle = 'Datenquelle: <a href="https://basemap.at">basemap.at</a>';
    ebenen = {
      karte: L.tileLayer("https://mapsneu.wien.gv.at/basemap/geolandbasemap/normal/google3857/{z}/{y}/{x}.png",
        { maxZoom: 19, attribution: quelle }),
      luftbild: L.tileLayer("https://mapsneu.wien.gv.at/basemap/bmaporthofoto30cm/normal/google3857/{z}/{y}/{x}.jpeg",
        { maxZoom: 20, maxNativeZoom: 19, attribution: quelle }),
    };
    karte = L.map("karte", { minZoom: 7, maxBounds: [[45.8, 8.6], [49.6, 18.0]], zoomSnap: 0.5 });
    karte.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');
    rahmen = L.rectangle([[0, 0], [0, 0]], { color: "#e30613", weight: 3, fillOpacity: 0.08, interactive: false }).addTo(karte);
    karte.on("move", () => { zustand.zentrum = karte.getCenter(); zustand.zoom = karte.getZoom(); zeichneRahmen(); });
  }
  Object.entries(ebenen).forEach(([n, e]) => (n === zustand.hintergrund ? e.addTo(karte) : e.remove()));
  karte.invalidateSize();
  if (!zustand.zentrum) {
    zustand.zentrum = L.latLng(48.2082, 16.3738);          // start in Vienna, a typical first area
    zeichneRahmen();
    karte.fitBounds(rahmen.getBounds().pad(0.8));
  } else if (zustand.zoom !== null) {
    karte.setView(zustand.zentrum, zustand.zoom);
  }
  zeichneRahmen();
}

function zeichneRahmen() {
  const b = bbox();
  if (!b || !rahmen) return;
  rahmen.setBounds([[b[1], b[0]], [b[3], b[2]]]);
  const [w, h] = rahmenMeter();
  $("#bereich-info").textContent = bereichGueltig()
    ? `Rahmen: ${zahl(w / 1000, 2)} × ${zahl(h / 1000, 2)} km in der Natur (${zustand.format} ${zustand.ausrichtung}, ` +
      `mit etwas Rand für die Legende).`
    : "Der Rahmen muss ganz in Österreich liegen. Nur dafür gibt es die Daten.";
  pruefeWeiter();
}

/* ---------------- step 4: contours ---------------- */

function baueHoehenlinien() {
  const sprint = zustand.symbolsatz.startsWith("ISSprOM");
  const optionen = sprint ? [2, 2.5, 5] : [2.5, 5, 10];
  if (zustand.aequidistanz === null) zustand.aequidistanz = sprint ? 2.5 : 5;
  const a = $("#aequidistanz"), z = $("#zaehlkurve");
  a.replaceChildren(...optionen.map((m) => new Option(meter(m), m, false, m === zustand.aequidistanz)));
  z.replaceChildren(...[4, 5, 10].map((f) => new Option(`jede ${f}. Linie (alle ${meter(f * zustand.aequidistanz)})`, f, false, f === zustand.zaehlfaktor)));
  $("#hoehenlinien-info").textContent =
    "In Wien verwendet das Programm die fertigen Höhenlinien der Stadt, wenn Äquidistanz und Zählkurve ganze Meter sind. " +
    "Sonst berechnet es die Linien aus dem Geländemodell des Bundesamts für Eich- und Vermessungswesen.";
}
$("#aequidistanz").addEventListener("change", (e) => { zustand.aequidistanz = Number(e.target.value); baueHoehenlinien(); });
$("#zaehlkurve").addEventListener("change", (e) => { zustand.zaehlfaktor = Number(e.target.value); });

/* ---------------- step 5: name, OSM ---------------- */

function baueDetails() {
  $("#name").value = zustand.name;
  const ohne = OHNE_OSM.has(zustand.symbolsatz);
  $("#osm").checked = zustand.osm && !ohne;
  $("#osm").disabled = ohne;
  $("#osm-hinweis").hidden = !ohne;
  pruefeName();
}
function pruefeName() {
  const leer = zustand.name === "";
  $("#name").setAttribute("aria-invalid", String(!leer && !NAME_MUSTER.test(zustand.name)));
  pruefeWeiter();
}
$("#name").addEventListener("input", (e) => { zustand.name = e.target.value.trim(); pruefeName(); });
$("#name").addEventListener("keydown", (e) => { if (e.key === "Enter" && !$("#weiter").disabled) $("#weiter").click(); });
$("#osm").addEventListener("change", (e) => { zustand.osm = e.target.checked; });

/* ---------------- step 6: summary, create job ---------------- */

function auftragsDaten() {
  return {
    name: zustand.name, bbox: bbox(), massstab: zustand.massstab, symbolsatz: zustand.symbolsatz,
    aequidistanz: zustand.aequidistanz, zaehlkurve: zustand.aequidistanz * zustand.zaehlfaktor,
    osm: zustand.osm && !OHNE_OSM.has(zustand.symbolsatz),
  };
}

function baueUebersicht() {
  const d = auftragsDaten();
  const art = SYMBOLSAETZE.find((s) => s.name === d.symbolsatz).art;
  const [w, h] = rahmenMeter();
  const zeilen = [
    ["Kartenart", `${art} (${d.symbolsatz})`],
    ["Maßstab", "1:" + zahl(d.massstab)],
    ["Bereich", `${zahl(w / 1000, 2)} × ${zahl(h / 1000, 2)} km (${zustand.format} ${zustand.ausrichtung})`],
    ["Höhenlinien", `${meter(d.aequidistanz)}, Zählkurve alle ${meter(d.zaehlkurve)}`],
    ["OpenStreetMap", d.osm ? "ja" : "nein"],
    ["Name", d.name],
  ];
  $("#uebersicht").replaceChildren(...zeilen.flatMap(([k, v]) => {
    const dt = document.createElement("dt"), dd = document.createElement("dd");
    dt.textContent = k; dd.textContent = v; return [dt, dd];
  }));
}

async function erstelleAuftrag() {
  const knopf = $("#weiter"), fehler = $("#anlegen-fehler");
  knopf.disabled = true; fehler.hidden = true;
  try {
    const r = await fetch(`${API}/auftraege`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(auftragsDaten()),
    });
    const antwort = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(antwort.fehler || `Der Server hat mit ${r.status} geantwortet.`);
    sessionStorageSetzen("auftrag", JSON.stringify({ id: antwort.id, name: antwort.name }));
    gehe("download");
  } catch (e) {
    fehler.textContent = e instanceof TypeError ? "Keine Verbindung zum Server. Bitte später noch einmal versuchen." : e.message;
    fehler.hidden = false;
    knopf.disabled = false;
  }
}

/* ---------------- progress and download ---------------- */

let abfrage = null;
function stoppeAbfrage() { if (abfrage) clearTimeout(abfrage); abfrage = null; }

function starteDownloadSeite() {
  const auftrag = JSON.parse(sessionStorageLesen("auftrag") || "null");
  if (!auftrag) return gehe("start");
  $("#download-name").textContent = `Karte „${auftrag.name}“`;
  $("#fertig").hidden = true; $("#misslungen").hidden = true;
  $("#download-titel").textContent = "Deine Karte wird erstellt";
  setzeBalken(0, "Wird gestartet …");

  const frage = async () => {
    try {
      const r = await fetch(`${API}/auftraege/${encodeURIComponent(auftrag.id)}`, { cache: "no-store" });
      const s = await r.json();
      if (!r.ok) throw new Error(s.fehler || "Auftrag nicht gefunden.");
      if (s.status === "fertig") {
        setzeBalken(100, "Fertig.");
        $("#download-titel").textContent = "Deine Karte ist fertig";
        $("#download-link").href = `${API}/auftraege/${encodeURIComponent(auftrag.id)}/ergebnis`;
        $("#fertig").hidden = false;
        return;
      }
      if (s.status === "fehler") {
        setzeBalken(s.fortschritt, "Die Karte konnte nicht erstellt werden.");
        $("#download-titel").textContent = "Das hat leider nicht geklappt";
        $("#fehlertext").textContent = s.fehler; $("#misslungen").hidden = false;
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

function setzeBalken(prozent, text) {
  $("#balken-fuellung").style.width = prozent + "%";
  $("#balken").setAttribute("aria-valuenow", String(prozent));
  $("#status").textContent = text;
}

/* ---------------- helpers ---------------- */

function sessionStorageSetzen(k, v) { try { sessionStorage.setItem(k, v); } catch (e) { /* private mode */ } }
function sessionStorageLesen(k) { try { return sessionStorage.getItem(k); } catch (e) { return null; } }

function zuruecksetzen() {
  Object.assign(zustand, { symbolsatz: null, massstab: null, aequidistanz: null, zaehlfaktor: 5, name: "", osm: true });
  try { sessionStorage.removeItem("auftrag"); } catch (e) { /* ignore */ }
}

async function ladeSymbolsaetze() {
  try {
    const r = await fetch(`${API}/symbolsaetze`);
    if (r.ok) SYMBOLSAETZE = await r.json();
  } catch (e) { /* keep the built-in list */ }
}

window.addEventListener("hashchange", zeige);
ladeSymbolsaetze().finally(zeige);
