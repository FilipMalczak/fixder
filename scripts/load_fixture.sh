#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
set -o allexport; [ -f .env ] && source .env || true; set +o allexport
FIX_DIR=${FIXTURE_DIR:-./fixture}
PG_SUPERUSER=${PG_SUPERUSER:-fider_admin}
PG_SUPERPASS=${PG_SUPERPASS:-fider_admin_pass}
PG_DB=${PG_DB:-fider}

set -x

if [ ! -f "${FIX_DIR}/roles.sql" ] || [ ! -f "${FIX_DIR}/fider-db.dump" ]; then
  echo "Missing fixture files in ${FIX_DIR}. Run dump_fixture.sh first."
  exit 1
fi

echo "Stopping services..."
docker compose down

echo "Starting DB only (to restore)..."
docker compose up -d db

echo "Gving Postgres 5sec to get ready..."
sleep 5

echo "Restoring roles..."
docker compose exec -T db bash -lc "psql -U ${PG_SUPERUSER} -d fider -f -" < "${FIX_DIR}/roles.sql"

echo "Restoring DB (custom format) ..."
# Put dump file into container and restore
#docker compose cp fixtures/fider-db.dump db:/tmp/
#docker compose exec db pg_restore -U postgres -d fider -c /tmp/fider-db.dump
cat "${FIX_DIR}/fider-db.dump" | docker compose exec -T db bash -lc "cat > /tmp/fider-db.dump && pg_restore -U ${PG_SUPERUSER} -d ${PG_DB} -c /tmp/fider-db.dump"

echo "Bringing up the full stack..."
docker compose up -d

echo "You should be good now"