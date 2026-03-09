#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
set -o allexport; [ -f .env ] && source .env || true; set +o allexport

RO_USER=${RO_USER:-fider_ro}
RO_PASS=${RO_PASS:-fider_ro_pass}
PG_SUPERUSER=${PG_SUPERUSER:-fider_admin}
PG_SUPERPASS=${PG_SUPERPASS:-fider_admin_pass}
PG_DB=${PG_DB:-fider}

echo "Creating read-only role '${RO_USER}' in database '${PG_DB}'..."

docker compose exec -T db psql -v ON_ERROR_STOP=1 -U "$PG_SUPERUSER" -d "$PG_DB" <<SQL
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '${RO_USER}') THEN
    CREATE ROLE ${RO_USER} LOGIN PASSWORD '${RO_PASS}';
  END IF;
END
\$\$;

-- grant connect
GRANT CONNECT ON DATABASE ${PG_DB} TO ${RO_USER};

-- grant usage on public schema and select on existing tables
GRANT USAGE ON SCHEMA public TO ${RO_USER};
GRANT SELECT ON ALL TABLES IN SCHEMA public TO ${RO_USER};
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO ${RO_USER};
SQL

# Save connection string into .env (optional)
FIDER_RO_CONN="postgres://${RO_USER}:${RO_PASS}@db:5432/${PG_DB}"
echo "" >> .env
echo "FIDER_RO_CONN=${FIDER_RO_CONN}" >> .env
echo "Created RO user. FIDER_RO_CONN appended to .env"