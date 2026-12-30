# Usage statistics (api/statistik.py, documentation/nutzungsstatistik.md). Run once after deploy\hochladen.ps1:
#   powershell -ExecutionPolicy Bypass -File deploy\statistik.ps1         # set up or update, start counting
#   powershell -ExecutionPolicy Bypass -File deploy\statistik.ps1 -Aus    # stop logging and counting
# Firebase Hosting writes its request log to Cloud Logging. Only page views, map jobs and errors are
# kept, in their own log bucket for 3 days; nothing of it goes to the default log (30 days).

param([switch]$Aus)

$ErrorActionPreference = "Stop"
. "$PSScriptRoot\einstellungen.ps1"
$PLAN = "olprep-statistik-taeglich"
$BUCKET_NAME = "nutzung"
$TAGE = 3                                      # as PROTOKOLL_TAGE in api/statistik.py

function Pruefen([string]$schritt) {
    if ($LASTEXITCODE -ne 0) { throw "Abgebrochen: $schritt (Exit-Code $LASTEXITCODE)" }
}

$token = (gcloud auth print-access-token)
Pruefen "Anmeldung"
$kopf = @{ Authorization = "Bearer $token"; "x-goog-user-project" = $PROJEKT }

# REST instead of gcloud: Windows PowerShell 5.1 loses the quotation marks inside filters
function Send-Api([string]$methode, [string]$adresse, $inhalt) {
    $p = @{ Method = $methode; Uri = $adresse; Headers = $kopf }
    if ($inhalt) {
        $p.Body = [Text.Encoding]::UTF8.GetBytes(($inhalt | ConvertTo-Json -Depth 10))
        $p.ContentType = "application/json; charset=utf-8"
    }
    Invoke-RestMethod @p
}
function Set-HostingProtokoll([bool]$an) {
    Send-Api PATCH "https://firebasehosting.googleapis.com/v1beta1/sites/$PROJEKT/config?updateMask=cloudLoggingEnabled" `
        @{ cloudLoggingEnabled = $an } | Out-Null
}

if ($Aus) {
    Set-HostingProtokoll $false
    gcloud scheduler jobs pause $PLAN --location $REGION --project $PROJEKT
    Pruefen "Zeitplan anhalten"
    Write-Host "Protokoll und Zählung sind aus. Die bisherigen Summen bleiben auf der Seite."
    exit 0
}

$log = "https://logging.googleapis.com/v2/projects/$PROJEKT"
$ort = "$log/locations/$REGION/buckets"

Write-Host "== Protokoll-Speicher $BUCKET_NAME ($TAGE Tage)"
$da = (Send-Api GET $ort).buckets | Where-Object { $_.name -like "*/$BUCKET_NAME" }
if ($da) { Send-Api PATCH "$ort/${BUCKET_NAME}?updateMask=retentionDays" @{ retentionDays = $TAGE } | Out-Null }
else { Send-Api POST "${ort}?bucketId=$BUCKET_NAME" @{ retentionDays = $TAGE; description = "Hosting requests for the usage statistics" } | Out-Null }

Write-Host "== Filter: nur Seitenaufrufe, Aufträge und Fehler"
$filter = 'resource.type="firebase_domain" AND (httpRequest.status>=400 OR ' +
    '(httpRequest.requestMethod="POST" AND httpRequest.requestUrl=~"/api/v1/auftraege$") OR ' +
    'httpRequest.requestUrl=~"^https?://[^/]+/((index|projektuebersicht|verfuegbarkeit|statistik)([.]html)?|api/docs)?([?].*)?$")'
$senke = @{ name = $BUCKET_NAME; filter = $filter
            destination = "logging.googleapis.com/projects/$PROJEKT/locations/$REGION/buckets/$BUCKET_NAME" }
$da = (Send-Api GET "$log/sinks").sinks | Where-Object { $_.name -eq $BUCKET_NAME }
if ($da) { Send-Api PATCH "$log/sinks/${BUCKET_NAME}?updateMask=filter,destination" $senke | Out-Null }
else { Send-Api POST "$log/sinks" $senke | Out-Null }

Write-Host "== Nichts davon ins allgemeine Protokoll"
$vorgabe = Send-Api GET "$log/sinks/_Default"
$andere = @($vorgabe.exclusions | Where-Object { $_ -and $_.name -ne "hosting" })
$ausnahmen = $andere + @(@{ name = "hosting"; filter = 'resource.type="firebase_domain"' })
Send-Api PATCH "$log/sinks/_Default?updateMask=exclusions" @{ exclusions = $ausnahmen } | Out-Null

Write-Host "== Rechte des Dienstkontos: dieses Protokoll und die Messwerte (Datenmenge) lesen"
$bedingung = "expression=resource.name=='projects/$PROJEKT/locations/$REGION/buckets/$BUCKET_NAME/views/_AllLogs',title=nur-nutzung"
gcloud projects add-iam-policy-binding $PROJEKT --member="serviceAccount:$SA" --role="roles/logging.viewAccessor" --condition="$bedingung" | Out-Null
Pruefen "Recht Protokoll"
gcloud projects add-iam-policy-binding $PROJEKT --member="serviceAccount:$SA" --role="roles/monitoring.viewer" --condition=None | Out-Null
Pruefen "Recht Messwerte"
gcloud run jobs add-iam-policy-binding $STATISTIK --region $REGION --project $PROJEKT `
    --member="serviceAccount:$SA" --role="roles/run.invoker" | Out-Null
Pruefen "Recht Job"

Write-Host "== Hosting-Protokoll einschalten"
Set-HostingProtokoll $true

$ziel = "https://run.googleapis.com/v2/projects/$PROJEKT/locations/$REGION/jobs/${STATISTIK}:run"
$da = (gcloud scheduler jobs list --location $REGION --project $PROJEKT --format "value(ID)") -match "^$PLAN$"
$aktion = if ($da) { "update" } else { "create" }
Write-Host "== Zeitplan $PLAN ($aktion): jeden Tag um 02:30"
gcloud scheduler jobs $aktion http $PLAN --location $REGION --project $PROJEKT `
    --schedule "30 2 * * *" --time-zone "Europe/Vienna" `
    --uri $ziel --http-method POST --attempt-deadline 60s `
    --oauth-service-account-email $SA --oauth-token-scope "https://www.googleapis.com/auth/cloud-platform"
Pruefen "Zeitplan"
if ($da) { gcloud scheduler jobs resume $PLAN --location $REGION --project $PROJEKT | Out-Null; Pruefen "Zeitplan fortsetzen" }
Write-Host "Fertig. Seite: https://$PROJEKT.web.app/statistik.html"
