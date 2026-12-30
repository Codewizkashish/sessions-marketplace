#!/bin/sh
# Deploy or update the app on a Linux server.
#
#   sh deploy/setup.sh https://sessions.example.com   first run, with your domain
#   sh deploy/setup.sh                                first run without a domain, or an update
#
# Without a domain it uses a free sslip.io name that points to this server's IP.
# An existing .env is never changed. Needs about 2 GB of memory for the build.
set -eu
cd "$(dirname "$0")/.."

if ! command -v docker >/dev/null 2>&1; then
  echo "Installing Docker..."
  curl -fsSL https://get.docker.com -o /tmp/get-docker.sh
  if [ "$(id -u)" = 0 ]; then sh /tmp/get-docker.sh; else sudo sh /tmp/get-docker.sh; fi
fi

if docker info >/dev/null 2>&1; then DOCKER="docker"; else DOCKER="sudo docker"; fi

if [ ! -f .env ]; then
  site_url="${1:-}"
  if [ -z "$site_url" ]; then
    ip="$(curl -4 -fsS https://api.ipify.org)"
    site_url="https://$(echo "$ip" | tr . -).sslip.io"
  fi
  case "$site_url" in
    https://*) site_url="${site_url%/}" ;;
    *) echo "The address must start with https://" >&2; exit 1 ;;
  esac
  umask 077  # .env holds secrets: readable by its owner only
  sed -e "s|^SITE_URL=.*|SITE_URL=$site_url|" \
      -e "s|^DEBUG=.*|DEBUG=false|" \
      -e "s|^DEMO_LOGIN_ENABLED=.*|DEMO_LOGIN_ENABLED=false|" \
      -e "s|^SECRET_KEY=.*|SECRET_KEY=$(openssl rand -hex 32)|" \
      -e "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(openssl rand -hex 24)|" \
      -e "s|^MINIO_ROOT_PASSWORD=.*|MINIO_ROOT_PASSWORD=$(openssl rand -hex 24)|" \
      -e "s|^RAZORPAY_WEBHOOK_SECRET=.*|RAZORPAY_WEBHOOK_SECRET=$(openssl rand -hex 24)|" \
      .env.example > .env.tmp
  mv .env.tmp .env
  echo "Created .env with new secrets."
elif [ -n "${1:-}" ]; then
  echo "Note: .env already exists, so the address you passed was ignored. Edit SITE_URL in .env instead."
fi

$DOCKER compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build --wait

site_url="$(sed -n 's/^SITE_URL=//p' .env)"
echo
echo "Running at $site_url"
echo "OAuth redirect addresses:  $site_url/auth/callback/google"
echo "                           $site_url/auth/callback/github"
echo "Razorpay webhook address:  $site_url/api/payments/webhook/"
if ! grep -qE '^(GOOGLE|GITHUB)_CLIENT_SECRET=.+' .env; then
  echo
  echo "Nobody can sign in yet: add Google or GitHub keys to .env, then run this script again."
fi
