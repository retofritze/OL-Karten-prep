# Own data copies (OSM tiles from Geofabrik, FMZK tiles), project.md "Eigene Datenkopien".
# Run once after deploy\hochladen.ps1 (which deploys the job olprep-aufbereitung):
#   powershell -ExecutionPolicy Bypass -File deploy\daten.ps1
# Creates the private bucket, gives the service account access, schedules the job for the
# 1st of each month at 03:00 (Vienna) and starts it once right away (takes about 30 minutes).

$ErrorActionPreference = "Stop"
. "$PSScriptRoot\einstellungen.ps1"
$NAME = "olprep-aufbereitung-monatlich"

function Pruefen([string]$schritt) {
    if ($LASTEXITCODE -ne 0) { throw "Abgebrochen: $schritt (Exit-Code $LASTEXITCODE)" }
}

Write-Host "== Speicher gs://$DATEN_BUCKET (privat)"
$vorhanden = (gcloud storage buckets list --project $PROJEKT --format "value(name)") -match "^$DATEN_BUCKET$"
if (-not $vorhanden) {
    gcloud storage buckets create "gs://$DATEN_BUCKET" --location=$REGION --uniform-bucket-level-access `
        --public-access-prevention --project $PROJEKT
    Pruefen "Speicher anlegen"
}
# old monthly OSM versions are deleted after 70 days (the FMZK tiles change only yearly: kept)
$lifecycle = Join-Path $env:TEMP "olprep_daten_lifecycle.json"
'{"rule":[{"action":{"type":"Delete"},"condition":{"age":70,"matchesPrefix":["osm/20"]}}]}' | Out-File -Encoding ascii $lifecycle
gcloud storage buckets update "gs://$DATEN_BUCKET" --lifecycle-file=$lifecycle
Pruefen "Löschregel"
gcloud storage buckets add-iam-policy-binding "gs://$DATEN_BUCKET" --member="serviceAccount:$SA" `
    --role="roles/storage.objectAdmin" | Out-Null
Pruefen "Zugriff Dienstkonto"

Write-Host "== Recht, den Job $AUFBEREITUNG zu starten (für den Zeitplan)"
gcloud run jobs add-iam-policy-binding $AUFBEREITUNG --region $REGION --project $PROJEKT `
    --member="serviceAccount:$SA" --role="roles/run.invoker" | Out-Null
Pruefen "Recht Job"

$ziel = "https://run.googleapis.com/v2/projects/$PROJEKT/locations/$REGION/jobs/${AUFBEREITUNG}:run"
$plan = (gcloud scheduler jobs list --location $REGION --project $PROJEKT --format "value(ID)") -match "^$NAME$"
$aktion = if ($plan) { "update" } else { "create" }
Write-Host "== Zeitplan $NAME ($aktion): am 1. jedes Monats um 03:00"
gcloud scheduler jobs $aktion http $NAME --location $REGION --project $PROJEKT `
    --schedule "0 3 1 * *" --time-zone "Europe/Vienna" `
    --uri $ziel --http-method POST --attempt-deadline 60s `
    --oauth-service-account-email $SA --oauth-token-scope "https://www.googleapis.com/auth/cloud-platform"
Pruefen "Zeitplan"

Write-Host "== Erste Aufbereitung starten (läuft im Hintergrund, etwa 30 Minuten)"
gcloud run jobs execute $AUFBEREITUNG --region $REGION --project $PROJEKT --async
Pruefen "Start"
Write-Host "Fortschritt: gcloud run jobs executions list --job $AUFBEREITUNG --region $REGION --project $PROJEKT"
