#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
set -o allexport; [ -f .env ] && source .env || true; set +o allexport

if [ -z "${FIDER_RO_CONN:-}" ]; then
  echo "FIDER_RO_CONN not set in .env. Run create_ro_user.sh first."
  exit 1
fi

echo "Restarting postgraphile service to pick up new READ_ONLY connection..."
docker compose restart postgraphile
echo "PostGraphile restarted."