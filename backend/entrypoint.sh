#!/bin/sh
set -e
python manage.py prepare
exec "$@"
