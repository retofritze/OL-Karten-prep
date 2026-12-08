# Server monitoring until 6 January 2027 (api/monitoring.py, project.md "Server-Monitoring").
# Cloud Scheduler calls the API every 15 minutes with an OIDC token of the service account;
# only that token is accepted (api/main.py, _scheduler_erlaubt). Run after deploy\hochladen.ps1.
#   powershell -ExecutionPolicy Bypass -File deploy\monitoring.ps1            # set up or update
#   powershell -ExecutionPolicy Bypass -File deploy\monitoring.ps1 -Loeschen  # after 6 January 2027
# Costs: 1 scheduler job (3 per billing account are free); the API stops checking on its own
# after the end date, deleting the job afterwards keeps things tidy.

param([switch]$Loeschen)

$ErrorActionPreference = "Stop"
. "$PSScriptRoot\einstellungen.ps1"
$NAME = "olprep-monitoring"

function Pruefen([string]$schritt) {
    if ($LASTEXITCODE -ne 0) { throw "Abgebrochen: $schritt (Exit-Code $LASTEXITCODE)" }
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
