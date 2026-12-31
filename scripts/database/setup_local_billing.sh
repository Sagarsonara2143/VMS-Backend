#!/usr/bin/env bash
# Local billing only. Plan by default. Run from an activated development environment.
set -euo pipefail
set +x
cd "$(dirname "$0")/../.."
usage() {
  echo "Usage: bash scripts/database/setup_local_billing.sh --plan|--apply LOCAL_DATABASE OWNER_ROLE"
}
mode=${1:---plan}
if [[ "$mode" == --help ]]; then usage; exit 0; fi
if [[ $# != 3 || ( "$mode" != --plan && "$mode" != --apply ) ]]; then usage >&2; exit 2; fi
export DJANGO_SETTINGS_MODULE=config.settings.local
export EXPECTED_LOCAL_DB="$2"
owner="$3"
manage=("${PYTHON:-python}" manage.py)
runtime=$("${manage[@]}" shell --verbosity 0 -c '
import os
from django.conf import settings
db = settings.DATABASES["default"]
if db["HOST"] not in ("localhost", "127.0.0.1", "::1") or db["NAME"] != os.environ["EXPECTED_LOCAL_DB"]:
    raise SystemExit("Local database mismatch. Stopping.")
print(db["USER"])
')
if [[ -z "$runtime" || -z "$owner" || "$owner" == "$runtime" ]]; then
  echo "Supply a schema owner distinct from the configured runtime role." >&2
  exit 1
fi
(
  export POSTGRES_USER="$owner"
  read -rs -p 'Local schema owner password: ' POSTGRES_PASSWORD
  echo
  [[ -n "$POSTGRES_PASSWORD" ]] || exit 1
  export POSTGRES_PASSWORD
  "${manage[@]}" migrate billing_app --plan
  if [[ "$mode" == --plan ]]; then exit 0; fi
  command -v psql >/dev/null || { echo "psql is required for grants." >&2; exit 1; }
  read -r -p "Django stopped? Type the local database name to apply billing migrations and grants: " confirm
  [[ "$confirm" == "$EXPECTED_LOCAL_DB" ]] || { echo "Cancelled."; exit 1; }
  # Stripe checkout SELECT is required before the directory policy starts using it.
  migrations=$("${manage[@]}" showmigrations billing_app --no-color)
  anchor=$(awk '$2 ~ /^[0-9]+_stripe_checkout$/ && $1=="[X]" {print $2}
                $3 ~ /^[0-9]+_stripe_checkout$/ && $1=="[" && $2=="]" {print $3}' <<< "$migrations")
  [[ "$anchor" =~ ^[0-9]+_stripe_checkout$ ]] || { echo "Review billing migration history."; exit 1; }
  if [[ "$migrations" == *"[ ] $anchor"* ]]; then
    "${manage[@]}" migrate billing_app "$anchor"
  fi
  grant_file() {
    "${manage[@]}" dbshell -- -X -v ON_ERROR_STOP=1 -v "runtime_role=$runtime" -f "scripts/database/grants/$1.sql"
  }
  grant_file stripe_checkout
  "${manage[@]}" migrate billing_app
  grant_file subscription_plans
)
if [[ "$mode" == --apply ]]; then
  "${manage[@]}" check_tenant_setup
  "${manage[@]}" shell -c 'from src.billing_app.models import Plan; Plan.objects.exists()'
fi
