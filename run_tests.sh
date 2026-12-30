#!/bin/sh
# Backend tests in throwaway containers: needs only Docker. Usage: sh run_tests.sh
set -e
export MSYS_NO_PATHCONV=1  # stop Git Bash on Windows rewriting container paths
cd "$(dirname "$0")"
docker build -q -t sessions-backend-test ./backend >/dev/null
NAME="sessions-test-$$"
trap 'docker rm -f "$NAME-db" >/dev/null 2>&1; docker network rm "$NAME" >/dev/null 2>&1' EXIT
docker network create "$NAME" >/dev/null
docker run -d --name "$NAME-db" --network "$NAME" --tmpfs /var/lib/postgresql/data \
  -e POSTGRES_USER=sessions -e POSTGRES_PASSWORD=sessions postgres:17-alpine \
  -c fsync=off -c synchronous_commit=off -c full_page_writes=off >/dev/null
until docker exec "$NAME-db" pg_isready -q -h 127.0.0.1 -U sessions; do sleep 0.5; done
docker run --rm --network "$NAME" -e DEBUG=true -e POSTGRES_HOST="$NAME-db" \
  --entrypoint sh sessions-backend-test -c \
  "python manage.py makemigrations --check --dry-run && python manage.py test --parallel 4 $*"
