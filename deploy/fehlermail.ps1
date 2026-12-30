# E-mail when the monthly data preparation fails (project.md "Fehler-E-Mail").
#   powershell -ExecutionPolicy Bypass -File deploy\fehlermail.ps1 -Adresse name@example.org
#   powershell -ExecutionPolicy Bypass -File deploy\fehlermail.ps1 -Testen     # let the job fail once
# Google Cloud Monitoring watches the runs of the job olprep-aufbereitung and its schedule and
# sends the mail itself; no mail server or password is needed. Free of charge at this size.
# The address is stored only in Google Cloud (the repository is public). Run again with another
# address to change it. -Testen starts the job with a command that only fails: no data is touched.

param([string]$Adresse, [switch]$Testen)

$ErrorActionPreference = "Stop"
. "$PSScriptRoot\einstellungen.ps1"
$TITEL = "OL-Karten-prep: Aufbereitung der Kartendaten fehlgeschlagen"
$KANAL_NAME = "OL-Karten-prep Fehlermeldungen"
$API   = "https://monitoring.googleapis.com/v3"

if (-not $Adresse -and -not $Testen) { throw "Bitte -Adresse oder -Testen angeben." }

if ($Testen) {
    gcloud run jobs execute $AUFBEREITUNG --region $REGION --project $PROJEKT --async `
        "--args=-c,raise SystemExit('Test der Fehler-E-Mail')"
    if ($LASTEXITCODE -ne 0) { throw "Abgebrochen: Test (Exit-Code $LASTEXITCODE)" }
    Write-Host "Test gestartet. Die E-Mail sollte in etwa 5 bis 10 Minuten da sein (auch im Spam-Ordner nachsehen)."
    exit 0
}

$token = (gcloud auth print-access-token)
if ($LASTEXITCODE -ne 0) { throw "Abgebrochen: Anmeldung (gcloud auth login)" }
$kopf = @{ Authorization = "Bearer $token"; "x-goog-user-project" = $PROJEKT }

function Send-Api([string]$methode, [string]$pfad, $inhalt) {
    $p = @{ Method = $methode; Uri = "$API/$pfad"; Headers = $kopf }
    if ($inhalt) {
        $p.Body = [Text.Encoding]::UTF8.GetBytes(($inhalt | ConvertTo-Json -Depth 10))
        $p.ContentType = "application/json; charset=utf-8"
    }
    Invoke-RestMethod @p
}

Write-Host "== Empfänger*in eintragen"
$kanal = (Send-Api GET "projects/$PROJEKT/notificationChannels").notificationChannels |
    Where-Object { $_.displayName -eq $KANAL_NAME } | Select-Object -First 1
$daten = @{ type = "email"; displayName = $KANAL_NAME; labels = @{ email_address = $Adresse }; enabled = $true }
if ($kanal) { $kanal = Send-Api PATCH $kanal.name $daten }
else { $kanal = Send-Api POST "projects/$PROJEKT/notificationChannels" $daten }

Write-Host "== Alarm einrichten"
# Two conditions: a run failed, or the schedule could not start the job. Tested 2026-12-28 (alarm
# about 2 minutes after the failure); a new rule needs some minutes before it works.
function New-Bedingung([string]$name, [string]$filter) {
    @{ displayName = $name; conditionThreshold = @{
        filter = $filter; comparison = "COMPARISON_GT"; thresholdValue = 0; duration = "0s"
        aggregations = @(@{ alignmentPeriod = "300s"; perSeriesAligner = "ALIGN_SUM" })
        trigger = @{ count = 1 } } }
}
$bedingungen = @(
    (New-Bedingung "Aufbereitung fehlgeschlagen" ('metric.type="run.googleapis.com/job/completed_execution_count" ' +
        'AND resource.type="cloud_run_job" AND resource.labels.job_name="' + $AUFBEREITUNG + '" AND metric.labels.result="failed"')),
    (New-Bedingung "Statistik fehlgeschlagen" ('metric.type="run.googleapis.com/job/completed_execution_count" ' +
        'AND resource.type="cloud_run_job" AND resource.labels.job_name="' + $STATISTIK + '" AND metric.labels.result="failed"')),
    (New-Bedingung "Zeitplan konnte den Job nicht starten" ('metric.type="logging.googleapis.com/log_entry_count" ' +
        'AND resource.type="cloud_scheduler_job" AND resource.labels.job_id="olprep-aufbereitung-monatlich" ' +
        'AND metric.labels.severity="ERROR"'))
)
$text = @"
Die monatliche Aufbereitung der Kartendaten (OpenStreetMap, Wiener Mehrzweckkarte) ist fehlgeschlagen.

**Die Website läuft weiter:** Sie verwendet die bisherige Kopie der Daten. Alte Daten werden erst gelöscht, wenn neue vollständig da sind.

Zu tun: Protokoll ansehen (Google Cloud Console, Cloud Run, Jobs, $AUFBEREITUNG) und den Job dort mit „Ausführen“ noch einmal starten. Schlägt er wieder fehl, hat sich vermutlich die Adresse oder das Format einer Quelle geändert.

Steht oben „Statistik fehlgeschlagen“, ist nur die nächtliche Nutzungsstatistik betroffen (Job $STATISTIK). Sie holt fehlende Tage selbst nach, Besuche aber nur bis zu zwei Tage zurück.
"@
$alarm = @{
    displayName          = $TITEL
    combiner             = "OR"
    enabled              = $true
    conditions           = $bedingungen
    notificationChannels = @($kanal.name)
    documentation        = @{ content = $text; mimeType = "text/markdown"; subject = $TITEL }
    alertStrategy        = @{ autoClose = "1800s" }
}
$alt = (Send-Api GET "projects/$PROJEKT/alertPolicies").alertPolicies |
    Where-Object { $_.displayName -eq $TITEL } | Select-Object -First 1
if ($alt) { $neu = Send-Api PATCH $alt.name $alarm } else { $neu = Send-Api POST "projects/$PROJEKT/alertPolicies" $alarm }
Write-Host "Fertig: $($neu.name). Test: deploy\fehlermail.ps1 -Testen"
