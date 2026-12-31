#!/bin/zsh
# Run from the local development checkout with Django stopped.
set -euo pipefail
cd "${0:A:h:h}"
stage="checking the local configuration"
trap 'rc=$?; if (( rc != 0 && rc != 20 )); then print -u2 "Billing setup stopped while $stage. Check the error above before retrying."; fi' EXIT
manage=(venv/bin/python manage.py)
"${manage[@]}" shell -c '
from django.conf import settings
db = settings.DATABASES["default"]
if db["HOST"] not in ("127.0.0.1", "localhost", "::1") or db["USER"] != "vms_runtime":
    raise SystemExit("Expected the local vms_runtime database. Check your environment.")
print("Local database:", db["NAME"], "port", db["PORT"])
'
stage="applying billing setup as sagar"
(
  export POSTGRES_USER=sagar
  read -rs 'POSTGRES_PASSWORD?Local PostgreSQL password for sagar: '
  echo
  [[ -n $POSTGRES_PASSWORD ]] || { print -u2 "The database owner password is required."; exit 1; }
  export POSTGRES_PASSWORD
  "${manage[@]}" migrate billing_app 0007 --plan
  while true; do
    print -n 'With Django stopped, apply migrations and grants? Type yes to apply or no to cancel: '
    if ! read -r answer; then
      print -u2 'Input closed. No changes applied.'
      exit 20
    fi
    case ${answer:l} in
      y|yes) break ;;
      n|no) print 'Cancelled. No changes applied.'; exit 20 ;;
      *) print 'Please type yes or no, then press Enter.' ;;
    esac
  done
  migrations=$("${manage[@]}" showmigrations billing_app)
  if [[ $migrations == *'[ ] 0004_stripe_checkout'* ]]; then
    "${manage[@]}" migrate billing_app 0004
  fi
  "${manage[@]}" dbshell -- -X -v ON_ERROR_STOP=1 -f database/billing_grants_after_0004.sql
  if [[ $migrations == *'[ ] 0007_customer_checkout'* ]]; then
    "${manage[@]}" migrate billing_app 0007
  fi
  "${manage[@]}" dbshell -- -X -v ON_ERROR_STOP=1 -f database/billing_grants_after_0007.sql
)
stage="checking the runtime database permissions"
"${manage[@]}" showmigrations billing_app
"${manage[@]}" check_tenant_setup
"${manage[@]}" shell -c 'from src.billing_app.models import Plan; list(Plan.objects.all()[:1]); print("Billing catalog read succeeded.")'
