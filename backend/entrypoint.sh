#!/bin/sh
set -e
python manage.py migrate --noinput
python manage.py ensure_bucket
python manage.py retry_refunds
case "$SEED_DEMO_DATA" in
  true|True|1) python manage.py seed_demo ;;
esac
exec "$@"
