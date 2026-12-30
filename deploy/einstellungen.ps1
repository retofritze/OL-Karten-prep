# Shared settings of the deploy scripts (no secrets in here: the repository is public).
$PROJEKT = "ol-karten-prep"
$REGION  = "europe-west1"                      # decision 23
$BUCKET  = "ol-karten-prep-ergebnisse"         # ZIPs, deleted after 1 day
$DATEN_BUCKET = "ol-karten-prep-daten"         # own OSM and FMZK tiles (deploy/daten.ps1)
$REPO    = "olprep"                            # Artifact Registry (Docker)
$SERVICE = "olprep-api"                        # Cloud Run service: API
$JOB     = "olprep-auftrag"                    # Cloud Run job: builds one map
$AUFBEREITUNG = "olprep-aufbereitung"         # Cloud Run job: monthly tiles
$STATISTIK = "olprep-statistik"                # Cloud Run job: nightly usage statistics
$PROTOKOLL_SEIT = "2026-12-30"                 # visits are counted from this day (deploy/statistik.ps1)
$SA_NAME = "olprep-runner"
$SA      = "$SA_NAME@$PROJEKT.iam.gserviceaccount.com"
