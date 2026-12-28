# Server monitoring (api/monitoring.py, project.md "Server-Monitoring"), paused since 2026-12-28.
# Cloud Scheduler calls the API every 15 minutes with an OIDC token of the service account;
# only that token is accepted (api/main.py, _scheduler_erlaubt).
#   powershell -ExecutionPolicy Bypass -File deploy\monitoring.ps1 -Pause       # stop checking
#   powershell -ExecutionPolicy Bypass -File deploy\monitoring.ps1 -Fortsetzen  # check again
#   powershell -ExecutionPolicy Bypass -File deploy\monitoring.ps1              # set up or update
#   powershell -ExecutionPolicy Bypass -File deploy\monitoring.ps1 -Loeschen    # remove the schedule
# Results stay in Firestore and on the page in every case. The page shows "Pausiert" on its own
# (last check older than 35 minutes). Costs: 1 scheduler job (3 per billing account are free).

param([switch]$Pause, [switch]$Fortsetzen, [switch]$Loeschen)

$ErrorActionPreference = "Stop"
. "$PSScriptRoot\einstellungen.ps1"
$NAME = "olprep-monitoring"

function Pruefen([string]$schritt) {
    if ($LASTEXITCODE -ne 0) { throw "Abgebrochen: $schritt (Exit-Code $LASTEXITCODE)" }
}

if ($Pause) {
    gcloud scheduler jobs pause $NAME --location $REGION --project $PROJEKT
    Pruefen "Monitoring pausieren"
    Write-Host "Monitoring pausiert. Die Seite zeigt das etwa 35 Minuten nach der letzten Prüfung an."
    exit 0
}

if ($Fortsetzen) {
    gcloud scheduler jobs resume $NAME --location $REGION --project $PROJEKT
    Pruefen "Monitoring fortsetzen"
    Write-Host "Monitoring läuft wieder, nächste Prüfung in spätestens 15 Minuten."
    exit 0
}

if ($Loeschen) {
    gcloud scheduler jobs delete $NAME --location $REGION --project $PROJEKT --quiet
    Pruefen "Zeitplan löschen"
    Write-Host "Monitoring-Zeitplan gelöscht. Die Messwerte bleiben in Firestore (Sammlung monitoring)."
    exit 0
}

Write-Host "== Cloud Scheduler einschalten"
gcloud services enable cloudscheduler.googleapis.com --project $PROJEKT
Pruefen "API einschalten"

$url = (gcloud run services describe $SERVICE --region $REGION --project $PROJEKT --format "value(status.url)")
Pruefen "Adresse des Service"
$ziel = "$url/api/v1/intern/pruefen"

$vorhanden = (gcloud scheduler jobs list --location $REGION --project $PROJEKT --format "value(ID)") -match "^$NAME$"
$aktion = if ($vorhanden) { "update" } else { "create" }
Write-Host "== Zeitplan $NAME ($aktion): alle 15 Minuten POST $ziel"
gcloud scheduler jobs $aktion http $NAME --location $REGION --project $PROJEKT `
    --schedule "*/15 * * * *" --time-zone "Europe/Vienna" `
    --uri $ziel --http-method POST --attempt-deadline 120s `
    --oidc-service-account-email $SA --oidc-token-audience "ol-karten-prep-monitoring"
Pruefen "Zeitplan"

Write-Host "== Erste Prüfung sofort auslösen"
gcloud scheduler jobs run $NAME --location $REGION --project $PROJEKT
Pruefen "Erste Prüfung"
Write-Host "Fertig. Seite: https://$PROJEKT.web.app/verfuegbarkeit.html (Daten bis zu 5 Minuten verzögert)"
