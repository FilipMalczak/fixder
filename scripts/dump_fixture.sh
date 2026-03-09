#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
set -o allexport; [ -f .env ] && source .env || true; set +o allexport
mkdir -p "${FIXTURE_DIR:-./fixture}"

PG_SUPERUSER=${PG_SUPERUSER:-fider_admin}
PG_SUPERPASS=${PG_SUPERPASS:-fider_admin_pass}
PG_DB=${PG_DB:-fider}
FIX_DIR=${FIXTURE_DIR:-./fixture}

echo "Dumping schema+data (custom format) to ${FIX_DIR}/fider-db.dump ..."
docker compose exec -T db pg_dump -U "$PG_SUPERUSER" -Fc "$PG_DB" -f /tmp/fider-db.dump
docker compose exec -T db bash -lc "cat /tmp/fider-db.dump" > "${FIX_DIR}/fider-db.dump"

echo "Dumping roles (pg_dumpall --roles-only) to ${FIX_DIR}/roles.sql ..."
docker compose exec -T db pg_dumpall -U "$PG_SUPERUSER" --roles-only -f /tmp/roles.sql
docker compose exec -T db bash -lc "cat /tmp/roles.sql" > "${FIX_DIR}/roles.sql"

echo "Fixture saved to ${FIX_DIR}."